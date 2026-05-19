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
from claude_code_sdk._errors import MessageParseError
from pathlib import Path
import sys
from tools import allowed_tool_names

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
        allowed_tools = ["Read", "Bash", "Grep", "Glob"]

        mcp_servers = {}
        if self.mcp_server_path and Path(self.mcp_server_path).exists():
            # Use the SAME Python interpreter that's running psec — otherwise
            # Claude Code spawns system python3 which is missing our deps.
            mcp_servers["psec-tools"] = {
                "command": sys.executable,
                "args": [self.mcp_server_path],
            }
            allowed_tools += allowed_tool_names()

        options = ClaudeCodeOptions(
            model=self.model,
            system_prompt=system_prompt,
            cwd=cwd,
            permission_mode="bypassPermissions",
            max_turns=self.max_turns,
            allowed_tools=allowed_tools,
            mcp_servers=mcp_servers,
        )

        # Manual iteration so we can skip unknown message types from the SDK
        # (e.g. "rate_limit_event") without aborting the whole query.
        stream = query(prompt=prompt, options=options).__aiter__()
        while True:
            try:
                message = await stream.__anext__()
            except StopAsyncIteration:
                break
            except MessageParseError as e:
                # Newer Claude Code CLI may emit message types the SDK hasn't
                # been updated to parse yet — skip them and keep streaming.
                # Surface the type so the CLI can warn (e.g. rate limit).
                raw = getattr(e, "data", {}) or {}
                yield {"type": "unknown", "subtype": raw.get("type", "?"), "content": str(raw)}
                continue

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