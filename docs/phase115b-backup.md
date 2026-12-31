# Phase 11.5b: local snapshot, verification and isolated restore

This operator-only feature is for the trusted local synthetic environment. Hosted mode remains disabled. An isolated synthetic restore drill is implemented; it does not establish production recoverability. Do not use it for private documents or production readiness.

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

The parent, database, lock and storage directories and their ancestors must remain stable and operator-controlled. All writers must cooperate with the same physical database, lock and storage configuration; filesystem aliasing, uncooperative writes and network filesystems are unsupported. File and directory syncs are subject to OS, filesystem and hardware guarantees; power-loss durability and the target host have not been validated. A crash can leave partial output. Encryption at rest and key management, retention and secure deletion, scheduled backups, target-host durability, independent security review, supported account recovery, and a production restore drill remain release gates. No backup is automatically uploaded or scheduled.

## Verification evidence

Run sequentially with local sockets and Docker available:

```sh
.venv313/bin/python -m pytest -q tests/test_backup.py tests/test_documents.py tests/test_accounts.py tests/test_upload_recovery.py tests/test_delete_recovery.py
.venv313/bin/python -m pytest -q -rs
```

The focused suite passed **85**, with **0 skipped and 0 failed**. The full backend suite passed **317**, with **30 skipped and 0 failed**. The skips comprise six disposable Linux boundary tests, six pinned Docker worker tests, one disposable Linux root integration test, ten opt-in synthetic Docker probe tests, six opt-in image tests, and one test requiring Tesseract Persian and English data. Tests use synthetic accounts and PDFs and cover separate-process lock contention and mutation, integrity failures, unresolved intents, manifest tampering and cleanup. They do not constitute a restore or power-loss test.


## Phase 11.5b-1b: isolated restore

Set the same document quota settings used for verification. The source must be a complete version 1 backup; the destination parent must already exist, be operator-owned and private (no group or other permissions). Both paths must be absolute, contain no `..` or symlink components, and the destination must be new and outside the source backup and configured live database and document directory. For example:

```sh
RTL_ACCOUNT_DB=/absolute/private/accounts.sqlite3 RTL_DOCUMENT_DIR=/absolute/private/documents \
  .venv313/bin/python -m api.restore /absolute/private-backups/snapshot-001 /absolute/private-restores/drill-001
```

The command verifies the source first, reserves a new private destination exclusively, copies bounded files into private staging, then verifies the copied manifest, hashes, sizes, schema, SQLite integrity, ownership, intents, quotas and PDFs again. It publishes only into the reserved directory using exclusive directory creation and hard links; it does not overwrite existing entries. On success the destination contains `accounts.sqlite3` and `documents`. No source or live data is modified. If an error or interruption occurs after reservation, the destination and any staging or partially published files are **preserved** for operator inspection. Do not treat them as a completed restore. Retry using a different new destination; investigate before removing any artifacts. A successful command is not evidence that power-loss ordering is durable.

**Credentials and sessions:** the snapshot can contain sessions and old password hashes that were subsequently revoked or changed. Restore deletes all active login session rows and replaces every password hash with an independently generated random value, so neither backed-up session tokens nor previous passwords can be used to sign in. Restores created with Phase 11.5b-1c record an explicit disabled marker and support the local recovery procedure below. Earlier restores do not have this marker; create a new isolated restore from a verified backup. Deleted SQLite content or original hashes may remain in database free pages, and the source backup remains sensitive; this is not secure erasure. Restored review data is preserved, but the existing document API returns prior approvals as historical and requires explicit reconfirmation against freshly extracted evidence. No stored approval establishes reviewer identity.

