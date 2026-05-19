import os
from pathlib import Path
from .base import Tool
from ._helpers import format_size


class ReadFileTool(Tool):
    """Read the contents of a file."""

    name = "read_file"
    description = "Read the contents of a file. Use for analyzing configs, logs, source code, scan results."
    args = {
        "path": {"type": "string", "description": "Absolute or relative path to the file."},
        "max_lines": {"type": "integer", "description": "Maximum number of lines to read (default 500).", "optional": True},
    }

    async def execute(self, path: str, max_lines: int = 500) -> str:
        """Read up to max_lines lines from the file.

        Args:
            path: File path.
            max_lines: Cap on number of lines returned.

        Returns:
            str: File contents (possibly truncated).
        """
        try:
            p = Path(path).expanduser().resolve()
            content = p.read_text(encoding="utf-8", errors="replace")
            lines = content.split("\n")
            if len(lines) > max_lines:
                return "\n".join(lines[:max_lines]) + f"\n\n... [truncated at {max_lines}/{len(lines)} lines]"
            return content
        except Exception as e:
            return f"Error reading file: {e}"


class WriteFileTool(Tool):
    """Write content to a file. Creates parent directories if needed."""

    name = "write_file"
    description = "Write content to a file. Creates parent directories if needed. Use for scripts, configs, payloads, reports."
    args = {
        "path": {"type": "string", "description": "Path where the file should be written."},
        "content": {"type": "string", "description": "The content to write."},
        "append": {"type": "boolean", "description": "If true, append instead of overwrite.", "optional": True},
    }

    async def execute(self, path: str, content: str, append: bool = False) -> str:
        """Write or append to a file, creating parent dirs.

        Args:
            path: Target path.
            content: Text to write.
            append: If True, append to existing file.

        Returns:
            str: Confirmation string with the resolved path.
        """
        try:
            p = Path(path).expanduser().resolve()
            p.parent.mkdir(parents=True, exist_ok=True)
            mode = "a" if append else "w"
            with open(p, mode, encoding="utf-8") as f:
                f.write(content)
            return f"File written: {p}"
        except Exception as e:
            return f"Error writing file: {e}"


class ListDirectoryTool(Tool):
    """List directory contents with file details."""

    name = "list_directory"
    description = "List the contents of a directory with file details."
    args = {
        "path": {"type": "string", "description": "Path to the directory."},
        "show_hidden": {"type": "boolean", "description": "Show dotfiles.", "optional": True},
    }

    async def execute(self, path: str, show_hidden: bool = False) -> str:
        """List a directory with type and size for each entry.

        Args:
            path: Directory path.
            show_hidden: Include hidden files.

        Returns:
            str: Formatted listing.
        """
        try:
            p = Path(path).expanduser().resolve()
            entries = sorted(p.iterdir(), key=lambda e: e.name.lower())
            rows = []
            for e in entries:
                if not show_hidden and e.name.startswith("."):
                    continue
                try:
                    stats = e.stat()
                    ent_type = "DIR" if e.is_dir() else "FILE"
                    size = format_size(stats.st_size) if e.is_file() else ""
                    rows.append(f"{ent_type:<5} {size:>10} {e.name}")
                except Exception:
                    rows.append(f"???   {e.name}")
            return f"Contents of {p}:\n" + "\n".join(rows)
        except Exception as e:
            return f"Error listing directory: {e}"
