"""Generic OpenAI-compatible backend.

Works with any OpenAI-compatible endpoint by configuring base_url + api_key:
- OpenAI itself:        https://api.openai.com/v1
- Anthropic compat:     https://api.anthropic.com/v1
- Ollama (local):       http://localhost:11434/v1
- LM Studio (local):    http://localhost:1234/v1
- OpenRouter:           https://openrouter.ai/api/v1
- Groq:                 https://api.groq.com/openai/v1
- Together AI:          https://api.together.xyz/v1

Implements the agent loop ourselves: send messages, accumulate streamed
tool_calls, execute the matching Tool, append the tool response, repeat
until the model stops emitting tool_calls.
"""
import json
from openai import AsyncOpenAI
from .base import BaseBackend
from tools import ALL_TOOLS


_TOOL_INSTANCES = {cls.name: cls() for cls in ALL_TOOLS}


def _tool_definitions() -> list[dict]:
    """Convert psec Tool classes to the OpenAI function-calling format.

    Returns:
        list[dict]: Tools formatted for chat.completions.create(tools=...).
    """
    defs = []
    for cls in ALL_TOOLS:
        props = {}
        for key, schema in cls.args.items():
            cleaned = {k: v for k, v in schema.items() if k != "optional"}
            props[key] = cleaned
        required = [k for k, s in cls.args.items() if not s.get("optional", False)]

        defs.append({
            "type": "function",
            "function": {
                "name": cls.name,
                "description": cls.description,
                "parameters": {
                    "type": "object",
                    "properties": props,
                    "required": required,
                },
            },
        })
    return defs


class OpenAICompatBackend(BaseBackend):
    """Backend that talks to any OpenAI-compatible API."""

    def __init__(self, model, api_key, base_url, max_turns=200, thinking_budget=32000):
        """Initialize the OpenAI-compatible backend.

        Args:
            model: Model identifier (e.g. "gpt-4o", "claude-opus-4-7", "llama3").
            api_key: API key for the endpoint.
            base_url: Base URL of the API (must end with /v1 typically).
            max_turns: Maximum agent loop iterations.
            thinking_budget: Ignored — kept for BaseBackend signature compatibility.
        """
        super().__init__(model, max_turns, thinking_budget)
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.tools = _tool_definitions()

    async def _execute_tool(self, name: str, args: dict) -> str:
        """Run a registered psec tool by name.

        Args:
            name: Tool name.
            args: Tool arguments parsed from the model's tool_call.

        Returns:
            str: Tool output as a string.
        """
        tool = _TOOL_INSTANCES.get(name)
        if tool is None:
            return f"Unknown tool: {name}"
        try:
            return await tool.execute(**(args or {}))
        except Exception as e:
            return f"Error in {name}: {e}"

    def _preview(self, args: dict) -> str:
        """Build a short preview string for the CLI's tool-call line.

        Args:
            args: Parsed tool-call arguments.

        Returns:
            str: A short preview of the most informative argument.
        """
        if not isinstance(args, dict):
            return ""
        return str(
            args.get("command")
            or args.get("file_path")
            or args.get("url")
            or args.get("query")
            or ""
        )

    async def run_query(self, prompt, system_prompt, cwd):
        """Run an agentic conversation loop until the model stops calling tools.

        Args:
            prompt: The initial user prompt.
            system_prompt: System instructions for the model.
            cwd: Informational — not applied (tools accept it as an arg when needed).

        Yields:
            dict: Standardized message dicts (system, text, tool_use, result, error).
        """
        yield {"type": "system", "content": f"openai-compat/{self.model}"}

        messages: list[dict] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ]
        total_in = 0
        total_out = 0

        for turn in range(self.max_turns):
            text_chunks: list[str] = []
            # OpenAI streams tool_calls in fragments — accumulate by index slot
            tool_calls: dict[int, dict] = {}

            try:
                stream = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=self.tools,
                    stream=True,
                    stream_options={"include_usage": True},
                )

                async for chunk in stream:
                    if chunk.usage:
                        total_in += chunk.usage.prompt_tokens
                        total_out += chunk.usage.completion_tokens
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta

                    if delta.content:
                        text_chunks.append(delta.content)
                        yield {"type": "text", "content": delta.content}

                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            slot = tool_calls.setdefault(tc.index, {"id": "", "name": "", "args_raw": ""})
                            if tc.id:
                                slot["id"] = tc.id
                            if tc.function:
                                if tc.function.name:
                                    slot["name"] = tc.function.name
                                if tc.function.arguments:
                                    slot["args_raw"] += tc.function.arguments
            except Exception as e:
                yield {"type": "error", "content": f"API error: {e}"}
                return

            text_final = "".join(text_chunks)

            # Build the assistant message exactly as the API expects it back
            assistant_msg: dict = {"role": "assistant", "content": text_final or None}
            if tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tool_calls[i]["id"],
                        "type": "function",
                        "function": {
                            "name": tool_calls[i]["name"],
                            "arguments": tool_calls[i]["args_raw"] or "{}",
                        },
                    }
                    for i in sorted(tool_calls.keys())
                ]
            messages.append(assistant_msg)

            if not tool_calls:
                yield {
                    "type": "result",
                    "content": text_final,
                    "cost": None,
                    "turns": turn + 1,
                    "tokens": total_in + total_out,
                }
                return

            # Execute every requested tool, append responses, then loop
            for idx in sorted(tool_calls.keys()):
                tc = tool_calls[idx]
                try:
                    args = json.loads(tc["args_raw"] or "{}")
                except json.JSONDecodeError:
                    args = {}
                yield {"type": "tool_use", "name": tc["name"], "preview": self._preview(args)}
                output = await self._execute_tool(tc["name"], args)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": output,
                })

        yield {"type": "error", "content": f"Hit max_turns={self.max_turns} without completion."}
