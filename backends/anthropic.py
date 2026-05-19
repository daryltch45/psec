"""Direct Anthropic API backend using a real API key.

Unlike the Claude CLI backend (which delegates the agent loop to Claude Code),
this backend implements the loop itself: send messages, parse tool_use blocks,
execute the matching Tool, append the tool_result, repeat until stop_reason
is no longer 'tool_use'.

Requires ANTHROPIC_API_KEY in the environment or .env file.
"""
import anthropic
from .base import BaseBackend
from tools import ALL_TOOLS


# Build tool instances and a name → instance lookup once at import time
_TOOL_INSTANCES = {cls.name: cls() for cls in ALL_TOOLS}


def _tool_definitions() -> list[dict]:
    """Convert psec Tool classes to the Anthropic API tool format.

    Returns:
        list[dict]: Tools formatted for messages.create(tools=...).
    """
    defs = []
    for cls in ALL_TOOLS:
        # The MCP schema we already build is compatible — strip our custom
        # "optional" keys that aren't part of JSON Schema.
        props = {}
        for key, schema in cls.args.items():
            cleaned = {k: v for k, v in schema.items() if k != "optional"}
            props[key] = cleaned

        required = [k for k, s in cls.args.items() if not s.get("optional", False)]

        defs.append({
            "name": cls.name,
            "description": cls.description,
            "input_schema": {
                "type": "object",
                "properties": props,
                "required": required,
            },
        })
    return defs


class AnthropicBackend(BaseBackend):
    """Backend that calls the Anthropic Messages API directly with a key."""

    def __init__(self, model, api_key, max_turns=200, thinking_budget=32000):
        """Initialize the Anthropic API backend.

        Args:
            model: Model identifier (e.g. "claude-opus-4-7").
            api_key: Anthropic API key (sk-ant-...).
            max_turns: Maximum agent loop iterations.
            thinking_budget: Token budget for extended thinking.
        """
        super().__init__(model, max_turns, thinking_budget)
        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.tools = _tool_definitions()

    async def _execute_tool(self, name: str, args: dict) -> str:
        """Run a registered psec tool by name.

        Args:
            name: Tool name (matching cls.name).
            args: Tool arguments from the model.

        Returns:
            str: The tool's output, ready to send back as tool_result.
        """
        tool = _TOOL_INSTANCES.get(name)
        if tool is None:
            return f"Unknown tool: {name}"
        try:
            return await tool.execute(**(args or {}))
        except Exception as e:
            return f"Error in {name}: {e}"

    async def run_query(self, prompt, system_prompt, cwd):
        """Run an agentic conversation loop until the model finishes.

        Args:
            prompt: The initial user prompt.
            system_prompt: System instructions for the model.
            cwd: Working directory (informational — the API backend doesn't
                 change process cwd; tools that need it accept it as an arg).

        Yields:
            dict: Standardized message dicts (system, text, tool_use, result, error).
        """
        yield {"type": "system", "content": f"anthropic-api/{self.model}"}

        messages: list[dict] = [{"role": "user", "content": prompt}]
        total_in = 0
        total_out = 0

        for turn in range(self.max_turns):
            try:
                async with self.client.messages.stream(
                    model=self.model,
                    max_tokens=8192,
                    system=system_prompt,
                    tools=self.tools,
                    messages=messages,
                ) as stream:
                    # Stream text deltas live to the CLI
                    async for chunk in stream.text_stream:
                        if chunk:
                            yield {"type": "text", "content": chunk}

                    final = await stream.get_final_message()
            except anthropic.APIError as e:
                yield {"type": "error", "content": f"API error: {e}"}
                return

            total_in += final.usage.input_tokens
            total_out += final.usage.output_tokens

            # Collect tool_use blocks, execute them, build tool_result list
            tool_results = []
            for block in final.content:
                if block.type == "tool_use":
                    preview = ""
                    if isinstance(block.input, dict):
                        preview = str(
                            block.input.get("command")
                            or block.input.get("file_path")
                            or block.input.get("url")
                            or block.input.get("query")
                            or ""
                        )
                    yield {"type": "tool_use", "name": block.name, "preview": preview}
                    output = await self._execute_tool(block.name, block.input or {})
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": output,
                    })

            # Append the assistant turn (with tool_use blocks) to history
            messages.append({"role": "assistant", "content": final.content})

            if final.stop_reason != "tool_use":
                # Model is done — emit final result event
                final_text = "".join(b.text for b in final.content if b.type == "text")
                yield {
                    "type": "result",
                    "content": final_text,
                    "cost": None,
                    "turns": turn + 1,
                    "tokens": total_in + total_out,
                }
                return

            # Send tool_results back as next user turn
            messages.append({"role": "user", "content": tool_results})

        yield {"type": "error", "content": f"Hit max_turns={self.max_turns} without completion."}
