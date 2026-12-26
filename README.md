# Engineering Experience Memory

Local-first Bronze ingestion for GitHub Copilot agent sessions. It incrementally
copies newline-delimited JSON events from `~/.copilot/session-state` into SQLite.
It does not use LLMs, embeddings, vector databases, or AI frameworks.

## Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Run

```powershell
eem run
```

The defaults are:

- source: `~/.copilot/session-state`
- database: `~/.copilot/eem-bronze.sqlite3`
- log level: `INFO`
- reconciliation interval: 300 seconds

Options and environment variables:

```powershell
eem run --source-dir C:\sessions --database-path C:\data\eem.sqlite3 `
  --log-level INFO --reconcile-interval 60
```

`EEM_SOURCE_DIR`, `EEM_DATABASE_PATH`, `EEM_LOG_LEVEL`, and
`EEM_RECONCILE_INTERVAL` provide the same settings. CLI arguments take
precedence.

Inspect the database:

```powershell
eem stats
```

## Behavior

The service recursively discovers `events.jsonl` files, ingests existing files,
starts a recursive watchdog observer, and periodically reconciles missed
notifications. Source files are opened only in binary read mode.

Each complete JSONL line is stored as raw bytes in `raw_events`. Valid JSON has
`parse_status = valid`; malformed complete lines are preserved with
`parse_status = malformed`. An unterminated final line is withheld until a
newline arrives. Source timestamps remain inside the original JSON and are not
parsed or transformed.

The current checkpoint is keyed by absolute source path. A new UUID generation
starts when a file is truncated or when a sampled prefix/tail fingerprint no
longer matches. Historical raw events remain available. The fingerprint is a
64 KiB prefix plus a 64 KiB tail at the checkpoint; rewrites that preserve both
samples may not be detected.

SQLite inserts and checkpoint updates occur in one transaction. Repeated
notifications and restart recovery are idempotent because the unique key is
`(source_file, file_generation, byte_offset)`.

## Actual Copilot format assumption

The inspected local Copilot files are newline-terminated UTF-8 JSON objects.
The top-level shape varies, but current records commonly contain `type`, `data`,
and sometimes `id` and `timestamp`. The ingester deliberately does not require
any of those fields.

## Tests

```powershell
pytest
```

## Privacy and authorization

Raw session files can contain secrets, source code, and private conversation
data. The database is local and no telemetry or upload is added. Keep the
database out of Git. Do not monitor enterprise or third-party workspaces without
authorization.
