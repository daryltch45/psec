from .base import BaseBackend
from claude_code_sdk import (
    query,
    ClaudeCodeOptions,
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)
from pathlib import Path


class ClaudeSDKBackend(BaseBackend):
    """Backend that uses the Claude Code SDK (spawns local Claude Code CLI)."""

    def __init__(self, model, max_turns=200, thinking_budget=32000, mcp_server_path=None):
        """Initialize the Claude SDK backend.

        Args:
            model: Model identifier (e.g. "claude-opus-4-7").
            max_turns: Maximum agent turns per query.
            thinking_budget: Token budget for extended thinking.
            mcp_server_path: Path to the MCP server script for custom tools.
        """
        super().__init__(model, max_turns, thinking_budget)
        self.mcp_server_path = mcp_server_path

    async def run_query(self, prompt, system_prompt, cwd):
        """Send a prompt to Claude via the local CLI and yield streamed messages.

        Args:
            prompt: The user prompt to send.
            system_prompt: System instructions for Claude.
            cwd: Working directory for tool execution.

        Yields:
            dict: Standardized message dicts (text, tool_use, result, error).
        """
        allowed_tools = [
            "Read", "Bash", "Grep", "Glob",
        ]

        mcp_servers = {}
        if self.mcp_server_path and Path(self.mcp_server_path).exists():
            mcp_servers["psec-tools"] = {
                "command": "python3",
                "args": [self.mcp_server_path],
            }
            allowed_tools += [
                "mcp__psec-tools__execute_command",
                "mcp__psec-tools__web_request",
                "mcp__psec-tools__search_web",
                "mcp__psec-tools__scrape_webpage",
                "mcp__psec-tools__scrapling_fetch",
                "mcp__psec-tools__python_execute",
                "mcp__psec-tools__install_tool",
                "mcp__psec-tools__save_memory",
                "mcp__psec-tools__recall_memory",
                "mcp__psec-tools__read_file",
                "mcp__psec-tools__write_file",
                "mcp__psec-tools__list_directory",
                "mcp__psec-tools__save_trace",
            ]

        options = ClaudeCodeOptions(
            model=self.model,
            system_prompt=system_prompt,
            cwd=cwd,
            permission_mode="bypassPermissions",
            max_turns=self.max_turns,
            allowed_tools=allowed_tools,
            mcp_servers=mcp_servers,
        )

        async for message in query(prompt=prompt, options=options):
            if isinstance(message, SystemMessage):
                if message.subtype == "init":
                    session_id = message.data.get("session_id", "")
                    yield {"type": "system", "content": session_id}

            elif isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        yield {"type": "text", "content": block.text}
                    elif isinstance(block, ToolUseBlock):
                        preview = block.input.get("command") or block.input.get("file_path") or block.input.get("pattern") or ""
                        yield {"type": "tool_use", "name": block.name, "preview": str(preview)}

            elif isinstance(message, ResultMessage):
                if message.is_error:
                    yield {"type": "error", "content": message.result or "Unknown error"}
                else:
                    yield {
                        "type": "result",
                        "content": message.result or "",
                        "cost": message.total_cost_usd,
                        "turns": message.num_turns,
                        "tokens": (message.usage.get("input_tokens", 0) + message.usage.get("output_tokens", 0)) if message.usage else 0,
                    }
