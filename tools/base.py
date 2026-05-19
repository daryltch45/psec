from abc import ABC, abstractmethod
from typing import Final


class Tool(ABC):
    """Base class for all psec tools.

    Each tool defines its name, description, JSON-schema args, and an async
    execute() method. The same class is reused by the MCP server (to expose
    the tool over the protocol) and by the prompt renderer (to advertise the
    tool to the LLM).

    Subclasses must override the three class-level constants and implement
    execute(). The Final[...] annotations mark these as read-only metadata
    that type checkers will refuse to reassign.
    """

    name: Final[str] = ""
    description: Final[str] = ""
    args: Final[dict] = {}

    @abstractmethod
    async def execute(self, **kwargs) -> str:
        """Execute the tool with the given keyword arguments.

        Args:
            **kwargs: Arguments matching the keys defined in self.args.

        Returns:
            str: The tool's output as a string (sent back to the LLM).
        """
        pass

    @classmethod
    def to_mcp_schema(cls) -> dict:
        """Return the tool definition in MCP server format.

        Returns:
            dict: MCP-compatible tool descriptor with name, description, inputSchema.
        """
        return {
            "name": cls.name,
            "description": cls.description,
            "inputSchema": {
                "type": "object",
                "properties": cls.args,
                "required": [
                    key for key, schema in cls.args.items()
                    if not schema.get("optional", False)
                ],
            },
        }

    @classmethod
    def describe(cls) -> str:
        """Return a one-line description for the prompt tool list.

        Returns:
            str: Markdown-formatted line like "- **name**: description".
        """
        return f"- **{cls.name}**: {cls.description}"