The drill uses two synthetic accounts and synthetic PDFs. It checks account/document ownership, counts and bytes against quota accounting, PDF hashes, saved review history, session revocation and password invalidation. The current drill uses the local recovery procedure for one synthetic account to exercise ownership and review reconfirmation. Other tests cover corrupt manifest, altered database and PDF, missing file, symlinks, path traversal, unexpected entries, unresolved intents, existing targets and injected interruptions with retry to a new destination. These are exception-injection tests, not process-kill or power-loss tests. Uncooperative writers, path aliases, malicious modification and network filesystems remain outside the trusted operator assumptions above; the manifest is not authenticated.

Focused and full backend suites were run sequentially with local socket and Docker access:

```sh
.venv313/bin/python -m pytest -q tests/test_restore.py tests/test_backup.py tests/test_documents.py tests/test_accounts.py tests/test_upload_recovery.py tests/test_delete_recovery.py
.venv313/bin/python -m pytest -q -rs
```

The focused suite passed **98**, with **0 failed and 0 skipped**. The full suite passed **330**, with **0 failed and 30 skipped**. The skips have the same categories listed in the earlier evidence above. Encryption at rest, key management, retention, scheduled backups, supported account recovery, target-host durability, independent review and a production restore drill remain release gates. Hosted mode stays disabled.


## Phase 11.5b-1c: local operator-assisted account recovery

This offline procedure is only for a completed isolated restore created by this version. Stop the application and all other processes using the restore before starting; keep them stopped until recovery is complete. The restore directory and document directory must be private and operator-owned, the database must be a private, singly linked regular file, and the restore directory must contain only `accounts.sqlite3` and `documents`. Absolute paths without symlinks or `..` are required. SQLite sidecars or staging files cause refusal: preserve and investigate them. The operator controls the machine, directories and ancestors, and no uncooperative process may modify or replace them. Network filesystems and filesystem aliases are unsupported. These checks do not prove that a directory is isolated from another process.

Independently verify the person's identity and authority outside this tool, and record that verification according to your organisation's procedure without recording passwords. The flag below is the operator's attestation; the program cannot verify identity. Establish the exact numeric user ID and stored email from trusted records, or inspect the stopped restore locally (this reveals account identifiers):

```sh
sqlite3 'file:/absolute/private-restores/drill-001/accounts.sqlite3?mode=ro' 'SELECT id, email FROM users ORDER BY id;'
.venv313/bin/python -m api.account_recovery /absolute/private-restores/drill-001 --user-id 2 --email synthetic1@example.com --identity-verified
```

Enter the new password twice at the interactive terminal with echo disabled; it must meet the existing 12–128 character policy. Arrange for the account holder to enter it privately, or use a secure out-of-band handover. Never put it in a command argument, shell history, file or log. Both identifiers must match the same single account with the explicit restore-disabled marker. Active accounts, mismatches and repeated recovery are refused. Only that account's password hash and session rows change in one SQLite transaction; documents, ownership, review history and quotas remain untouched. Existing backup credentials and sessions are never reinstated. A new login creates a fresh session. The source backup still contains sensitive historical data; randomisation does not securely erase SQLite free pages.

This trusts the local operator and the integrity of the restore and its filesystem; it is not identity verification, an audit system, or a public password reset. Public recovery requires a separate threat model, verified identity or secure recovery factors, rate limiting and abuse controls, secure delivery, session management, audit, independent security review and deployment safeguards. Hosted mode remains disabled. No real-data or production recovery, power-loss durability, or target-host security claim follows from this synthetic drill.

Verification on the Phase 11.5b-1c change, run sequentially with local socket and Docker access: the focused restore, backup, documents, accounts and reconciliation suites passed **101 tests**; the full backend suite passed **333 tests**, with **30 skipped** and **3 deprecation warnings**. Skips cover six disposable Linux boundary tests, six pinned Docker worker tests, one disposable Linux root integration test, ten opt-in synthetic Docker probes, six opt-in image tests and one test requiring Tesseract Persian and English data. The drill uses synthetic data and does not establish production or power-loss readiness.

## Phase 11.5b-2a: encrypted local packages

