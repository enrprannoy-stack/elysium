import os

from eem.database import BronzeDatabase
from eem.ingestion import IngestionService


def test_truncation_starts_a_new_generation(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\n{"id":"2"}\n')
    service = IngestionService(db, tmp_path / "sessions")
    service.ingest_file(source)
    old_generation = db.get_checkpoint(str(source.resolve())).file_generation

    source.write_bytes(b'{"id":"new"}\n')
    service.ingest_file(source)
    checkpoint = db.get_checkpoint(str(source.resolve()))

    assert checkpoint.file_generation != old_generation
    assert checkpoint.status == "truncated"
    assert checkpoint.last_committed_offset == len(b'{"id":"new"}\n')
    assert db._connection.execute(
        "SELECT COUNT(*) FROM raw_events"
    ).fetchone()[0] == 3
    db.close()


def test_replacement_starts_a_new_generation(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"old"}\n')
    service = IngestionService(db, tmp_path / "sessions")
    service.ingest_file(source)
    old_generation = db.get_checkpoint(str(source.resolve())).file_generation

    replacement = source.with_suffix(".replacement")
    replacement.write_bytes(b'{"id":"replacement"}\n')
    os.replace(replacement, source)
    service.ingest_file(source)
    checkpoint = db.get_checkpoint(str(source.resolve()))

    assert checkpoint.file_generation != old_generation
    assert checkpoint.status == "replaced"
    assert db._connection.execute(
        "SELECT COUNT(*) FROM raw_events"
    ).fetchone()[0] == 2
    db.close()

