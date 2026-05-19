import os
import asyncio
import httpx
from .base import Tool


CAPTCHA_API_KEY = os.getenv("CAPTCHA_API_KEY", "")
BASE_URL = "https://2captcha.com"


class SolveCaptchaTool(Tool):
    """Solve a CAPTCHA via 2Captcha API."""

    name = "solve_captcha"
    description = "Solve a CAPTCHA via 2Captcha API. Supports reCAPTCHA v2, hCaptcha, Cloudflare Turnstile, and image CAPTCHAs. Requires CAPTCHA_API_KEY env var."
    args = {
        "type": {"type": "string", "description": "CAPTCHA type.", "enum": ["recaptcha_v2", "hcaptcha", "turnstile", "image"]},
        "site_key": {"type": "string", "description": "Site key from the target page (required for recaptcha/hcaptcha/turnstile).", "optional": True},
        "page_url": {"type": "string", "description": "URL where the captcha appears (required for recaptcha/hcaptcha/turnstile).", "optional": True},
        "image_base64": {"type": "string", "description": "Base64-encoded image (required for type='image').", "optional": True},
    }

    async def execute(self, type: str, site_key: str | None = None, page_url: str | None = None,
                      image_base64: str | None = None) -> str:
        """Submit a CAPTCHA to 2Captcha and poll until solved.

        Args:
            type: recaptcha_v2 | hcaptcha | turnstile | image.
            site_key: Public site key (for non-image types).
            page_url: URL where the captcha appears.
            image_base64: Base64 image (for image type).

        Returns:
            str: Solved token, or error message.
        """
        if not CAPTCHA_API_KEY:
            return "Error: CAPTCHA_API_KEY env var not set. Sign up at 2captcha.com and add it to your .env."

        type_map = {
            "recaptcha_v2": "userrecaptcha",
            "hcaptcha":     "hcaptcha",
            "turnstile":    "turnstile",
            "image":        "base64",
        }
        method = type_map.get(type)
        if not method:
            return f"Unknown captcha type: {type}"

        payload = {"key": CAPTCHA_API_KEY, "method": method, "json": 1}
        if type == "image":
            if not image_base64:
                return "Error: image_base64 required for type='image'."
            payload["body"] = image_base64
        else:
            if not site_key or not page_url:
                return "Error: site_key and page_url required."
            payload["sitekey"] = site_key
            payload["pageurl"] = page_url

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                sub = (await client.post(f"{BASE_URL}/in.php", data=payload)).json()
                if sub.get("status") != 1:
                    return f"Submit failed: {sub.get('request') or sub}"
                captcha_id = sub["request"]

                # Poll up to 120s (15 attempts at 8s intervals)
                for _ in range(15):
                    await asyncio.sleep(8)
                    res = (await client.get(
                        f"{BASE_URL}/res.php",
                        params={"key": CAPTCHA_API_KEY, "action": "get", "id": captcha_id, "json": 1},
                    )).json()
                    if res.get("status") == 1:
                        return f"Solved token: {res['request']}"
                    if res.get("request") != "CAPCHA_NOT_READY":
                        return f"Solve failed: {res.get('request')}"

                return "Timed out waiting for solution."
        except Exception as e:
            return f"Captcha error: {e}"