This opt-in workflow encrypts an already verified local snapshot as one authenticated Fernet token using the pinned `cryptography==51.0.1` dependency. The whole uncompressed archive, including the database, manifest, PDF bytes and internal filenames, is encrypted. The token reveals its creation timestamp and approximate size; the package path and filesystem metadata are also visible. It is not a replacement for live-storage encryption. Only synthetic data has been tested. There is no plaintext fallback.

Fernet holds the complete payload in memory. The uncompressed archive is limited to 64 MiB, including archive overhead; larger snapshots are refused. Verification authenticates before parsing, accepts only uncompressed regular entries with the exact snapshot naming rules, enforces individual and total limits, extracts into a new private staging directory and calls the existing snapshot verifier. Restore then calls the existing isolated restore, disabling passwords and revoking sessions. Use the same quota configuration as the snapshot. Destination paths must be new, absolute and outside the source and live storage; parents and staging must be private and operator-controlled. Do not run competing or untrusted processes against these directories; filesystem aliasing and network filesystems remain unsupported.

Generate a random key once in an existing private, operator-owned directory outside the repository. This example writes it directly to a new mode-0600 file and does not print it:

```sh
.venv313/bin/python - <<'PY'
import os
from cryptography.fernet import Fernet
fd = os.open('/absolute/private-keys/backup.key', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
with os.fdopen(fd, 'wb') as keyfile:
    keyfile.write(Fernet.generate_key())
    keyfile.flush()
    os.fsync(keyfile.fileno())
PY
```

Keep the key separately from backups in an appropriately protected operator-managed vault and maintain a secure offline copy. Anyone with the key can read and forge packages; losing it makes them unrecoverable. Do not put keys in Git, command arguments, environment variables, logs or the backup. The key file and its parent must be operator-owned and private; the file must be a singly linked regular file, with no symlink path components. The command accepts no passphrase or key argument value. Key generation assumes the parent and ancestors are trusted and stable. Test key custody and recovery on the target host before any real use.

```sh
.venv313/bin/python -m api.encrypted_backup create /absolute/private-backups/snapshot-001 --key-file /absolute/private-keys/backup.key --destination /absolute/private-backups/snapshot-001.enc
.venv313/bin/python -m api.encrypted_backup verify /absolute/private-backups/snapshot-001.enc --key-file /absolute/private-keys/backup.key --staging-parent /absolute/private-staging
.venv313/bin/python -m api.encrypted_backup restore /absolute/private-backups/snapshot-001.enc --key-file /absolute/private-keys/backup.key --staging-parent /absolute/private-staging --destination /absolute/private-restores/drill-001
```

Create first validates the original snapshot and the actual archive content. It does not remove that snapshot or any existing package. Authentication failure, missing files, collisions and malformed contents are refused. Temporary plaintext is created during create, verify and restore; ordinary cleanup removes only recorded, unchanged files and leaves unexpected or replaced entries for investigation. Crashes, power loss and cleanup failures can leave plaintext staging and restore artifacts, and filesystem deletion is not secure erasure. Inspect private staging after interruptions, and use target-host protections appropriate for sensitive data. The original plaintext snapshot remains on disk and must be managed separately. The existing restore deliberately preserves interrupted destinations for inspection.

Rotation is manual: generate and safeguard a new key, create and verify new packages under it, and retain old keys for as long as old packages must remain recoverable. This phase has no key wrapping, automated rotation, revocation, key escrow, trusted timestamp or rollback protection. Encryption at rest for live files, retention and secure deletion, target-host durability, key management, independent security review and a production restore drill remain release gates. Hosted mode stays disabled.

