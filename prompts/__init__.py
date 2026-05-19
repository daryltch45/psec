"""Prompt loader — reads .md prompt files and substitutes placeholders.

Prompts live as plain markdown files alongside this module. Each file may
contain $-prefixed placeholders (string.Template syntax) that are replaced
at load time with dynamic content like the tool list.

Example:
    # in scan.md
    You have these tools:
    $tool_list

Usage:
    from prompts import render_prompt
    system_prompt = render_prompt("scan")
"""
from pathlib import Path
from string import Template

from tools import describe_all


PROMPTS_DIR = Path(__file__).resolve().parent


def render_prompt(name: str, **extra) -> str:
    """Load a prompt template and substitute all placeholders.

    Args:
        name: The prompt file name without extension (e.g. "scan").
        **extra: Extra placeholder values beyond the defaults.

    Returns:
        str: The rendered prompt with all placeholders replaced.

    Raises:
        FileNotFoundError: If the prompt file does not exist.
    """
    path = PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")

    raw = path.read_text(encoding="utf-8")

    context = {
        "tool_list": describe_all(),
        **extra,
    }

    # safe_substitute leaves unknown $vars untouched instead of raising
    return Template(raw).safe_substitute(context)
