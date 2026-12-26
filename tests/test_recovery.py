from watchdog.events import FileCreatedEvent

from eem.database import BronzeDatabase
from eem.ingestion import IngestionService
from eem.watcher import SessionEventHandler


def test_restart_does_not_duplicate_records(tmp_path):
    database_path = tmp_path / "eem.sqlite3"
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\n')

    db = BronzeDatabase(database_path)
    IngestionService(db, tmp_path / "sessions").ingest_file(source)
    db.close()

    db = BronzeDatabase(database_path)
    assert IngestionService(db, tmp_path / "sessions").ingest_file(source) == 0
    assert db._connection.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0] == 1
    db.close()


def test_reconciliation_recovers_missed_event(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "abc" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\n')
    service = IngestionService(db, tmp_path / "sessions")
    service.ingest_file(source)

    with source.open("ab") as file:
        file.write(b'{"id":"2"}\n')
    assert service.reconcile() == 0
    assert db._connection.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0] == 2
    db.close()


def test_reconcile_handles_multiple_sessions(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    sessions = tmp_path / "sessions"
    for session_id in ("one", "two"):
        path = sessions / session_id / "events.jsonl"
        path.parent.mkdir(parents=True)
        path.write_bytes((f'{{"id":"{session_id}"}}\n').encode())

    service = IngestionService(db, sessions)
    assert service.reconcile() == 0
    assert db._connection.execute(
        "SELECT COUNT(DISTINCT session_id) FROM raw_events"
    ).fetchone()[0] == 2
    db.close()


def test_created_event_ingests_a_new_session(tmp_path):
    db = BronzeDatabase(tmp_path / "eem.sqlite3")
    source = tmp_path / "sessions" / "new" / "events.jsonl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b'{"id":"1"}\n')
    service = IngestionService(db, tmp_path / "sessions")

    SessionEventHandler(service).on_created(FileCreatedEvent(str(source)))

    assert db._connection.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0] == 1
    db.close()

