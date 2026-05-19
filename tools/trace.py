import json
from datetime import datetime, timezone
from .base import Tool
from ._helpers import psec_home


class SaveTraceTool(Tool):
    """Save an execution trace for self-optimization."""

    name = "save_trace"
    description = "Save an execution trace for self-optimization. Record what worked, what failed, lessons learned after complex tasks."
    args = {
        "task": {"type": "string", "description": "Brief task description."},
        "approach": {"type": "string", "description": "The approach used."},
        "outcome": {"type": "string", "description": "Result: success, partial, or failure."},
        "score": {"type": "number", "description": "Optional score 0-10.", "optional": True},
        "notes": {"type": "string", "description": "Lessons learned.", "optional": True},
    }

    async def execute(self, task: str, approach: str, outcome: str,
                      score: float | None = None, notes: str | None = None) -> str:
        """Append a trace record to ~/.psec/traces/.

        Args:
            task: Task summary.
            approach: Approach used.
            outcome: success | partial | failure.
            score: Optional 0-10 effectiveness rating.
            notes: Optional free-form notes.

        Returns:
            str: Confirmation string.
        """
        traces_dir = psec_home() / "traces"
        traces_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
        trace = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task": task, "approach": approach, "outcome": outcome,
            "score": score, "notes": notes or "",
        }
        (traces_dir / f"trace-{ts}.json").write_text(json.dumps(trace, indent=2), encoding="utf-8")
        return f"Trace saved: {task} (outcome: {outcome})"
