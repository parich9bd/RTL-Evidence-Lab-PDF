# Phase 11.5a-3a: durable upload intent and explicit recovery

Upload journalling and explicit upload-only recovery are implemented for the trusted local environment described below. Delete intent recovery is implemented as described in Phase 11.5a-3b2 below. Hosted mode remains disabled; do not process private documents. The original design draft is retained below as historical background; its statements about implementation status are superseded by this section.

## Upload protocol and guarantees

Schema version 3 adds `upload_intents` with a generated operation ID, owner, document ID, destination, SHA-256, expected bytes, state and, once established, staging device and inode. Cooperating uploaders and the explicit reconciler hold an exclusive `flock` on `<account-database>.upload-lock`; the regular lock file is opened without following links and its identity is checked after acquiring the lock. The database parent and storage directory must be private, stable and operator-controlled. All processes must use the same physical database, lock file, storage directory and quota settings; do not delete, replace or rename the lock file while the service or reconciler is running. Lock semantics, hard links, inode stability, `fsync` and SQLite locking must be tested on the actual local filesystem. Network filesystems, alternate aliases/configurations and uncooperative writers are unsupported.

After validation, an upload commits a `reserved` intent and its account/global quota reservation before creating a file. It creates `<operation-id>.upload` exclusively relative to the pinned storage directory, syncs the directory and commits the opened file identity. It writes and syncs the file, checks its actual bytes and digest, publishes with an exclusive same-directory hard link, and syncs the directory. A SQLite transaction inserts document metadata and marks the intent `committed` atomically. Only then is the document visible and its reservation replaced by the document's quota usage. The staging link is removed and the directory synced before the intent is cleared. Quota checks include all reserved intents; invalid or inconsistent intents fail closed. Existing document bytes are verified as before. A generic API error does not disclose another account's details.

The lock prevents recovery from treating a live cooperating upload as abandoned. A process crash releases it. Recovery removes only artifacts whose regular-file identity and complete content match the journal; it never removes unknown or conflicting files. The creation-to-identity gap is deliberately unresolved: if an entry exists but its identity was not recorded, recovery retains it and its reservation. A partially written file with recorded identity but the wrong size or digest is also retained. Successful committed documents are not recreated if missing or deleted. Normal in-process failures attempt identity-checked cleanup, but cleanup errors leave intents for investigation. An error returned after the metadata transaction may mean the upload committed; list documents before retrying.

SQLite connections require journal mode `delete` or `wal` and set and verify `synchronous=EXTRA` on every connection. In rollback-journal mode EXTRA requests a directory sync when committing; in WAL mode EXTRA has the same synchronous behaviour as FULL. File and directory `fsync` calls establish the intended ordering, subject to SQLite, OS, filesystem, device and mount guarantees. The tests kill processes, not machines: **power-loss durability has not been tested**, and ordinary `fsync` does not establish that hardware honoured a flush. In particular, target macOS hardware and filesystem full-flush semantics require independent validation. There is no protection against storage corruption, malicious modification of the database or private directory, broken locking, disk failure, or inconsistent backups.

## Explicit recovery

Stop and investigate unexpected errors; do not delete unfamiliar files. With the same environment as the service and a backed-up database and directory, run:

```sh
RTL_ACCOUNT_DB=/absolute/path/accounts.sqlite3 RTL_DOCUMENT_DIR=/absolute/path/documents \
  .venv313/bin/python -m api.upload_recovery --limit 100
```

The command takes the shared lock and handles at most `--limit` intents (1–1000, default 100), then scans at most 10,000 directory entries and 10,000 database entries of each relevant kind. It reports `aborted`, `completed`, `unresolved` and `unattributed`; unknown entries are only reported and preserved. Exit status is nonzero if unresolved/unattributed items or scan limits are reported. Rerun after any resolvable batch; unresolved entries at the start of the ordered batch can prevent later entries being reached. For unresolved or unattributed items, preserve the database, lock and entire storage directory and investigate using a qualified operator; this phase supplies no automatic override, quarantine move or destructive cleanup. For a missing or inconsistent committed file, do not recreate it from a staging file. A missing account database is rejected rather than created.

## Verification

Focused document, upload recovery and account tests: **49 passed**. The full backend suite, run afterwards with local socket and Docker access, completed with **274 passed and 30 skipped**. Synthetic subprocess tests used `SIGKILL` after reservation, file creation before identity recording, identity recording, publication before metadata commit, metadata commit, and staging cleanup. Recovery was repeated for each state; unrecorded-identity and incomplete-content cases remained blocked. Other tests cover cross-process lock exclusion, concurrent quota enforcement, collisions, corrupt intents, unknown files, symlinks, SQLite mode validation, concurrent schema migration and missing databases. These are process-interruption tests, not power-loss or target-host security tests.

