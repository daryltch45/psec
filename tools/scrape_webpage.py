import re
import httpx
from .base import Tool
from ._helpers import random_ua


class ScrapeWebpageTool(Tool):
    """Scrape a webpage and extract clean readable text."""

    name = "scrape_webpage"
    description = "Scrape a webpage and extract readable text content. Strips HTML tags, scripts, styles. Use for reading documentation, CVE details, exploit-db, blog posts."
    args = {
        "url": {"type": "string", "description": "URL of the webpage to scrape."},
        "max_length": {"type": "integer", "description": "Maximum text length (default 30000).", "optional": True},
    }

    async def execute(self, url: str, max_length: int = 30000) -> str:
        """Fetch a URL and return a readable plaintext version.

        Args:
            url: Target URL.
            max_length: Maximum characters to return.

        Returns:
            str: Title + cleaned-up body text.
        """
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
                resp = await client.get(url, headers={
                    "User-Agent": random_ua(),
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                })
            if resp.status_code >= 400:
                return f"HTTP Error {resp.status_code}: {resp.reason_phrase}"

            content_type = resp.headers.get("content-type", "")
            html = resp.text
            if "html" not in content_type:
                return html[:max_length]

            title_match = re.search(r"<title[^>]*>([^<]*)</title>", html, re.IGNORECASE)
            title = title_match.group(1).strip() if title_match else "No title"

            text = re.sub(r"<(script|style|nav|footer|header|svg)[^>]*>[\s\S]*?</\1>", "", html, flags=re.IGNORECASE)

            def block_to_newline(m):
                low = m.group(0).lower()
                if low.startswith("<br"): return "\n"
                if low.startswith("</p"): return "\n\n"
                if low.startswith(("</div", "</li", "</tr")): return "\n"
                if low.startswith("<li"): return "- "
                if low.startswith("</h"): return "\n\n"
                if low.startswith("<h"): return "\n## "
                if low.startswith(("<td", "<th")): return " | "
                return ""

            text = re.sub(r"<br\s*/?>|</p>|</div>|</li>|<li[^>]*>|</h[1-6]>|<h[1-6][^>]*>|</tr>|<td[^>]*>|<th[^>]*>",
                          block_to_newline, text, flags=re.IGNORECASE)
            text = re.sub(r'<a[^>]*href="([^"]*)"[^>]*>([^<]*)</a>', r"\2 (\1)", text, flags=re.IGNORECASE)
            text = re.sub(r"<[^>]+>", "", text)

            entities = {"nbsp": " ", "amp": "&", "lt": "<", "gt": ">", "quot": '"', "#39": "'"}
            text = re.sub(r"&(nbsp|amp|lt|gt|quot|#39);", lambda m: entities.get(m.group(1), m.group(0)), text)
            text = re.sub(r"\n{3,}", "\n\n", text)
            text = re.sub(r"[ \t]+", " ", text).strip()

            result = f"**{title}**\n{url}\n\n{text}"
            if len(result) > max_length:
                result = result[:max_length] + "\n\n... [truncated]"
            return result
        except Exception as e:
            return f"Scrape error: {e}"
