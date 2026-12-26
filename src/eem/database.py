from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Checkpoint:
    source_file: str
    session_id: str
    file_generation: str
    last_committed_offset: int
    file_fingerprint: str
    last_ingested_at: str
    status: str


@dataclass(frozen=True)
class RawEvent:
    event_id: str
    byte_offset: int
    raw_json: bytes
    parse_status: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class BronzeDatabase:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path.expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            str(self.database_path),
            check_same_thread=False,
            timeout=30,
        )
        self._connection.execute("PRAGMA busy_timeout = 30000")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA synchronous = NORMAL")
        self.initialize()

    def initialize(self) -> None:
        with self._lock:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS ingestion_checkpoints (
                    source_file TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    file_generation TEXT NOT NULL,
                    last_committed_offset INTEGER NOT NULL,
                    file_fingerprint TEXT NOT NULL,
                    last_ingested_at TEXT NOT NULL,
                    status TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS raw_events (
                    event_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    file_generation TEXT NOT NULL,
                    byte_offset INTEGER NOT NULL,
                    ingested_at TEXT NOT NULL,
                    raw_json BLOB NOT NULL,
                    parse_status TEXT NOT NULL,
                    UNIQUE (source_file, file_generation, byte_offset)
                );

                CREATE INDEX IF NOT EXISTS raw_events_session_idx
                    ON raw_events (session_id, ingested_at);
                """
            )

    def get_checkpoint(self, source_file: str) -> Checkpoint | None:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT source_file, session_id, file_generation,
                       last_committed_offset, file_fingerprint,
                       last_ingested_at, status
                FROM ingestion_checkpoints
                WHERE source_file = ?
                """,
                (source_file,),
            ).fetchone()
        if row is None:
            return None
        return Checkpoint(*row)

    def store_batch(
        self,
        *,
        source_file: str,
        session_id: str,
        file_generation: str,
        last_committed_offset: int,
        file_fingerprint: str,
        status: str,
        events: Iterable[RawEvent],
    ) -> None:
        ingested_at = utc_now()
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                for event in events:
                    cursor = self._connection.execute(
                        """
                        INSERT INTO raw_events (
                            event_id, session_id, source_file, file_generation,
                            byte_offset, ingested_at, raw_json, parse_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT (source_file, file_generation, byte_offset)
                        DO NOTHING
                        """,
                        (
                            event.event_id,
                            session_id,
                            source_file,
                            file_generation,
                            event.byte_offset,
                            ingested_at,
                            event.raw_json,
                            event.parse_status,
                        ),
                    )
                    if cursor.rowcount == 0:
                        existing = self._connection.execute(
                            """
                            SELECT raw_json
                            FROM raw_events
                            WHERE source_file = ?
                              AND file_generation = ?
                              AND byte_offset = ?
                            """,
                            (source_file, file_generation, event.byte_offset),
                        ).fetchone()
                        if existing is None or existing[0] != event.raw_json:
                            raise sqlite3.IntegrityError(
                                "Conflicting raw event at an existing offset"
                            )

                self._connection.execute(
                    """
                    INSERT INTO ingestion_checkpoints (
                        source_file, session_id, file_generation,
                        last_committed_offset, file_fingerprint,
                        last_ingested_at, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (source_file) DO UPDATE SET
                        session_id = excluded.session_id,
                        file_generation = excluded.file_generation,
                        last_committed_offset = excluded.last_committed_offset,
                        file_fingerprint = excluded.file_fingerprint,
                        last_ingested_at = excluded.last_ingested_at,
                        status = excluded.status
                    """,
                    (
                        source_file,
                        session_id,
                        file_generation,
                        last_committed_offset,
                        file_fingerprint,
                        ingested_at,
                        status,
                    ),
                )
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise

    def stats(self) -> tuple[int, int, tuple[str, str] | None]:
        with self._lock:
            sessions = self._connection.execute(
                """
                SELECT COUNT(DISTINCT session_id)
                FROM ingestion_checkpoints
                """
            ).fetchone()[0]
            events = self._connection.execute(
                "SELECT COUNT(*) FROM raw_events"
            ).fetchone()[0]
            recent = self._connection.execute(
                """
                SELECT session_id, last_ingested_at
                FROM ingestion_checkpoints
                ORDER BY last_ingested_at DESC
                LIMIT 1
                """
            ).fetchone()
        return sessions, events, recent

    def close(self) -> None:
        with self._lock:
            self._connection.close()