## Phase 11.5a-3b1: coordinated normal deletion (historical status)

Schema version 4 adds version 1 delete intents containing the operation, owner and document IDs, original and tombstone names, verified digest and byte count, device, inode and state. Under the existing upload coordination lock, deletion verifies ownership and content, commits a `pending` intent before filesystem mutation, creates an exclusive hard-link tombstone and syncs the directory, then removes the verified original and syncs again. A single SQLite transaction deletes the document metadata and changes the intent to `committed`, releasing its quota at that commit. The verified tombstone is removed and the directory synced before clearing the intent. Delete does not attempt to restore the original on failure.

Document listing, reads, downloads and metadata edits share the lock; request bodies for edits are read before locking and ownership is rechecked inside the lock. A document with an outstanding intent is inaccessible and cannot be changed or deleted again; uploading the same content for its owner is blocked. Before metadata commits, its record remains charged to quota. If the original is missing, quota verification fails closed until investigation. Once the metadata commit succeeds, capacity is released, even if tombstone cleanup remains pending. A generic error may occur after the deletion committed.

The named test checkpoints are `intent`, `linked`, `unlinked`, `committed`, and `cleaned`. They represent the durable boundaries above, not proof of power-loss behaviour. On any error or interruption, the intent and remaining artifacts are retained; no unknown or unverifiable entry is deliberately removed. A collision or an identity or content mismatch requires investigation. **Pending deletion requires manual investigation until the next phase.** The upload-only reconciler reports outstanding delete intents and never reconciles them; preserve the database, lock and storage directory for a qualified operator. There is no automated delete reconciliation or manual cleanup procedure in this phase. Hosted mode remains disabled.

Focused document, upload recovery and account tests: **57 passed**. The full backend suite subsequently completed with **282 passed and 30 skipped** with local socket and Docker access. Injected failures cover each named boundary, a metadata transaction failure and replacement of a tombstone; these tests do not establish power-loss durability.

### Delete recovery transition table

The following table describes the supported transitions. A versioned intent must durably record the operation and account IDs, document ID, storage name, expected digest and byte count, and the verified original device and inode before any filesystem mutation. Its generated tombstone name must be linked exclusively relative to the pinned storage directory. All participants must hold the existing cross-process lock across each document operation, including access, metadata mutation, quota accounting, deletion, upload and reconciliation. Async request bodies should be read before taking the lock, followed by a fresh ownership and state check under the lock.

| Durable intent state | Filesystem state after interruption | Recovery action |
| --- | --- | --- |
| pending | Original verified; tombstone absent | Create and sync the attributed tombstone, then continue deletion. |
| pending | Original and tombstone both match the recorded identity and content | Sync the directory, unlink the verified original and sync again, then commit metadata deletion. |
| pending | Original absent; tombstone matches the recorded identity and content | Sync the directory and commit metadata deletion. |
| committed | Document record absent; original absent; tombstone matches the recorded identity and content | Unlink the verified tombstone, sync the directory and clear the intent. |
| committed | Document record absent; both names absent | Sync the directory and clear the intent. |
| any | Invalid intent, conflicting record, unexpected identity or content, missing required artifact, or unexpected original after commit | Preserve all artifacts and report unresolved. |

Before metadata deletion commits, the document remains charged to account and global quotas, even when only its verified tombstone remains; access and conflicting mutations are denied. The metadata deletion and committed intent state must be one SQLite transaction. Once committed, recovery must never restore the record or original name. It must validate the account, intent version, record relationships, names, inode identity and content before mutation; unknown entries and symlinks are preserved. The full implementation must explicitly handle collisions, absent or corrupt records, normal errors and cancellation, and bound its scans. File and directory sync ordering remains subject to the operating assumptions above; process-kill tests cannot prove power-loss durability.

## Phase 11.5a-3b2: explicit delete recovery

Use the same trusted local database and document directory configuration as the API. From the repository root, run:

```sh
RTL_ACCOUNT_DB=/absolute/path/accounts.sqlite3 RTL_DOCUMENT_DIR=/absolute/path/documents \
  .venv313/bin/python -m api.delete_recovery --limit 100
```

The default limit is 100 intents; the allowed range is 1–1000. The command takes the same cross-process lock as document operations and returns a nonzero status when intents remain unresolved. Repeat it until no intents remain. A pending intent completes deletion; a committed intent is never restored. Metadata removal and the committed state share one transaction, so quota is released only at that commit. Recovery can itself be interrupted and repeated. Upload recovery remains a separate command and does not perform delete recovery.

Preserve the database, lock and storage directory for operator investigation if an intent is invalid, its account or required file is missing, records conflict, a name is occupied by an unexpected file or symlink, file identity or digest differs, or an original exists after commit. Unattributed files are never removed by this command. Errors may occur after a transition has committed; inspect the report and repeat only after the cause is understood. The protocol assumes cooperating processes and an operator-controlled storage directory; it does not protect against direct external modification. Hosted mode remains disabled.

