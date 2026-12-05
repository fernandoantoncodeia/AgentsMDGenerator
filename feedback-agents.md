# Feedback: `/update-agents` Operational Issues

These are real-world failures encountered when running `/update-agents` from the `21st---2026` repository. They describe broken assumptions in the MCP server, CLI discovery, and tool contract.

---

## 1. MCP Server Discovery — No `.agentsmd/mcp.json`, Ambiguous `AGENTSMD_MCP_URL`

**What happened:** The consumer repo had no `.agentsmd/mcp.json`. The environment variable `AGENTSMD_MCP_URL` was set to `agentsmd-server` — just the binary basename, not a full path, not an SSE URL.

**What the spec says:** Step 1 should resolve the MCP endpoint in this order: CLI arg → env var → `.agentsmd/mcp.json` → error. For `stdio` transport, `serverUrl` should be the absolute path to the binary; for `sse`, it should be an `http://` or `https://` URL.

**The problem:** When `AGENTSMD_MCP_URL=agentsmd-server`, the code treated the bare binary name as the URL and used SSE inference (since there was no `http://` prefix, it inferred `stdio`). But it never resolved the bare name to an absolute path (`/home/linuxbrew/.linuxbrew/bin/agentsmd-server`). If the binary is in PATH, the server launcher should resolve it. If not, the consumer should have provided `--mcp-url` or a proper config file.

**Fix needed in agentsmd-mcp-server:**
- Resolve bare binary names in `AGENTSMD_MCP_URL` against PATH using `shutil.which()`.
- Emit a clear warning when `.agentsmd/mcp.json` is missing but `AGENTSMD_MCP_URL` points to a non-resolvable name.
- Document that `AGENTSMD_MCP_URL` should be either a full path or an SSE URL.

---

## 2. `catalogue_get_curated` Tool — Parameter Validation Failure (-32602)

**What happened:** Every `tools/call` to `catalogue_get_curated` returned:
```json
{"error":{"code":-32602,"message":"Invalid request parameters","data":""}}
```

**The tool schema (from `tools/list`):**
```json
{
  "description": "Return a curated category body for clients without resource reads.",
  "inputSchema": {
    "properties": {"category": {"title": "Category", "type": "string"}},
    "required": ["category"],
    "type": "object",
    "title": "get_curated_toolArguments"
  }
}
```

The Pydantic handler signature is:
```python
async def get_curated_tool(category: str) -> dict[str, Any]:
```

**What was tried (all failed):**

| Format tried | Result |
|---|---|
| `{"arguments": {"category": "short-and-imperative"}}` | "Field required — input_value={} — 1 validation error" |
| `{"arguments": ["short-and-imperative"]}` | "Invalid request parameters" |
| `{"arguments": "short-and-imperative"}` | "Invalid request parameters" |
| `{"category": "short-and-imperative"}` (flat, no arguments) | "Field required — input_value={}" |

**Root cause analysis:** The MCP SDK's `tools/call` message sends parameters inside the `params` object. When the inputSchema is a flat dict with `required: ["category"]`, the MCP library should extract `category` from the top level of `arguments`, NOT from `arguments.category` or `arguments[0]`. The server likely has a mismatch between how it defines the tool schema and how the MCP library deserializes `arguments`.

**The `inputSchema` is malformed for MCP:** The MCP spec expects `inputSchema` to be a JSON Schema object. But this tool has `title: "get_curated_toolArguments"` and a flat schema with `required: ["category"]`. The MCP library likely sees this as a schema for the entire `arguments` value (an object), not as a schema for a positional parameter. A correct MCP tool schema for a single string argument should be:

```json
{
  "name": "catalogue_get_curated",
  "inputSchema": {
    "type": "object",
    "properties": {
      "category": {"type": "string", "title": "Category"}
    },
    "required": ["category"]
  }
}
```

The presence of `title: "get_curated_toolArguments"` at the top level of the schema is confusing the deserializer — it's not a valid JSON Schema keyword and the MCP library may be treating it as additional nested structure.

**Fix needed in agentsmd-mcp-server:**
- Ensure all tool `inputSchema` values are valid JSON Schema (no custom keys like `title` at the schema root unless the tool definition explicitly adds them to `$defs`).
- Test the `catalogue_get_curated` tool against the MCP inspector or `@modelcontextprotocol/inspector` to verify parameter serialization.
- Add an integration test: `tools/call` → `catalogue_get_curated` with `arguments: {"category": "short-and-imperative"}` → verify success.

---

## 3. Resource Read Also Failed

**What happened:** `resources/read` for `catalogue://curated/short-and-imperative` also returned `-32602`. The server advertised resource capabilities but did not serve resources.