Verification used the pinned [Python Cryptographic Authority release](https://pypi.org/project/cryptography/51.0.1/) and its [Fernet implementation](https://cryptography.io/en/latest/fernet/). On this macOS ARM64 test environment, the downloaded wheel's SHA-256 matched PyPI's published digest and all 113 installed package files matched that wheel. This is a local dependency check, not an independent security audit or a verification of other platforms' installations.

The following commands ran sequentially with local socket and Docker access:

```sh
.venv313/bin/python -m pytest -q tests/test_encrypted_backup.py tests/test_restore.py tests/test_backup.py tests/test_documents.py tests/test_accounts.py tests/test_upload_recovery.py tests/test_delete_recovery.py
.venv313/bin/python -m pytest -q -rs
```

The focused run passed **112 tests**, and the full run passed **344 tests**, with **30 skipped** and **3 deprecation warnings**. Skips comprise six disposable Linux boundary tests, six pinned Docker worker tests, one disposable Linux root integration test, ten opt-in synthetic Docker probes, six opt-in image tests and one test requiring Tesseract Persian and English data. The tests include wrong keys, corrupt and truncated ciphertext, malformed archives, missing source files, collisions, process termination leaving plaintext staging, command-line use, and a synthetic two-account restore and recovery. They do not prove power-loss durability or production security.

## Phase 11.5b-2b capacity readiness gate

Run `.venv313/bin/python -m api.backup_capacity` with the same quota environment as every application process. It reports the configured global PDF and file-count budgets, the snapshot database and manifest limits, and the Fernet plaintext cap. It exits 1 and reports **UNSUPPORTED; production readiness BLOCKED**, including on invalid quota configuration. This is a release gate for an operator or deployment pipeline; it is not an application startup check or a claim that the other readiness gates have passed. Hosted mode remains disabled.

The default PDF budget is 1,073,741,824 bytes. The snapshot permits a database of 134,217,728 bytes and a manifest of 2,097,152 bytes. Their sum is 1,210,056,704 bytes before ZIP overhead, versus the 67,108,864-byte Fernet plaintext limit. Even the permitted database alone exceeds it. Moreover the PDF quota does not bound the live database; the existing snapshot itself rejects databases above its own limit. Reducing PDF quotas therefore cannot establish full-backup coverage. No compatible, verified streaming encryption tool was available in the existing dependencies or host executable search, so no larger encrypted format was added. Existing Fernet packages remain compatible and oversized snapshots remain rejected. The reported sum is a conservative comparison of configured maxima, not an exact ZIP size or a disk provisioning estimate.

Creation starts with a plaintext snapshot and also extracts a private plaintext verification stage; verification and restore likewise extract plaintext, and restore creates another private copy. Abrupt termination can leave plaintext staging behind. Protect and monitor the snapshot, staging and restore filesystems; investigate retained stages as described above. Keep encryption keys separately in protected custody with a tested recovery copy: key loss prevents recovery, while key disclosure permits reading and forging packages. Neither encryption nor this gate supplies retention, secure erasure, a production restore drill or target-host assurance. Measure peak memory and disk usage on the actual deployment and workload before provisioning; the existing implementation buffers the archive, token and individual files in memory, and the figures from a synthetic test are not a worst-case bound.

A separate macOS synthetic rejection probe allocated a 67,108,865-byte in-memory input and measured 112,721,920 bytes process peak RSS via `getrusage`; a sparse 89,478,785-byte over-limit package occupied zero allocated bytes on that filesystem. This measures only the rejection probe, not successful backup or restore, peak staging disk, or worst-case provisioning. A test also builds a synthetic seven-file, 70 MiB sparse snapshot with snapshot verification stubbed and confirms archive creation rejects it; separate tests exercise full verification and restore on smaller valid synthetic snapshots. A successful above-cap backup and its resource requirements remain unsupported and unmeasured.

On the Phase 11.5b-2b change, the focused suite passed **118 tests**, then the full backend suite passed **350 tests, with 30 skipped and 3 deprecation warnings**, using local socket and Docker access. The skips cover the same opt-in Linux, Docker and language-data categories described above. An earlier sandboxed full run had 24 failures caused by unavailable socket and Docker access; the subsequent unrestricted sequential run passed.
