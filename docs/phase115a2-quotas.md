# Phase 11.5a-2: local document storage quotas

This remains a local synthetic demonstration, not a production security boundary. Hosted mode is disabled. The database, document directory and their ancestors must be controlled by a trusted operator, as described in [Phase 11.5a-1](phase115a1-file-access.md).

## Configuration

Set these environment variables to positive decimal integers before starting the API. Invalid, zero, non-decimal or out-of-range values fail startup. Account limits must not exceed the corresponding global limits. All API processes sharing the database and document directory must use the same settings; changing limits requires coordinated restart. Limits are inclusive.

| Variable | Default | Maximum |
| --- | ---: | ---: |
| `RTL_DOCUMENT_ACCOUNT_COUNT` | 100 documents | 10,000 |
| `RTL_DOCUMENT_ACCOUNT_BYTES` | 100 MiB (104,857,600 bytes) | 10 GiB (10,737,418,240 bytes) |
| `RTL_DOCUMENT_GLOBAL_COUNT` | 1,000 documents | 10,000 |
| `RTL_DOCUMENT_GLOBAL_BYTES` | 1 GiB (1,073,741,824 bytes) | 10 GiB (10,737,418,240 bytes) |

The existing per-file 10 MiB and 30-page limits still apply. Limits cover committed PDF document records and their verified content bytes, not sessions, SQLite files, filesystem overhead, uploads in memory, or orphan and tombstone files. They are not a filesystem disk quota; provision and monitor bounded disk space separately. Lowering limits below existing usage preserves documents but prevents new uploads until capacity is available.

## Invariants and failure behaviour

After receiving and validating the PDF, upload takes `BEGIN IMMEDIATE` on the shared SQLite database, checks duplicates, and verifies every recorded file by descriptor-relative access and SHA-256 while counting its actual bytes. This includes pre-existing documents. It checks account and global count and byte limits, creates and verifies the new file, inserts its record and commits while holding the write lock. Deletion uses the same SQLite write lock, so concurrent processes using the same database cannot oversubscribe committed quotas. No reservation table is needed. This serialises writes and scans all stored PDFs on every upload; it is suitable only for this bounded local phase and can be slow. Concurrent uploads buffer and parse PDFs before taking the lock, so quotas do not bound peak memory or parsing work.

A quota rejection returns HTTP 413 with `{"error":"Document storage quota exceeded"}` for either account or global limits. Duplicate content retains the existing 409 response. Invalid or missing stored files fail closed with a generic 500 without revealing another account's metadata. A failed or cancelled upload normally removes its newly created file and rolls back its database transaction; a successful delete releases capacity. File cleanup itself can fail due to filesystem errors. The private-directory and integrity assumptions and limitations from Phase 11.5a-1 still apply.

SQLite and the filesystem are not one durable transaction. Process or machine crashes, failed cleanup, or failures during deletion can leave orphan files, tombstones or inconsistent records. Orphans and tombstones are not counted by these quotas and require operator investigation; do not automatically delete unfamiliar files. Durable staging, reconciliation, backup/restore and recovery are separate release gates. This policy assumes all writers use this implementation and share the same database, storage directory and configuration. It does not defend against direct database or directory modifications by an operator or another process with equivalent access.

## Verification

On the `f0d6516` baseline, the focused document suite passed 14 tests and the full backend suite passed 243 tests with 30 skipped. After the quota changes, the focused suite passed 30 tests and the full backend suite passed 259 tests with 30 skipped. Runs were sequential with local sockets and Docker available. Tests use synthetic data and include exact limits, over-limit, same- and different-account separate-process contention for count and bytes, existing documents, failures and cancellation, deletion, invalid configuration and integrity failures. These results do not establish crash safety, production readiness or PDF sandbox isolation.
