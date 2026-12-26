from __future__ import annotations

import logging
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from .ingestion import IngestionService


class SessionEventHandler(FileSystemEventHandler):
    def __init__(
        self,
        service: IngestionService,
        logger: logging.Logger | None = None,
    ) -> None:
        super().__init__()
        self.service = service
        self.logger = logger or logging.getLogger(__name__)

    def _handle(self, path: str) -> None:
        source_file = Path(path)
        if source_file.name != "events.jsonl":
            return
        self.logger.info(
            "File change detected: session=%s source=%s",
            source_file.parent.name,
            source_file,
        )
        try:
            self.service.ingest_file(source_file)
        except Exception:
            self.logger.exception(
                "Ingestion failure: session=%s source=%s",
                source_file.parent.name,
                source_file,
            )

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.src_path)

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.src_path)

    def on_closed(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._handle(event.dest_path)


class SessionWatcher:
    def __init__(
        self,
        source_dir: Path,
        service: IngestionService,
        logger: logging.Logger | None = None,
    ) -> None:
        self.source_dir = source_dir.expanduser().resolve()
        self.logger = logger or logging.getLogger(__name__)
        self.observer = Observer()
        self.handler = SessionEventHandler(service, self.logger)

    def start(self) -> None:
        self.source_dir.mkdir(parents=True, exist_ok=True)
        self.observer.schedule(
            self.handler,
            str(self.source_dir),
            recursive=True,
        )
        self.observer.start()

    def stop(self) -> None:
        self.observer.stop()
        self.observer.join()

