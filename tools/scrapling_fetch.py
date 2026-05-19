from pathlib import Path
from .base import Tool
from .execute_command import ExecuteCommandTool
from ._helpers import shell_quote


class ScraplingFetchTool(Tool):
    """Advanced web scraping via Scrapling — bypass anti-bot, render JS."""

    name = "scrapling_fetch"
    description = "Advanced web scraping powered by Scrapling. Modes: 'basic' (fast HTTP + TLS spoofing), 'stealth' (anti-bot/Cloudflare bypass), 'dynamic' (full Playwright browser). Supports CSS/XPath selectors."
    args = {
        "url": {"type": "string", "description": "URL to scrape."},
        "mode": {"type": "string", "description": "Fetcher mode.", "enum": ["basic", "stealth", "dynamic"], "optional": True},
        "css_selector": {"type": "string", "description": "CSS selector to extract elements.", "optional": True},
        "xpath": {"type": "string", "description": "XPath selector to extract elements.", "optional": True},
        "proxy": {"type": "string", "description": "Proxy URL.", "optional": True},
        "solve_cloudflare": {"type": "boolean", "description": "Solve Cloudflare challenges in stealth mode.", "optional": True},
    }

    async def execute(self, url: str, mode: str = "basic", css_selector: str | None = None,
                      xpath: str | None = None, proxy: str | None = None,
                      solve_cloudflare: bool = True) -> str:
        """Invoke the scrapling_bridge.py CLI and return its JSON output.

        Args:
            url: Target URL.
            mode: basic | stealth | dynamic.
            css_selector: Optional CSS selector for extraction.
            xpath: Optional XPath selector.
            proxy: Optional proxy URL.
            solve_cloudflare: Solve Cloudflare in stealth mode.

        Returns:
            str: Scraped JSON output.
        """
        bridge = Path(__file__).resolve().parent.parent / "mcp_server" / "scrapling_bridge.py"
        if not bridge.exists():
            return f"Error: scrapling_bridge.py not found at {bridge}"

        cmd = f"python3 {shell_quote(str(bridge))} {shell_quote(url)} --mode {shell_quote(mode)}"
        if css_selector:
            cmd += f" --css {shell_quote(css_selector)}"
        if xpath:
            cmd += f" --xpath {shell_quote(xpath)}"
        if proxy:
            cmd += f" --proxy {shell_quote(proxy)}"
        if not solve_cloudflare:
            cmd += " --no-cloudflare"

        return await ExecuteCommandTool().execute(command=cmd, timeout=60)
