"""Shared helpers used by multiple tools."""
import random
import shlex
from pathlib import Path


USER_AGENTS = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]


def random_ua() -> str:
    """Return a random User-Agent string.

    Returns:
        str: One of the desktop browser UA strings.
    """
    return random.choice(USER_AGENTS)


def shell_quote(value) -> str:
    """Shell-escape a value safely for bash.

    Args:
        value: The value to quote.

    Returns:
        str: Single-quoted, safe-to-paste shell argument.
    """
    if value is None:
        return "''"
    return shlex.quote(str(value))


def format_size(num_bytes: int) -> str:
    """Format a byte count as a human-readable size.

    Args:
        num_bytes: Size in bytes.

    Returns:
        str: e.g. "12.3K", "4.5M".
    """
    if num_bytes < 1024:
        return f"{num_bytes}B"
    if num_bytes < 1024 ** 2:
        return f"{num_bytes / 1024:.1f}K"
    if num_bytes < 1024 ** 3:
        return f"{num_bytes / 1024 ** 2:.1f}M"
    return f"{num_bytes / 1024 ** 3:.1f}G"


def psec_home() -> Path:
    """Return (and create if needed) the psec home directory.

    Returns:
        Path: ~/.psec/
    """
    home = Path.home() / ".psec"
    home.mkdir(parents=True, exist_ok=True)
    return home
