from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    source_dir: Path
    database_path: Path
    log_level: str
    reconcile_interval: float

    @classmethod
    def from_args(cls, args) -> Config:
        source_dir = args.source_dir or os.getenv(
            "EEM_SOURCE_DIR",
            str(Path.home() / ".copilot" / "session-state"),
        )
        database_path = args.database_path or os.getenv(
            "EEM_DATABASE_PATH",
            str(Path.home() / ".copilot" / "eem-bronze.sqlite3"),
        )
        log_level = args.log_level or os.getenv("EEM_LOG_LEVEL", "INFO")
        reconcile_interval = args.reconcile_interval
        if reconcile_interval is None:
            reconcile_interval = float(
                os.getenv("EEM_RECONCILE_INTERVAL", "300")
            )

        return cls(
            source_dir=Path(source_dir).expanduser().resolve(),
            database_path=Path(database_path).expanduser().resolve(),
            log_level=log_level.upper(),
            reconcile_interval=float(reconcile_interval),
        )

    def validate(self) -> None:
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Unsupported log level: {self.log_level}")
        if self.reconcile_interval <= 0:
            raise ValueError("Reconciliation interval must be greater than zero")

