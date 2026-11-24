# Installing and using the AgentsMD generator

The generator is a local MCP server (stdio) plus a `/update-agents` workflow. Once installed, open any project and run `/update-agents` to create or refresh that project's `AGENTS.md` from the curated catalogue.

Distribution is an **editable install from a local checkout** (`pip install -e <path>`). There is no PyPI package; everyone clones this repo and installs it in place, so the MCP server always serves the **live** catalogue in your checkout.

## Install (macOS / Linux)

Requires Python 3.11+.

```bash
git clone https://github.com/fernandoantoncodeia/AgentsMDGenerator.git
cd AgentsMDGenerator
pip install -e .          # provides agentsmd, agentsmd-server, agentsmd-install
agentsmd-install --server-command "$(pwd)/bin/agentsmd-serve"
```

`agentsmd-install` writes a user-level MCP registration and installs the `update-agents` skill + command for both Factory (`~/.factory/`) and Claude (`~/.claude/`). It also exports `AGENTSMD_MCP_URL` in your shell profile (`~/.zshrc` for zsh, `~/.bashrc` for bash), so `/update-agents` resolves the server in any consumer project without a per-project `.agentsmd/mcp.json` — the skill's discovery order checks this env var before falling back to that file. It is idempotent and merges into existing config (it never clobbers unrelated servers, skills, commands, or shell-profile content outside its own marker block). Options:

- `--tool factory | claude | both` (default `both`)
- `--server-command <cmd>` (default `agentsmd-server` on PATH)
- `--no-shell-env` (skip writing `AGENTSMD_MCP_URL` to your shell profile)

Open a new shell (or `source` the profile) after installing for the exported variable to take effect.

Point `--server-command` at the checkout's `bin/agentsmd-serve` (absolute path; `bin\agentsmd-serve.cmd` on Windows). That launcher enters the repo before starting, so the server serves `./prompt-catalogue` from your checkout regardless of which project you are working in.

Then, in any project:

```
/update-agents            # create AGENTS.md, or refresh/review an existing one
```

## Install (Windows)

Requires Python 3.11+ on `PATH` (`python` or the `py` launcher). Run from PowerShell in the checkout:

```powershell
git clone https://github.com/fernandoantoncodeia/AgentsMDGenerator.git
cd AgentsMDGenerator
powershell -ExecutionPolicy Bypass -File .\install.ps1      # options: -Tool both|claude|factory, -NoShellEnv
```

`install.ps1` runs `pip install -e .` and then `agentsmd-install --server-command <checkout>\bin\agentsmd-serve.cmd`. Differences from the POSIX install:

- The launcher is `bin\agentsmd-serve.cmd` (enters the repo, then runs `python -m agentsmd.server --transport stdio`, falling back to `py -3`).
- Windows MCP clients cannot spawn `.cmd` files directly, so the installer registers the server as `command: "cmd"`, `args: ["/c", "<path>\\bin\\agentsmd-serve.cmd"]`.
- `AGENTSMD_MCP_URL` is stored in the Windows **user environment** (registry `HKCU\Environment`), not a shell profile. Open a new terminal afterwards. `--no-shell-env` skips it; with `--home` it is skipped too.
- Git Bash users can run `bin/agentsmd-serve` directly; it falls back to `python` when `python3` is missing.
- `make` targets assume a POSIX shell; on Windows run `python -m agentsmd.cli <cmd>` or the `agentsmd` entry point.

If `pip install` fails with `InvalidChunkLength` (a network proxy/antivirus corrupting a PyPI index page), install the offending package's wheel from `files.pythonhosted.org` by hand, then re-run `install.ps1`.

## Editing the catalogue (operator)

The catalogue lives only in this checkout at `prompt-catalogue/`. Edit it with the operator CLI from the repo root:

```bash
agentsmd list
agentsmd status
agentsmd addcontent <category> --body "<rule>"
agentsmd curatecontent <category>
```

Because the install is editable and the server serves the live checkout, catalogue edits are picked up on the next `/update-agents` run with no reinstall.

## Manual configuration (no installer)

User-level MCP registration for **Factory** (`~/.factory/mcp.json`) or **Claude** (`~/.claude.json`), under `mcpServers`. Use the absolute path to your checkout's launcher:

```json
{
  "mcpServers": {
    "agentsmd": {
      "type": "stdio",
      "command": "/absolute/path/to/AgentsMDGenerator/bin/agentsmd-serve",
      "connectTimeout": 30000
    }
  }
}
```

On Windows, use `"command": "cmd"` with `"args": ["/c", "C:\\path\\to\\AgentsMDGenerator\\bin\\agentsmd-serve.cmd"]`, and put the user-level files under `%USERPROFILE%` (`%USERPROFILE%\.factory\...`, `%USERPROFILE%\.claude\...`).

Then place the workflow files at the user level for each tool:

- Factory: `~/.factory/skills/update-agents/SKILL.md` and `~/.factory/commands/update-agents.md`
- Claude: `~/.claude/skills/update-agents/SKILL.md` and `~/.claude/commands/update-agents.md`

## Catalogue root resolution

The server and CLI resolve the catalogue directory in this order:

1. `--catalogue-root <path>` (a `prompt-catalogue` dir or a directory containing it)
2. `AGENTSMD_CATALOGUE_ROOT` environment variable
3. `prompt-catalogue/` in the current working directory

`bin/agentsmd-serve` relies on step 3 by entering the checkout before launch. If none resolve, the server and CLI exit with an error naming this order.

## Line caps (configurable)

Two caps have configurable defaults:

- Per-category curated file: **32 lines** (`category_max_lines`)
- Generated AGENTS.md: **512 lines** (`agents_md_max_lines`) plus a **32 KiB** byte cap (`agents_md_max_bytes`)

Each value resolves per-key with precedence **environment variable > `caps.json` in the catalogue root > built-in default**:

| Cap | Env var | `caps.json` key | Default |
| --- | --- | --- | --- |
| Per-category lines | `AGENTSMD_CATEGORY_MAX_LINES` | `category_max_lines` | 32 |
| AGENTS.md lines | `AGENTSMD_AGENTS_MD_MAX_LINES` | `agents_md_max_lines` | 512 |
| AGENTS.md bytes | `AGENTSMD_AGENTS_MD_MAX_BYTES` | `agents_md_max_bytes` | 32768 |

Copy `prompt-catalogue/caps.json.example` to `prompt-catalogue/caps.json` and edit to override. A malformed `caps.json` or a non-positive value is rejected with an error. Inspect the resolved values with `agentsmd caps`; clients can read them from the `catalogue://config` MCP resource.