**Fix needed in agentsmd-mcp-server:**
- Verify `resources/read` endpoint is registered and returns resource contents in the expected format.
- If resources are intentionally disabled, the server should advertise `"resources": {"listChanged": false, "subscribe": false}` without `read` capability.

---

## 4. `tools/list` Succeeded — Partially Useful

**What happened:** `catalogue_list_categories` returned both a human-readable `text` field (containing raw JSON) AND a structured `structuredContent` field. This was usable for trigger evaluation but the `text` field is a confusing duplicate.

**The response contained 27 categories with `name`, `title`, `trigger`, and `heuristic` fields — all correct.**

**Recommendation:** Clean up the response format. Return the structured data directly; avoid wrapping JSON-in-text.

---

## 5. `--catalogue-root` Required but Not Auto-Discovered

**What happened:** `agentsmd-server` failed with `catalogue not found; provide it via --catalogue-root, the AGENTSMD_CATALOGUE_ROOT environment variable, or a prompt-catalogue/ directory in the current directory` even though the consumer repo didn't have a local `prompt-catalogue/` directory.

**The problem:** The MCP discovery flow should have told the server where the catalogue lives. Since `.agentsmd/mcp.json` didn't exist, the fallback to looking in the consumer repo's directory was wrong — `agentsmd-server` is in the `AgentsMDGenerator` repo, not the consumer repo.

**Fix needed:**
- If no `.agentsmd/mcp.json` exists, the tool should look for `prompt-catalogue/` in the current working directory AND suggest creating `.agentsmd/mcp.json`.
- Better: have the server itself look for the catalogue in the parent directory structure if the consumer doesn't provide it.

---

## 6. Workaround Used — Direct Filesystem Reads

Because the MCP tool calls failed, the implementation fell back to reading `prompt-catalogue/curated/*.md` directly from disk at `/home/mojacarbot/Documentos/GitHub/AgentsMDGenerator/prompt-catalogue/curated/`. This worked but bypassed all MCP error handling, catalog self-discipline checks, and the auto-add-to-proposed flow.

**This is a gap:** the `/update-agents` implementation has no robust fallback when the MCP server's tool contract is broken. It should either:
1. Auto-detect catalogue files from a known path (e.g., `prompt-catalogue/curated/` in the working directory), OR
2. Attempt to connect with multiple transport formats (stdio vs SSE) and log diagnostics before giving up, OR
3. Have a built-in catalogue reader as a last resort (read from a well-known location).

---

## 7. Category Body Trim Pass — No Server-Side Enforcement

The catalogue has a `category_max_lines: 32` cap, but no server-side enforcement was observed. Two categories (`skills-factory-project.md` at 28 lines, `factory-review-gates.md` at 20 lines) were within cap, but the MCP server had no tool to validate this automatically. The self-discipline check has to happen on the consumer side, which defeats the purpose of a central catalogue authority.

**Recommendation:** Add a `catalogue_validate()` tool that checks all curated categories against the caps and returns a report.

---

## 8. Self-Waive Prohibition Repeated Across Categories

Across 5+ categories (`bug-fix-validation-review`, `factory-review-gates`, `skills-factory-project`, `openspec-driven`, `security-sensitive-surface-guardrail`), the exact rule "never self-waive; a waiver is a recorded human decision with a reason" appears verbatim. These are near-duplicates that get spliced into the consumer's `AGENTS.md` every time.

**Recommendation:** The trim pass should deduplicate near-identical cross-category rules, keeping them in only the most authoritative source category. Or the catalogue should have a `shared_rules:` frontmatter key for rules that apply universally.

---

## Summary of Required Fixes

| Priority | Issue | Component | Fix |
|---|---|---|---|
| **P0** | `catalogue_get_curated` rejects valid `arguments: {"category": "..."}` | `agentsmd-mcp-server` tool schema | Fix `inputSchema` — remove top-level custom keys, ensure valid JSON Schema |
| **P0** | `resources/read` not working | `agentsmd-mcp-server` | Implement or disable resource capability |
| **P1** | `AGENTSMD_MCP_URL` bare binary name not resolved | `agentsmd-mcp-server` CLI | Resolve via `shutil.which()`, warn if not found |
| **P1** | No `.agentsmd/mcp.json` — server doesn't help with discovery | `agentsmd-mcp-server` CLI | Look for catalogue in parent dirs, suggest creating mcp.json |
| **P2** | No `catalogue_validate()` tool for self-discipline checks | `agentsmd-mcp-server` tools | Add validation tool |
| **P2** | Trim pass duplicates across categories not caught server-side | `agentsmd-mcp-server` | Add `catalogue_dedup()` or `catalogue_validate()` |
| **P2** | Consumer-side fallback when MCP fails is ad-hoc | `/update-agents` skill | Add structured fallback: read `prompt-catalogue/curated/` if MCP unavailable, with clear diagnostics |
