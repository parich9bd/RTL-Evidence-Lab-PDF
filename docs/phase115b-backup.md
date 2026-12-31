# Phase 11.5b-1a: local snapshot and verification

This operator-only feature is for the trusted local synthetic environment. Hosted mode remains disabled. **Restore is not implemented or tested**; a verified snapshot is not evidence of recoverability. Do not use it for private documents or production readiness.

## Commands

Use the same database, document directory and quota settings as every cooperating API process. The destination parent must already exist, be owned by the operator and have no group or other permissions. Use an absolute, new destination path outside both the active document directory and database. Neither the destination nor any path component may be a symlink. For example:

```sh
RTL_ACCOUNT_DB=/absolute/private/accounts.sqlite3 RTL_DOCUMENT_DIR=/absolute/private/documents \
  .venv313/bin/python -m api.backup create /absolute/private-backups/snapshot-001
RTL_DOCUMENT_ACCOUNT_COUNT=100 RTL_DOCUMENT_ACCOUNT_BYTES=104857600 \
RTL_DOCUMENT_GLOBAL_COUNT=1000 RTL_DOCUMENT_GLOBAL_BYTES=1073741824 \
  .venv313/bin/python -m api.backup verify /absolute/private-backups/snapshot-001
```

Use the actual configured quota values for both commands; the verification example shows defaults. A lowered quota can cause an otherwise intact snapshot to fail verification. Existing targets are never overwritten. An interrupted create may leave an incomplete destination with a staging directory; it is not a valid backup. Preserve and investigate it before an operator removes it. Normal exceptions attempt to remove the newly created destination, but cleanup can itself fail.

The command holds the same cross-process upload lock used by document operations, takes a SQLite online backup and checks it against the stored PDFs while the lock is held. It refuses either kind of intent, unknown storage entries, missing, corrupt or symlinked files, invalid records, ownership or foreign-key failures, schema mismatch and quota excess. It copies only the SQLite snapshot and referenced PDFs. A version 1 manifest records schema version, sizes and SHA-256 hashes; verification checks the exact file set and repeats database and document validation. A 128 MiB database limit, 2 MiB manifest limit, 10,000 document limit, existing per-file size limit, configured quotas and 60-second SQLite backup deadline bound work. File scans and SQLite integrity checks still consume time and resources; run as an operator on a suitably provisioned local system.

The SQLite snapshot contains **all database state**, including account identifiers, password hashes, session token hashes, review history and possibly remnants in database pages. Treat the entire backup as sensitive. The snapshot does not copy application environment files, unrelated files or logs. It is not encrypted, and the manifest is not authenticated: someone able to alter both data and manifest can recalculate hashes. Verification detects accidental damage and inconsistent state, not a malicious operator or a forged backup. It does not validate PDF rendering or independently establish reviewer identity. Do not commit, upload, email or transfer backups to third parties.

The parent, database, lock and storage directories and their ancestors must remain stable and operator-controlled. All writers must cooperate with the same physical database, lock and storage configuration; filesystem aliasing, uncooperative writes and network filesystems are unsupported. File and directory syncs are subject to OS, filesystem and hardware guarantees; power-loss durability and the target host have not been validated. A crash can leave partial output. Encryption at rest and key management, retention and secure deletion, scheduled backups, target-host durability, independent security review, and an isolated restore implementation and drill remain release gates. No backup is automatically uploaded or scheduled.

## Verification evidence

Run sequentially with local sockets and Docker available:

```sh
.venv313/bin/python -m pytest -q tests/test_backup.py tests/test_documents.py tests/test_accounts.py tests/test_upload_recovery.py tests/test_delete_recovery.py
.venv313/bin/python -m pytest -q -rs
```

The focused suite passed **85**, with **0 skipped and 0 failed**. The full backend suite passed **317**, with **30 skipped and 0 failed**. The skips comprise six disposable Linux boundary tests, six pinned Docker worker tests, one disposable Linux root integration test, ten opt-in synthetic Docker probe tests, six opt-in image tests, and one test requiring Tesseract Persian and English data. Tests use synthetic accounts and PDFs and cover separate-process lock contention and mutation, integrity failures, unresolved intents, manifest tampering and cleanup. They do not constitute a restore or power-loss test.
