"""Direct subprocess backend that spawns `claude --print` instead of using claude-code-sdk.

Why? The claude-code-sdk Python package (v0.1.37) has non-deterministic issues where
streaming-mode invocations sometimes abort silently. The `claude --print` one-shot
mode is rock-solid — we just invoke it ourselves and parse the streamed JSON output.

Wire format: each line of claude's stdout is a JSON object with a `type` field:
    {"type": "system",       "subtype": "init", "session_id": ..., ...}
    {"type": "assistant",    "message": {"content": [{"type":"text","text":"..."}, ...]}}
    {"type": "user",         "message": {"content": [{"type":"tool_result", ...}]}}
    {"type": "result",       "subtype": "success", "result": "...", "total_cost_usd": ..., ...}
    {"type": "rate_limit_event", ...}     # we just ignore these
"""
import json
import asyncio
import shutil
from pathlib import Path
from .base import BaseBackend
from tools import allowed_tool_names


class ClaudeCLIBackend(BaseBackend):
    """Backend that invokes the `claude` CLI directly via subprocess."""

    def __init__(self, model, max_turns=200, thinking_budget=32000, mcp_server_path=None):
        """Initialize the CLI backend.

        Args:
            model: Model identifier (e.g. "claude-opus-4-7").
            max_turns: Maximum agent turns per query.
            thinking_budget: Token budget for extended thinking.
            mcp_server_path: Path to the MCP server script for custom tools.
        """
        super().__init__(model, max_turns, thinking_budget)
        self.mcp_server_path = mcp_server_path
        self.claude_bin = shutil.which("claude") or "/opt/homebrew/bin/claude"

    def _build_command(self, prompt: str, system_prompt: str) -> list[str]:
        """Build the full `claude --print ...` command.

        Args:
            prompt: User prompt to send.
            system_prompt: System instructions.

        Returns:
            list[str]: Argument list ready for subprocess.
        """
        cmd = [
            self.claude_bin,
            "--print",
            "--output-format", "stream-json",
            "--verbose",
            "--model", self.model,
            "--max-turns", str(self.max_turns),
            "--permission-mode", "bypassPermissions",
            "--system-prompt", system_prompt,
        ]

        allowed_tools = ["Read", "Bash", "Grep", "Glob"]

        if self.mcp_server_path and Path(self.mcp_server_path).exists():
            import sys
            mcp_config = {
                "mcpServers": {
                    "psec-tools": {
                        "command": sys.executable,
                        "args": [self.mcp_server_path],
                    }
                }
            }
            cmd.extend(["--mcp-config", json.dumps(mcp_config)])
            allowed_tools += allowed_tool_names()

        cmd.extend(["--allowedTools", ",".join(allowed_tools)])
        cmd.extend(["--", prompt])
        return cmd

    def _block_preview(self, block: dict) -> str:
        """Extract a short preview string from a tool_use block.

        Args:
            block: ToolUseBlock dict with an "input" field.

        Returns:
            str: Short preview of the most informative input field.
        """
        inp = block.get("input", {}) or {}
        return str(inp.get("command") or inp.get("file_path") or inp.get("pattern") or "")

    async def run_query(self, prompt, system_prompt, cwd):
        """Spawn `claude --print ...` and stream parsed messages.

        Args:
            prompt: The user prompt to send.
            system_prompt: System instructions for Claude.
            cwd: Working directory for tool execution.

        Yields:
            dict: Standardized message dicts (system, text, tool_use, result, error).
        """
        cmd = self._build_command(prompt, system_prompt)

        try:
            # 10 MB line buffer — Claude Code's system/init JSON can exceed
            # asyncio's default 64 KB limit (tool catalogs, agent lists, etc.)
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                limit=10 * 1024 * 1024,
            )
        except FileNotFoundError:
            yield {"type": "error", "content": f"`claude` binary not found at {self.claude_bin}. Install Claude Code first."}
            return

        # Read stdout line by line; each line is a JSON message
        assert proc.stdout is not None
        while True:
            line = await proc.stdout.readline()
            if not line:
                break

            try:
                msg = json.loads(line.decode("utf-8"))
            except json.JSONDecodeError:
                continue  # skip non-JSON noise

            msg_type = msg.get("type")

            if msg_type == "system" and msg.get("subtype") == "init":
                yield {"type": "system", "content": msg.get("session_id", "")}

            elif msg_type == "assistant":
                for block in msg.get("message", {}).get("content", []):
                    btype = block.get("type")
                    if btype == "text":
                        yield {"type": "text", "content": block.get("text", "")}
                    elif btype == "tool_use":
                        yield {
                            "type": "tool_use",
                            "name": block.get("name", "?"),
                            "preview": self._block_preview(block),
                        }

            elif msg_type == "result":
                if msg.get("is_error"):
                    yield {"type": "error", "content": msg.get("result") or "Unknown error"}
                else:
                    usage = msg.get("usage") or {}
                    yield {
                        "type": "result",
                        "content": msg.get("result", ""),
                        "cost": msg.get("total_cost_usd"),
                        "turns": msg.get("num_turns", 0),
                        "tokens": usage.get("input_tokens", 0) + usage.get("output_tokens", 0),
                    }

            # Silently ignore: rate_limit_event, user (tool_result), and any future types

        await proc.wait()

        # Surface stderr if claude exited non-zero
        if proc.returncode and proc.returncode != 0:
            stderr_bytes = await proc.stderr.read() if proc.stderr else b""
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()
            if stderr_text:
                yield {"type": "error", "content": f"claude exited {proc.returncode}: {stderr_text[:500]}"}
