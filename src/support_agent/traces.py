"""Conversation traces saved to disk as JSON, one file per conversation."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass
class TurnTrace:
    user: str
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    reply: str = ""
    latency_s: float = 0.0
    events: list[dict[str, Any]] = field(default_factory=list)
    _t0: float = field(default_factory=time.perf_counter, repr=False)

    def add(self, kind: str, **data: Any) -> None:
        """Record a model call, tool call or guardrail decision."""
        self.events.append({"type": kind, "t": round(time.perf_counter() - self._t0, 4), **data})

    def finish(self, reply: str) -> None:
        self.reply = reply
        self.latency_s = round(time.perf_counter() - self._t0, 4)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("_t0")
        return d


class TraceStore:
    """Appends turns to ``<trace_dir>/<conversation_id>.json``. Pass None to disable."""

    def __init__(self, trace_dir: Path | None) -> None:
        self.trace_dir = trace_dir
        if trace_dir:
            trace_dir.mkdir(parents=True, exist_ok=True)

    def path(self, conversation_id: str) -> Path | None:
        return self.trace_dir / f"{conversation_id}.json" if self.trace_dir else None

    def append(self, conversation_id: str, customer: str, turn: TurnTrace) -> None:
        path = self.path(conversation_id)
        if path is None:
            return
        data = (
            json.loads(path.read_text())
            if path.exists()
            else {"conversation_id": conversation_id, "customer": customer, "turns": []}
        )
        data["turns"].append(turn.to_dict())
        path.write_text(json.dumps(data, indent=2, default=str))

    def load(self, conversation_id: str) -> dict[str, Any] | None:
        path = self.path(conversation_id)
        return json.loads(path.read_text()) if path and path.exists() else None
