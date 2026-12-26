from __future__ import annotations

import argparse
import logging
import os
import threading
import time
from pathlib import Path

from .config import Config
from .database import BronzeDatabase
from .ingestion import IngestionService
from .watcher import SessionWatcher


def _add_run_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--source-dir")
    parser.add_argument("--database-path")
    parser.add_argument("--log-level")
    parser.add_argument("--reconcile-interval", type=float)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eem",
        description="Local Bronze ingestion for Copilot session events",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    run_parser = subcommands.add_parser("run", help="Run the ingestion service")
    _add_run_args(run_parser)

    stats_parser = subcommands.add_parser(
        "stats",
        help="Show ingestion statistics",
    )
    stats_parser.add_argument("--database-path")
    return parser


def _configure_logging(level: str) -> logging.Logger:
    logging.basicConfig(
        level=level,
        format="[%(levelname)s] %(message)s",
    )
    return logging.getLogger("eem")


def _reconcile_loop(
    service: IngestionService,
    interval: float,
    stop_event: threading.Event,
) -> None:
    while not stop_event.wait(interval):
        service.reconcile()


def run(config: Config) -> None:
    config.validate()
    logger = _configure_logging(config.log_level)
    database = BronzeDatabase(config.database_path)
    service = IngestionService(database, config.source_dir, logger)
    watcher = SessionWatcher(config.source_dir, service, logger)

    try:
        service.reconcile()
        watcher.start()
        service.reconcile()

        stop_event = threading.Event()
        reconcile_thread = threading.Thread(
            target=_reconcile_loop,
            args=(service, config.reconcile_interval, stop_event),
            daemon=True,
        )
        reconcile_thread.start()

        logger.info("EEM Bronze ingestion started")
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("EEM Bronze ingestion stopping")
    finally:
        if watcher.observer.is_alive():
            watcher.stop()
        if "stop_event" in locals():
            stop_event.set()
            reconcile_thread.join(timeout=5)
        database.close()


def stats(database_path: Path) -> None:
    database = BronzeDatabase(database_path)
    try:
        sessions, events, recent = database.stats()
        print(f"Total sessions: {sessions}")
        print(f"Total events: {events}")
        if recent:
            print(
                f"Most recently updated session: {recent[0]} "
                f"({recent[1]})"
            )
        else:
            print("Most recently updated session: none")
    finally:
        database.close()


def cli(argv: list[str] | None = None) -> None:
    args = _parser().parse_args(argv)
    if args.command == "run":
        run(Config.from_args(args))
    else:
        database_path = args.database_path or os.getenv(
            "EEM_DATABASE_PATH",
            str(Path.home() / ".copilot" / "eem-bronze.sqlite3"),
        )
        stats(Path(database_path).expanduser().resolve())

