import re
import urllib.parse
import httpx
from .base import Tool
from ._helpers import random_ua


class SearchWebTool(Tool):
    """Search the web via DuckDuckGo HTML."""

    name = "search_web"
    description = "Search the web via DuckDuckGo. Use to find exploits, CVEs, tool documentation, attack techniques."
    args = {
        "query": {"type": "string", "description": "The search query."},
    }

    async def execute(self, query: str) -> str:
        """Run a DuckDuckGo HTML search and parse the results.

        Args:
            query: Search terms.

        Returns:
            str: Top results formatted as markdown.
        """
        encoded = urllib.parse.quote(query)
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(
                    f"https://html.duckduckgo.com/html/?q={encoded}",
                    headers={
                        "User-Agent": random_ua(),
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    content=f"q={encoded}",
                )
            html = resp.text

            results = []
            for m in re.finditer(
                r'<a[^>]+class="result__a"[^>]*href="([^"]*)"[^>]*>([^<]*(?:<[^>]*>[^<]*)*)</a>',
                html, re.IGNORECASE,
            ):
                raw_url = m.group(1).split("/?uddg=")[-1].split("&")[0] if "/?uddg=" in m.group(1) else m.group(1)
                try:
                    decoded_url = urllib.parse.unquote(raw_url)
                except Exception:
                    decoded_url = raw_url
                title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                results.append({"url": decoded_url, "title": title})

            snippets = []
            for m in re.finditer(
                r'<a[^>]+class="result__snippet"[^>]*>([^<]*(?:<[^>]*>[^<]*)*)</a>',
                html, re.IGNORECASE,
            ):
                snippets.append(re.sub(r"<[^>]+>", "", m.group(1)).strip())
            for i, snip in enumerate(snippets):
                if i < len(results):
                    results[i]["snippet"] = snip

            if not results:
                return f'No search results found for "{query}".'

            out = [f'Search results for "{query}":', ""]
            for r in results[:10]:
                out.append(f"- **{r.get('title') or 'No title'}**")
                out.append(f"  {r['url']}")
                if r.get("snippet"):
                    out.append(f"  {r['snippet']}")
                out.append("")
            return "\n".join(out)
        except Exception as e:
            return f"Search error: {e}"
