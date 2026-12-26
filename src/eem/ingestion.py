from __future__ import annotations

import hashlib
import json
import logging
import threading
import uuid
from pathlib import Path
from typing import BinaryIO

from .database import BronzeDatabase, RawEvent


SAMPLE_SIZE = 64 * 1024


def _event_id(raw_json: bytes, parsed: object) -> str:
    if isinstance(parsed, dict) and parsed.get("id") is not None:
        return str(parsed["id"])
    return hashlib.sha256(raw_json).hexdigest()


def _parse_record(raw_json: bytes, byte_offset: int) -> RawEvent:
    try:
        parsed = json.loads(raw_json)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return RawEvent(
            event_id=hashlib.sha256(raw_json).hexdigest(),
            byte_offset=byte_offset,
            raw_json=raw_json,
            parse_status="malformed",
        )
    return RawEvent(
        event_id=_event_id(raw_json, parsed),
        byte_offset=byte_offset,
        raw_json=raw_json,
        parse_status="valid",
    )


def _fingerprint(file: BinaryIO, offset: int) -> str:
    file.seek(0)
    prefix = file.read(min(offset, SAMPLE_SIZE))
    tail = b""
    if offset > SAMPLE_SIZE:
        file.seek(offset - SAMPLE_SIZE)
        tail = file.read(SAMPLE_SIZE)
    return hashlib.sha256(prefix + tail).hexdigest()


class IngestionService:
    def __init__(
        self,
        database: BronzeDatabase,
        source_dir: Path,
        logger: logging.Logger | None = None,
    ) -> None:
        self.database = database
        self.source_dir = source_dir.expanduser().resolve()
        self.logger = logger or logging.getLogger(__name__)
        self._lock = threading.RLock()

    def discover(self) -> list[Path]:
        self.source_dir.mkdir(parents=True, exist_ok=True)
        files = sorted(self.source_dir.rglob("events.jsonl"))
        for path in files:
            self.logger.info("Session %s discovered", path.parent.name)
        return files

    def reconcile(self) -> int:
        failures = 0
        for path in self.discover():
            try:
                self.ingest_file(path)
            except Exception:
                failures += 1
                self.logger.exception(
                    "Ingestion failure: session=%s source=%s",
                    path.parent.name,
                    path,
                )
        return failures

    def ingest_file(self, source_file: Path) -> int:
        source_file = source_file.expanduser().resolve()
        session_id = source_file.parent.name
        with self._lock:
            checkpoint = self.database.get_checkpoint(str(source_file))
            file_generation = checkpoint.file_generation if checkpoint else uuid.uuid4().hex
            offset = checkpoint.last_committed_offset if checkpoint else 0
            status = "active"

            with source_file.open("rb") as file:
                file.seek(0, 2)
                file_size = file.tell()
                if checkpoint and file_size < offset:
                    status = "truncated"
                    file_generation = uuid.uuid4().hex
                    offset = 0
                    self.logger.warning(
                        "File truncation detected: session=%s source=%s",
                        session_id,
                        source_file,
                    )
                elif checkpoint and _fingerprint(file, offset) != checkpoint.file_fingerprint:
                    status = "replaced"
                    file_generation = uuid.uuid4().hex
                    offset = 0
                    self.logger.warning(
                        "File replacement detected: session=%s source=%s",
                        session_id,
                        source_file,
                    )

                file.seek(offset)
                appended = file.read()
                events: list[RawEvent] = []
                cursor = 0
                while True:
                    newline = appended.find(b"\n", cursor)
                    if newline < 0:
                        break
                    raw_json = appended[cursor:newline]
                    events.append(_parse_record(raw_json, offset + cursor))
                    cursor = newline + 1
                next_offset = offset + cursor
                fingerprint = _fingerprint(file, next_offset)

            self.database.store_batch(
                source_file=str(source_file),
                session_id=session_id,
                file_generation=file_generation,
                last_committed_offset=next_offset,
                file_fingerprint=fingerprint,
                status=status,
                events=events,
            )

            if events:
                self.logger.info(
                    "Ingested %d records, bytes %d-%d",
                    len(events),
                    offset,
                    next_offset,
                )
                for event in events:
                    if event.parse_status == "malformed":
                        self.logger.warning(
                            "Malformed record encountered: session=%s offset=%d",
                            session_id,
                            event.byte_offset,
                        )
            self.logger.info(
                "Checkpoint updated: %s -> %d",
                session_id,
                next_offset,
            )
            return len(events)

