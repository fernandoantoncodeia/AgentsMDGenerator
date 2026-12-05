"""MCP server for the AgentsMDGenerator catalogue."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

import click
from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context

from . import catalogue, trim
from .mcp_types import (
    RESOURCE_CATEGORIES,
    RESOURCE_CONFIG,
    RESOURCE_CURATED,
    RESOURCE_PROPOSED,
    RESOURCE_PROPOSED_LIST,
    TOOL_ADDCATEGORY,
    TOOL_ADDCONTENT,
    TOOL_CURATECATEGORY,
    TOOL_CURATECONTENT,
    TOOL_DEDUP,
    TOOL_FETCH_SOURCES,
    TOOL_GET_CONFIG,
    TOOL_GET_CURATED,
    TOOL_LIST_CATEGORIES,
    TOOL_LIST_PROPOSED,
    TOOL_VALIDATE,
)

OPERATOR_CLIENT_NAME = "agentsmd-operator-cli"


# Monkey-patch: strip "title" from MCP tool schemas.
# The MCP SDK's model_json_schema() adds a top-level "title" key (Pydantic
# create_model design) which confuses MCP client deserializers that see it as
# an additional nested structure.  See feedback-agents.md, issue #1.
try:
    from mcp.server.mcpserver.tools.base import Tool as _Tool

    _original_from_function = _Tool.from_function

    @classmethod
    def _patched_from_function(cls, *args: Any, **kwargs: Any) -> "_Tool":
        tool = _original_from_function(*args, **kwargs)
        # Strip the schema root key that Pydantic's create_model injects
        tool.parameters.pop("title", None)
        return tool

    _Tool.from_function = _patched_from_function
except Exception:
    # If the MCP SDK version or import path has changed, silently proceed
    # with the unpatched server rather than failing the import.
    pass


def _is_operator(ctx: Context | None) -> bool:
    """Return True if the current MCP client is the operator CLI.

    The client declares its name during MCP initialize; the operator CLI
    connects with clientInfo.name == OPERATOR_CLIENT_NAME. An explicit
    AGENTSMD_OPERATOR=1 environment flag on the server also grants operator
    rights (used by stdio deployments the operator runs locally).
    """
    if os.environ.get("AGENTSMD_OPERATOR") == "1":
        return True
    if ctx is None:
        return False
    try:
        client_params = ctx.session.client_params
    except Exception:
        return False
    if client_params is None:
        return False
    client_info = getattr(client_params, "client_info", None)
    if client_info is None:
        return False
    return getattr(client_info, "name", "") == OPERATOR_CLIENT_NAME


def _operator_only(ctx: Context | None) -> None:
    if not _is_operator(ctx):
        raise RuntimeError(
            "curation tools are restricted to operators; use agentsmd curatecontent in the master repo"
        )


def _result(ok: bool, message: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"ok": ok, "message": message, **(data or {})}


server = MCPServer("agentsmd-mcp-server")


@server.resource(RESOURCE_CATEGORIES)
async def categories_resource() -> dict[str, Any]:
    """Return metadata for all curated categories."""
    try:
        cats = catalogue.list_curated()
        return {
            "contents": [
                {
                    "name": c.name,
                    "title": c.title,
                    "trigger": c.trigger,
                    "heuristic": c.heuristic,
                }
                for c in cats
            ]
        }
    except catalogue.CatalogueError as e:
        return {"error": str(e)}


@server.resource(RESOURCE_CONFIG)
async def config_resource() -> dict[str, Any]:
    """Return the resolved line caps and the source that won each resolution."""
    try:
        caps = catalogue.resolved_caps()
        return {
            "category_max_lines": caps.category_max_lines,
            "agents_md_max_lines": caps.agents_md_max_lines,
            "agents_md_max_bytes": caps.agents_md_max_bytes,
            "sources": caps.sources,
        }
    except catalogue.CatalogueError as e:
        return {"error": str(e)}


@server.resource(RESOURCE_PROPOSED_LIST)
async def proposed_list_resource() -> dict[str, Any]:
    """Return the list of proposed category names."""
    try:
        return {"proposed": catalogue.list_proposed()}
    except catalogue.CatalogueError as e:
        return {"error": str(e)}


@server.resource(RESOURCE_CURATED)
async def curated_resource(category: str) -> dict[str, Any]:
    """Return the body of a curated category."""
    try:
        body = catalogue.read_body(category, proposed=False)
        if body is None:
            return {"error": "not found", "category": category}
        return {"body": body}
    except catalogue.CatalogueError as e:
        return {"error": str(e)}


@server.resource(RESOURCE_PROPOSED)
async def proposed_resource(category: str) -> dict[str, Any]:
    """Return the body of a proposed category."""
    try:
        body = catalogue.read_body(category, proposed=True)
        if body is None:
            return {"error": "not found", "category": category}
        return {"body": body}
    except catalogue.CatalogueError as e:
        return {"error": str(e)}


@server.tool(name=TOOL_LIST_CATEGORIES)
async def list_categories_tool() -> dict[str, Any]:
    """Return curated category metadata for clients without resource reads."""
    return await categories_resource()


@server.tool(name=TOOL_GET_CURATED)
async def get_curated_tool(category: str) -> dict[str, Any]:
    """Return a curated category body for clients without resource reads."""
    return await curated_resource(category)


@server.tool(name=TOOL_LIST_PROPOSED)
async def list_proposed_tool() -> dict[str, Any]:
    """Return proposed category names for clients without resource reads."""
    return await proposed_list_resource()


@server.tool(name=TOOL_GET_CONFIG)
async def get_config_tool() -> dict[str, Any]:
    """Return catalogue caps for clients without resource reads."""
    return await config_resource()


@server.tool(name=TOOL_ADDCONTENT)
async def addcontent_tool(
    category: str,
    body: str,
    no_trim_tails: bool = False,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Append a bullet to a proposed category."""
    try:
        path, logs = catalogue.addcontent(category, body, no_trim_tails=no_trim_tails)
        return _result(
            True,
            f"addcontent: wrote {path}",
            {"path": str(path), "logs": logs},
        )
    except catalogue.RefusalError as e:
        return _result(False, str(e))
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


