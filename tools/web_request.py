import httpx
from .base import Tool
from ._helpers import random_ua


class WebRequestTool(Tool):
    """Make an HTTP/HTTPS request and return the response."""

    name = "web_request"
    description = "Make an HTTP/HTTPS request. Use for web reconnaissance, API testing, downloading files, probing endpoints."
    args = {
        "url": {"type": "string", "description": "The URL to request."},
        "method": {"type": "string", "description": "HTTP method.", "enum": ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"], "optional": True},
        "headers": {"type": "object", "description": "Request headers.", "optional": True},
        "body": {"type": "string", "description": "Request body for POST/PUT/PATCH.", "optional": True},
        "follow_redirects": {"type": "boolean", "description": "Whether to follow redirects.", "optional": True},
    }

    async def execute(self, url: str, method: str = "GET", headers: dict | None = None,
                      body: str | None = None, follow_redirects: bool = True) -> str:
        """Send an HTTP request and return the formatted response.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional headers dict.
            body: Optional request body.
            follow_redirects: Whether to follow redirects.

        Returns:
            str: Status line + headers + body (truncated to 50KB).
        """
        merged_headers = {"User-Agent": random_ua(), **(headers or {})}
        try:
            async with httpx.AsyncClient(follow_redirects=follow_redirects, timeout=30) as client:
                req_kwargs = {"headers": merged_headers}
                if body and method.upper() in ("POST", "PUT", "PATCH"):
                    req_kwargs["content"] = body
                resp = await client.request(method.upper(), url, **req_kwargs)

            text = resp.text
            max_len = 50000
            truncated = text[:max_len] + (f"\n... [truncated, {len(text)} total chars]" if len(text) > max_len else "")
            return (
                f"HTTP {resp.status_code} {resp.reason_phrase}\n"
                f"Headers: {dict(resp.headers)}\n\n"
                f"{truncated}"
            )
        except Exception as e:
            return f"Request error: {e}"
