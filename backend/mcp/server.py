"""MCP server exposing AXIOM's analytics tools to any MCP client over stdio.

    python -m backend.mcp.server

Each tool advertises its real JSON input schema (from ``backend/tools/registry.py``)
and returns the result rows, the SQL that ran, metric definitions and notes.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import mcp.server.stdio
import mcp.types as types
from mcp.server.lowlevel import Server

from backend.tools.common import ToolError
from backend.tools.registry import TOOLS, safe_json


def _schema(name: str) -> dict[str, Any]:
    t = TOOLS[name]
    return {"type": "object", "properties": t.properties, "required": list(t.required), "additionalProperties": False}


async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[types.Tool(name=n, description=t.description, inputSchema=_schema(n)) for n, t in TOOLS.items()])


async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
    tool = TOOLS.get(params.name)
    args = params.arguments or {}
    if tool is None:
        return _error(f"Unknown tool `{params.name}`.")
    unknown = sorted(set(args) - set(tool.properties))
    if unknown:
        return _error(f"Unknown argument(s) for {params.name}: {', '.join(unknown)}. Allowed: {', '.join(tool.properties) or 'none'}.")
    try:
        result = await asyncio.to_thread(tool.run, args)
    except ToolError as e:
        return _error(str(e))
    body = safe_json({"ok": True, **result.to_dict()})
    return types.CallToolResult(content=[types.TextContent(type="text", text=body)])


def _error(message: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps({"ok": False, "error": message}))], isError=True)


server = Server("axiom-olist-analytics", on_list_tools=list_tools, on_call_tool=call_tool)


async def main() -> None:
    async with mcp.server.stdio.stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
