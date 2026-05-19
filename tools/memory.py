import json
import uuid
from datetime import datetime, timezone
from .base import Tool
from ._helpers import psec_home


MEMORY_FILE = psec_home() / "memories.json"

CATEGORIES = ["target", "credential", "finding", "vulnerability", "network", "note", "tool_config"]


def _load() -> list[dict]:
    """Load all memories from disk.

    Returns:
        list[dict]: List of memory entries.
    """
    if not MEMORY_FILE.exists():
        return []
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _persist(items: list[dict]) -> None:
    """Persist memories back to disk.

    Args:
        items: Updated memory list.
    """
    MEMORY_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


class SaveMemoryTool(Tool):
    """Persist a memory entry to disk."""

    name = "save_memory"
    description = "Save important information to persistent memory. Use for targets, credentials, findings, network maps."
    args = {
        "category": {"type": "string", "description": "Category of memory.", "enum": CATEGORIES},
        "key": {"type": "string", "description": "Short descriptive key (e.g. 'target_ip')."},
        "value": {"type": "string", "description": "The information to remember."},
    }

    async def execute(self, category: str, key: str, value: str) -> str:
        """Upsert a memory entry by (category, key).

        Args:
            category: Memory category.
            key: Short identifier.
            value: Value to store.

        Returns:
            str: Confirmation string.
        """
        items = _load()
        now = datetime.now(timezone.utc).isoformat()
        for it in items:
            if it["category"] == category and it["key"] == key:
                it["value"] = value
                it["updated_at"] = now
                _persist(items)
                return f"Memory updated: [{category}] {key}"
        items.append({
            "id": str(uuid.uuid4()),
            "category": category, "key": key, "value": value,
            "created_at": now, "updated_at": now,
        })
        _persist(items)
        return f"Memory saved: [{category}] {key}"


class RecallMemoryTool(Tool):
    """Search persistent memory for previously stored information."""

    name = "recall_memory"
    description = "Search persistent memory for previously stored information."
    args = {
        "query": {"type": "string", "description": "Search query."},
        "category": {"type": "string", "description": "Optional category filter.", "enum": CATEGORIES, "optional": True},
    }

    async def execute(self, query: str, category: str | None = None) -> str:
        """Search memories by substring in key or value.

        Args:
            query: Search term.
            category: Optional category filter.

        Returns:
            str: Matching memories or 'no matches' string.
        """
        q = query.lower()
        items = _load()
        matches = [
            m for m in items
            if (category is None or m["category"] == category)
            and (q in m["key"].lower() or q in m["value"].lower())
        ]
        if not matches:
            return "No matching memories found."
        return "\n".join(f"[{m['category']}] {m['key']}: {m['value']}" for m in matches)