Focused document, account and recovery suites: **73 passed**. The full backend suite subsequently completed with **317 passed and 18 skipped**, using local socket and Docker access. Tests kill subprocesses at each deletion and recovery boundary, then restart and repeat recovery.

## Original design draft (historical)

The following draft was written before implementation and is retained for context.

## Required protocol

All API processes and the operator's explicit reconciler need a verified cross-process exclusion mechanism covering the same database and storage directory. The lock must be acquired before a journal operation can become visible and held until normal completion or recovery finishes; otherwise a reconciler could mistake a live upload for an abandoned one. A lock file must be opened without following symlinks, its file type and identity checked after acquisition, and its directory protected against replacement. Locking semantics must be verified on the actual filesystem, and different paths or databases must not silently create independent locks for the same storage. SQLite write transactions alone cannot provide this exclusion across a committed intent and subsequent filesystem work.

The journal needs a unique operation ID, owner, document ID, generated staging and destination names, expected digest and byte count, operation type and state, and sufficient recorded file identity to identify an operation's own artifacts. Inputs from journal rows must be validated again before any descriptor-relative filesystem action. An invalid or contradictory row must stop automatic recovery for that operation and be reported without exposing another account's metadata to an API client. A missing or damaged journal cannot establish ownership of an unfamiliar file.

SQLite transactions must durably reserve quota when an upload intent is recorded, account for both committed documents and pending reservations across all processes, and atomically convert the reservation into a visible document record at publication. File and directory updates need ordering and `fsync` guarantees appropriate to the actual filesystem. SQLite durability settings and journal mode must be explicitly checked, rather than assumed: SQLite documents that rollback-journal `synchronous=EXTRA` adds a directory sync after journal removal, which matters for durability across power loss. The database, its parent and the storage directory must be on filesystems with tested, supported locking and sync semantics; successful `fsync` alone cannot guarantee hardware honours flushes.

## Upload states to implement and test

1. **Reserved:** under the exclusion lock and a SQLite write transaction, validate quotas including existing reservations and commit an upload intent. No document is visible. A crash before creation must allow the reservation to be released only after verifying that no attributed artifacts exist.
2. **Staging created:** create a generated name exclusively, without following links, in the private storage filesystem. Sync the directory and durably record the opened file's identity before relying on it for later cleanup. A crash between creation and recording identity leaves an *unattributed* entry: report and preserve it, rather than infer ownership from its name. A pre-existing name collision must never be overwritten or deleted.
3. **Staging complete:** write the bounded bytes, sync the file, and verify the actual stored bytes and digest. Sync the directory as required. An incomplete or identity-conflicting artifact must remain inaccessible and be reported for operator review where ownership cannot be proved.
4. **Published but not committed:** publish with a no-overwrite descriptor-relative operation on the same filesystem, and sync the directory before the database commit. Recovery must prove that the published entry is the journalled inode before removing it; a filename or digest match alone is not proof of ownership. Conflicting or unexpected entries must be preserved and reported.
5. **Committed:** atomically insert the complete document and mark the journal committed, replacing its reservation without double counting. The API can expose only this state. Recovery must validate the record and published file before removing any proven staging link; it must not recreate a missing or deleted document.
6. **Cleaned:** remove only attributed staging links, sync the directory, then clear the intent in a durable transaction. Repeating reconciliation at each boundary must be harmless.

Normal failures and cancellation need the same identity-aware cleanup rules as recovery. The tests must terminate real subprocesses at each boundary, including the gap between exclusive file creation and identity recording, and exercise duplicate names, bad journal fields, unexpected symlinks, existing documents, account isolation, quotas, concurrency and repeated recovery. A bounded explicit reconciler must report unknown entries without automatically erasing them.

## Delete recovery remains incomplete

The existing delete uses a hard-link tombstone and a database transaction without a persistent intent or durable directory sync. A crash can leave a missing document file, an orphan or tombstone. No automatic reconciliation of these states is safe on the current implementation. A complete delete protocol must durably commit intent, distinguish pre-commit and post-commit deletion, never restore a committed deletion, preserve conflicting or unknown files, and sync filesystem transitions before committing the corresponding database state. It must be tested independently at tombstone creation, original unlink, database commit and tombstone cleanup boundaries.

## Operational status at draft time

At draft time there was **no recovery command** for Phase 11.5a-3. Do not run an improvised cleanup command against document storage. Preserve the database and directory for operator investigation if inconsistency is suspected. Backups, independent security review, untrusted PDF isolation and the other [readiness gates](phase11-readiness.md) remain outstanding.
