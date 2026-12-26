import json
import sqlite3

import pytest

from eem.database import BronzeDatabase
from eem.ingestion import IngestionService


def write_events(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"".join(
            json.dumps(record, separators=(",", ":")).encode("utf-8") + b"\n"
            for record in records
        )
    )


def test_initial_ingestion_preserves_raw_records(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    write_events(source, [{"id": "1", "type": "test", "timestamp": "x"}])

    service = IngestionService(db, tmp_path / "sessions")
    assert service.ingest_file(source) == 1

    row = db._connection.execute(
        "SELECT event_id, raw_json, parse_status FROM raw_events"
    ).fetchone()
    assert row[0] == "1"
    assert json.loads(row[1])["timestamp"] == "x"
    assert row[2] == "valid"
    db.close()


def test_append_and_repeated_notifications_are_idempotent(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    write_events(source, [{"id": "1"}])
    service = IngestionService(db, tmp_path / "sessions")

    service.ingest_file(source)
    with source.open("ab") as file:
        file.write(b'{"id":"2"}\n')
    assert service.ingest_file(source) == 1
    assert service.ingest_file(source) == 0
    assert db._connection.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0] == 2
    db.close()


def test_incomplete_record_waits_for_completion(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\n{"id":')

    service = IngestionService(db, tmp_path / "sessions")
    assert service.ingest_file(source) == 1
    checkpoint = db.get_checkpoint(str(source.resolve()))
    assert checkpoint.last_committed_offset == len(b'{"id":"1"}\n')

    with source.open("ab") as file:
        file.write(b'"2"}\n')
    assert service.ingest_file(source) == 1
    assert db._connection.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0] == 2
    db.close()


def test_malformed_record_is_preserved(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\nnot-json\n')

    service = IngestionService(db, tmp_path / "sessions")
    assert service.ingest_file(source) == 2

    rows = db._connection.execute(
        "SELECT raw_json, parse_status FROM raw_events ORDER BY byte_offset"
    ).fetchall()
    assert rows[1] == (b"not-json", "malformed")
    db.close()


def test_database_failure_rolls_back_events_and_checkpoint(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    db._connection.execute(
        """
        CREATE TRIGGER fail_raw_insert
        BEFORE INSERT ON raw_events
        BEGIN
            SELECT RAISE(ABORT, 'forced failure');
        END
        """
    )
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    write_events(source, [{"id": "1"}])

    with pytest.raises(sqlite3.IntegrityError):
        IngestionService(db, tmp_path / "sessions").ingest_file(source)

    assert db._connection.execute(
        "SELECT COUNT(*) FROM raw_events"
    ).fetchone()[0] == 0
    assert db.get_checkpoint(str(source.resolve())) is None
    db.close()

