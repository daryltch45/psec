#!/usr/bin/env python3
"""MCP server for psec — exposes all registered tools via stdio transport.

Spawned automatically by the Claude Code SDK as a child process. It reads
the explicit ALL_TOOLS list from `psec/tools/__init__.py`, registers each
tool with the MCP protocol, and routes incoming tool calls to the matching
Tool.execute() coroutine.
"""
import sys
import asyncio
from pathlib import Path

# Make sibling packages (tools/, etc.) importable when launched as a subprocess
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool as McpTool, TextContent

from tools import ALL_TOOLS


# Instantiate each tool once and index by name for quick lookup
TOOL_INSTANCES = {cls.name: cls() for cls in ALL_TOOLS}


server = Server("psec-tools")


@server.list_tools()
async def list_tools() -> list[McpTool]:
    """Advertise every registered tool to the MCP client.

    Returns:
        list[McpTool]: MCP-formatted tool descriptors.
    """
    return [
        McpTool(
            name=cls.name,
            description=cls.description,
            inputSchema=cls.to_mcp_schema()["inputSchema"],
        )
        for cls in ALL_TOOLS
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Dispatch a tool call to the matching Tool.execute() coroutine.

    Args:
        name: Tool name as requested by the client.
        arguments: Keyword arguments for the tool.

    Returns:
        list[TextContent]: MCP text response containing the tool output.
    """
    tool = TOOL_INSTANCES.get(name)
    if tool is None:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]
    try:
        result = await tool.execute(**(arguments or {}))
    except Exception as e:
        result = f"Error in {name}: {e}"
    return [TextContent(type="text", text=str(result))]


async def main() -> None:
    """Run the MCP server over stdio."""
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
