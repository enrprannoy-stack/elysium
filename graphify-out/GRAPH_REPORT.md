# Graph Report - elysium  (2026-12-26)

## Corpus Check
- 11 files · ~2,381 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 2, .ipynb 1, .lock 1)

## Summary
- 98 nodes · 237 edges · 8 communities (5 shown, 3 thin omitted)
- Extraction: 71% EXTRACTED · 29% INFERRED · 0% AMBIGUOUS · INFERRED: 69 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- BronzeDatabase
- main.py
- ingestion.py
- IngestionService
- SessionEventHandler
- Engineering Experience Memory
- engineering-experience-memory

## God Nodes (most connected - your core abstractions)
1. `IngestionService` - 26 edges
2. `BronzeDatabase` - 24 edges
3. `run()` - 13 edges
4. `SessionEventHandler` - 11 edges
5. `test_database_failure_rolls_back_events_and_checkpoint()` - 8 edges
6. `SessionWatcher` - 7 edges
7. `test_replacement_starts_a_new_generation()` - 7 edges
8. `test_initial_ingestion_preserves_raw_records()` - 7 edges
9. `Config` - 6 edges
10. `_parse_record()` - 6 edges

## Surprising Connections (you probably didn't know these)
- `test_created_event_ingests_a_new_session()` --uses--> `BronzeDatabase`  [INFERRED]
  tests/test_recovery.py → src/eem/database.py
- `test_reconcile_handles_multiple_sessions()` --uses--> `BronzeDatabase`  [INFERRED]
  tests/test_recovery.py → src/eem/database.py
- `test_reconciliation_recovers_missed_event()` --uses--> `BronzeDatabase`  [INFERRED]
  tests/test_recovery.py → src/eem/database.py
- `test_replacement_starts_a_new_generation()` --uses--> `IngestionService`  [INFERRED]
  tests/test_checkpoint.py → src/eem/ingestion.py
- `test_truncation_starts_a_new_generation()` --uses--> `IngestionService`  [INFERRED]
  tests/test_checkpoint.py → src/eem/ingestion.py

## Import Cycles
- None detected.

## Communities (8 total, 3 thin omitted)

### Community 0 - "BronzeDatabase"
Cohesion: 0.23
Nodes (11): BronzeDatabase, stats(), test_replacement_starts_a_new_generation(), test_truncation_starts_a_new_generation(), test_append_and_repeated_notifications_are_idempotent(), test_database_failure_rolls_back_events_and_checkpoint(), test_incomplete_record_waits_for_completion(), test_initial_ingestion_preserves_raw_records() (+3 more)

### Community 1 - "main.py"
Cohesion: 0.19
Nodes (7): Config, _add_run_args(), cli(), _configure_logging(), _parser(), run(), SessionWatcher

### Community 2 - "ingestion.py"
Cohesion: 0.18
Nodes (6): Checkpoint, RawEvent, utc_now(), _event_id(), _fingerprint(), _parse_record()

### Community 3 - "IngestionService"
Cohesion: 0.21
Nodes (4): IngestionService, _reconcile_loop(), test_reconcile_handles_multiple_sessions(), test_reconciliation_recovers_missed_event()

### Community 5 - "Engineering Experience Memory"
Cohesion: 0.25
Nodes (7): Actual Copilot format assumption, Behavior, Engineering Experience Memory, Install, Privacy and authorization, Run, Tests

## Knowledge Gaps
- **1 isolated node(s):** `engineering-experience-memory`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 23 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `IngestionService` connect `IngestionService` to `BronzeDatabase`, `main.py`, `ingestion.py`, `SessionEventHandler`?**
  _High betweenness centrality (0.210) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `IngestionService` (e.g. with `BronzeDatabase` and `RawEvent`) actually correct?**
  _`IngestionService` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `engineering-experience-memory` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Why does `BronzeDatabase` connect `BronzeDatabase` to `main.py`, `ingestion.py`, `IngestionService`, `SessionEventHandler`?**
  _High betweenness centrality (0.162) - this node is a cross-community bridge._
- **Are the 12 inferred relationships involving `BronzeDatabase` (e.g. with `IngestionService` and `test_replacement_starts_a_new_generation()`) actually correct?**
  _`BronzeDatabase` has 12 INFERRED edges - model-reasoned connections that need verification._
- **Why does `SessionEventHandler` connect `SessionEventHandler` to `IngestionService`?**
  _High betweenness centrality (0.080) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `run()` (e.g. with `Config` and `.validate()`) actually correct?**
  _`run()` has 7 INFERRED edges - model-reasoned connections that need verification._