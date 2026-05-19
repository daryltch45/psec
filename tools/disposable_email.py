import secrets
import string
import httpx
from .base import Tool


MAIL_TM_API = "https://api.mail.tm"


def _random_word(length: int = 10) -> str:
    """Generate a random lowercase string.

    Args:
        length: Number of characters.

    Returns:
        str: Random alphabetic string.
    """
    return "".join(secrets.choice(string.ascii_lowercase) for _ in range(length))


class DisposableEmailTool(Tool):
    """Create disposable email inboxes and check incoming mail (mail.tm)."""

    name = "disposable_email"
    description = "Create a disposable email inbox or check incoming mail. Backed by mail.tm. Use to test signup flows, password resets, confirmation links. Actions: 'create' (new inbox), 'check' (list messages), 'read' (read message body)."
    args = {
        "action": {"type": "string", "description": "Action to perform.", "enum": ["create", "check", "read"]},
        "address": {"type": "string", "description": "Email address (required for 'check' and 'read').", "optional": True},
        "password": {"type": "string", "description": "Password from 'create' (required for 'check' and 'read').", "optional": True},
        "message_id": {"type": "string", "description": "Message ID to read (required for 'read').", "optional": True},
    }

    async def execute(self, action: str, address: str | None = None,
                      password: str | None = None, message_id: str | None = None) -> str:
        """Drive the mail.tm API based on the requested action.

        Args:
            action: create | check | read.
            address: Email address (for check/read).
            password: Account password (for check/read).
            message_id: Specific message ID (for read).

        Returns:
            str: Action result (credentials, message list, or message body).
        """
        try:
            async with httpx.AsyncClient(timeout=30, base_url=MAIL_TM_API) as client:
                if action == "create":
                    domains = (await client.get("/domains")).json()
                    items = domains.get("hydra:member") or domains.get("member") or []
                    if not items:
                        return "No mail.tm domains available."
                    domain = items[0]["domain"]
                    addr = f"{_random_word()}@{domain}"
                    pw = secrets.token_urlsafe(16)
                    await client.post("/accounts", json={"address": addr, "password": pw})
                    return f"Created inbox:\n  address: {addr}\n  password: {pw}\n(Keep both — required for 'check' and 'read')."

                if action in ("check", "read"):
                    if not address or not password:
                        return "Error: 'address' and 'password' are required."
                    token = (await client.post("/token", json={"address": address, "password": password})).json().get("token")
                    if not token:
                        return "Auth failed — wrong credentials."
                    auth = {"Authorization": f"Bearer {token}"}

                    if action == "check":
                        data = (await client.get("/messages", headers=auth)).json()
                        msgs = data.get("hydra:member") or data.get("member") or []
                        if not msgs:
                            return "Inbox is empty."
                        out = [f"Inbox ({len(msgs)} messages):"]
                        for m in msgs[:20]:
                            out.append(f"  id={m['id']}  from={m['from']['address']}  subject={m['subject']!r}")
                        return "\n".join(out)

                    if not message_id:
                        return "Error: 'message_id' is required for action='read'."
                    data = (await client.get(f"/messages/{message_id}", headers=auth)).json()
                    body = data.get("text") or data.get("html", [""])[0] if isinstance(data.get("html"), list) else data.get("html", "")
                    return (
                        f"From: {data.get('from', {}).get('address')}\n"
                        f"Subject: {data.get('subject')}\n"
                        f"Date: {data.get('createdAt')}\n\n{body}"
                    )

                return f"Unknown action: {action}"
        except Exception as e:
            return f"Mail error: {e}"
