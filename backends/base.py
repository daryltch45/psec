from abc import ABC, abstractmethod


class BaseBackend(ABC):
    """Base class for all LLM backends (Claude SDK, Anthropic API, OpenAI API)."""

    def __init__(self, model: str, max_turns: int = 200, thinking_budget: int = 32000):
        """Initialize the backend with model configuration.

        Args:
            model: The model identifier (e.g. "claude-opus-4-7").
            max_turns: Maximum number of agent turns per query.
            thinking_budget: Token budget for extended thinking.
        """
        self.model = model
        self.max_turns = max_turns
        self.thinking_budget = thinking_budget

    @abstractmethod
    async def run_query(self, prompt: str, system_prompt: str, cwd: str):
        """Send a prompt to the LLM and yield message dicts as they stream back.

        Args:
            prompt: The user prompt to send.
            system_prompt: System instructions for the LLM.
            cwd: Working directory for tool execution.

        Yields:
            dict: One of four message types:
                {"type": "text", "content": "..."}
                {"type": "tool_use", "name": "...", "preview": "..."}
                {"type": "result", "cost": ..., "turns": ..., "tokens": ...}
                {"type": "error", "content": "..."}
        """
        pass
