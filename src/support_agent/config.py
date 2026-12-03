"""Runtime settings read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    db_path: Path
    trace_dir: Path
    max_refund_usd: float
    refund_window_days: int = 30

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            db_path=Path(os.getenv("SUPPORT_DB_PATH", "data/commerce.db")),
            trace_dir=Path(os.getenv("SUPPORT_TRACE_DIR", "traces")),
            max_refund_usd=float(os.getenv("MAX_REFUND_USD", "150")),
        )