@server.tool(name=TOOL_ADDCATEGORY)
async def addcategory_tool(
    name: str,
    trigger: str,
    body: str,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Create a proposed category with a starter body."""
    try:
        path, logs = catalogue.addcategory(name, trigger, body)
        return _result(
            True,
            f"addcategory: wrote {path}",
            {"path": str(path), "logs": logs},
        )
    except catalogue.RefusalError as e:
        return _result(False, str(e))
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


@server.tool(name=TOOL_CURATECONTENT)
async def curatecontent_tool(
    category: str,
    force: bool = False,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Merge a proposed category into the curated category."""
    _operator_only(ctx)
    try:
        path = catalogue.curatecontent(category, force=force)
        return _result(True, f"curatecontent: promoted {path}", {"path": str(path)})
    except catalogue.RefusalError as e:
        return _result(False, str(e))
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


@server.tool(name=TOOL_CURATECATEGORY)
async def curatecategory_tool(
    name: str,
    force: bool = False,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Promote a proposed category to curated."""
    _operator_only(ctx)
    try:
        path = catalogue.curatecategory(name, force=force)
        return _result(True, f"curatecategory: promoted {path}", {"path": str(path)})
    except catalogue.RefusalError as e:
        return _result(False, str(e))
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


@server.tool(name=TOOL_FETCH_SOURCES)
async def fetch_sources_tool(urls: list[str]) -> dict[str, Any]:
    """Fetch raw bodies from a list of URLs."""
    try:
        results = catalogue.fetch_sources(urls)
        return {"sources": results}
    except Exception as e:
        return _result(False, str(e))


@server.tool(name=TOOL_VALIDATE)
async def validate_tool() -> dict[str, Any]:
    """Validate all curated categories against caps and near-duplicate rules.

    Returns a report with per-category findings and a summary.
    """
    try:
        findings = catalogue.self_discipline_scan()
        total_categories = len(findings)
        ok_categories = sum(1 for _, f in findings if f[0] == "ok")
        findings_by_category: dict[str, list[str]] = {name: list(f) for name, f in findings}
        return _result(
            ok_categories == total_categories,
            f"validate: {ok_categories}/{total_categories} categories clean",
            {
                "total_categories": total_categories,
                "ok_categories": ok_categories,
                "findings_by_category": findings_by_category,
            },
        )
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


@server.tool(name=TOOL_DEDUP)
async def dedup_tool() -> dict[str, Any]:
    """Scan all curated categories for near-duplicate cross-category rules.

    Returns pairs of categories that share near-duplicate bullets.
    """
    try:
        # Collect all curated categories with their bullets
        all_categories: dict[str, list[str]] = {}
        for meta in catalogue.list_curated():
            body = catalogue.read_body(meta.name)
            if body:
                bullets = catalogue._extract_list_items(body)
                all_categories[meta.name] = bullets

        # Find cross-category near-duplicates
        duplicate_pairs: list[dict[str, Any]] = []
        cat_names = sorted(all_categories)
        for i in range(len(cat_names)):
            for j in range(i + 1, len(cat_names)):
                cat_a, cat_b = cat_names[i], cat_names[j]
                for bullet_a in all_categories[cat_a]:
                    for bullet_b in all_categories[cat_b]:
                        if trim.is_near_duplicate(bullet_a, bullet_b):
                            duplicate_pairs.append({
                                "category_a": cat_a,
                                "category_b": cat_b,
                                "duplicate_a": bullet_a[:80],
                                "duplicate_b": bullet_b[:80],
                            })
                            break  # one match per pair is enough
                    else:
                        continue
                    break  # move to next pair

        return _result(
            len(duplicate_pairs) == 0,
            f"dedup: {len(duplicate_pairs)} near-duplicate pair(s) found",
            {"pairs": duplicate_pairs},
        )
    except catalogue.CatalogueError as e:
        return _result(False, str(e))


def _discover_catalogue_root() -> Path | None:
    """Walk up parent directories looking for prompt-catalogue/.

    Returns the directory containing prompt-catalogue/ when found,
    or None if no parent has one.
    """
    cwd = Path.cwd()
    candidate = cwd
    # Walk at most 10 parents to avoid infinite loops
    for _ in range(10):
        parent = candidate.parent
        if parent == candidate:
            break  # reached filesystem root
        candidate = parent
        if (candidate / "prompt-catalogue").is_dir():
            return candidate
    return None


@click.command()
@click.option(
    "--transport",
    type=click.Choice(["stdio", "sse"]),
    default="stdio",
    help="Transport protocol",
)
@click.option("--port", default=3000, help="Port for SSE transport")
@click.option("--host", default="127.0.0.1", help="Host for SSE transport")
@click.option(
    "--catalogue-root",
    default=None,
    help="Path to the prompt-catalogue directory (or a directory containing it)",
)
def main(transport: str, port: int, host: str, catalogue_root: str | None) -> None:
    """Run the agentsmd MCP server."""
    catalogue.set_catalogue_root(catalogue_root)
    _caught: catalogue.CatalogueError | None = None
    try:
        catalogue.resolve_catalogue_dir()
    except catalogue.CatalogueError as exc:
        _caught = exc

    if _caught is not None:
        # Auto-discover: walk parent directories for prompt-catalogue/
        discovered = _discover_catalogue_root()
        if discovered is not None:
            click.echo(
                f"info: auto-discovered catalogue at {discovered}",
                err=True,
            )
            catalogue.set_catalogue_root(discovered)
        else:
            click.echo(f"error: {_caught}", err=True)
            click.echo(
                "Tip: create a prompt-catalogue/ directory here, or "
                "provide it via --catalogue-root or AGENTSMD_CATALOGUE_ROOT.",
                err=True,
            )
            sys.exit(1)

    if transport == "stdio":
        asyncio.run(server.run_stdio_async())
    else:
        asyncio.run(server.run_sse_async(host=host, port=port))


if __name__ == "__main__":
    main()
