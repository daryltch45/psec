from .base import Tool
from .execute_command import ExecuteCommandTool
from ._helpers import shell_quote


class PythonExecuteTool(Tool):
    """Execute a Python snippet inline via python3 -c."""

    name = "python_execute"
    description = "Execute a Python script inline. Use for data processing, exploit development, custom tooling, payload generation."
    args = {
        "code": {"type": "string", "description": "Python code to execute."},
        "timeout": {"type": "integer", "description": "Timeout in seconds (default 60).", "optional": True},
    }

    async def execute(self, code: str, timeout: int = 60) -> str:
        """Run a Python snippet using python3 -c.

        Args:
            code: Python source to execute.
            timeout: Maximum seconds to wait.

        Returns:
            str: Combined stdout/stderr from the Python process.
        """
        cmd = f"python3 -c {shell_quote(code)}"
        return await ExecuteCommandTool().execute(command=cmd, timeout=timeout)
