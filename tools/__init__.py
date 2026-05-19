"""Tool registry — explicit list of all available tools.

To add a new tool:
1. Create a new file in this package (e.g. web_request.py)
2. Define a class that inherits from Tool
3. Add the class to ALL_TOOLS below

The same registry is used by:
- The MCP server (to expose tools over the protocol)
- The prompt renderer (to advertise tools to the LLM)
- The backends (to build allowed_tools lists)
"""
from .base import Tool
from .execute_command import ExecuteCommandTool
from .web_request import WebRequestTool
from .search_web import SearchWebTool
from .scrape_webpage import ScrapeWebpageTool
from .scrapling_fetch import ScraplingFetchTool
from .python_execute import PythonExecuteTool
from .install_tool import InstallToolTool
from .memory import SaveMemoryTool, RecallMemoryTool
from .files import ReadFileTool, WriteFileTool, ListDirectoryTool
from .trace import SaveTraceTool
from .disposable_email import DisposableEmailTool
from .solve_captcha import SolveCaptchaTool


ALL_TOOLS: list[type[Tool]] = [
    ExecuteCommandTool,
    WebRequestTool,
    SearchWebTool,
    ScrapeWebpageTool,
    ScraplingFetchTool,
    PythonExecuteTool,
    InstallToolTool,
    SaveMemoryTool,
    RecallMemoryTool,
    ReadFileTool,
    WriteFileTool,
    ListDirectoryTool,
    SaveTraceTool,
    DisposableEmailTool,
    SolveCaptchaTool,
]


def describe_all() -> str:
    """Build a markdown-formatted list of all registered tools for prompts.

    Returns:
        str: Multi-line markdown bullet list, one tool per line.
    """
    return "\n".join(tool.describe() for tool in ALL_TOOLS)


def allowed_tool_names(prefix: str = "mcp__psec-tools__") -> list[str]:
    """Return the list of MCP-prefixed tool names for backends.

    Args:
        prefix: The MCP server name prefix used by the SDK.

    Returns:
        list[str]: Tool names ready to pass into allowed_tools.
    """
    return [f"{prefix}{tool.name}" for tool in ALL_TOOLS]
