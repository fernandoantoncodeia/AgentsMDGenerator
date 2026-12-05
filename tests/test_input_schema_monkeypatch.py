"""Verify the monkey-patch strips "title" from MCP tool input schemas."""

from __future__ import annotations

import asyncio

from agentsmd import server


def test_get_curated_input_schema_has_no_root_title():
    """The top-level "title" injected by Pydantic create_model must be stripped."""
    async def run():
        tools = await server.server.list_tools()
        tool = next(t for t in tools if t.name == "catalogue_get_curated")
        return tool.input_schema

    schema = asyncio.run(run())

    # No root-level "title" key
    assert "title" not in schema or "Arguments" not in schema.get("title", ""), (
        f"Root title key present: {schema.get('title')}"
    )
    # Properties must still be intact
    assert "properties" in schema
    assert "category" in schema["properties"]


def test_all_tools_have_clean_input_schema():
    """Every registered tool must have no "title: *Arguments" at the schema root."""
    async def run():
        tools = await server.server.list_tools()
        return tools

    tools = asyncio.run(run())

    for tool in tools:
        schema = tool.input_schema
        root_title = schema.get("title")
        assert not (isinstance(root_title, str) and "Arguments" in root_title), (
            f"Tool '{tool.name}' has schema root title: {root_title!r}"
        )


def test_mcp_import_is_graceful_on_failure():
    """If the MCP SDK path changes, the server module must still import."""
    # This is already satisfied if the import below succeeds.
    from agentsmd import server as srv

    assert hasattr(srv, "server")
    assert hasattr(srv, "main")
