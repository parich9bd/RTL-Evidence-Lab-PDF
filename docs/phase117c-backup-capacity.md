# Phase 11.7c: streaming backup capacity investigation

**Status: BLOCKED.** No new encrypted package format or production readiness claim is made. Hosted mode remains disabled. The existing Fernet format and the capacity gate are unchanged.

## Findings and choice

The default global PDF allowance is 1,073,741,824 bytes, with a 134,217,728-byte snapshot database limit and a 2,097,152-byte manifest limit. These total 1,210,056,704 bytes before archive overhead; Fernet accepts at most 67,108,864 bytes of plaintext. The live database is not bounded by the PDF quota and the snapshot rejects databases over its own limit. Reducing the PDF quota alone cannot fix that gap. The gate must continue to exit non-zero.

| Candidate | Assessment |
| --- | --- |
| [age v1](https://age-encryption.org/v1) and [rage](https://github.com/str4d/rage) | Recommended for a subsequent implementation: a documented file format with interoperable Go and Rust tools, recipient encryption and streaming. Verify actual binaries, versions, interoperability, final-stream authentication and error handling on the target Linux host before adoption. |
| [GnuPG OpenPGP AEAD](https://gnupg.org/documentation/manuals/gnupg-devel/GPG-Input-and-Output.html) | Chunked authenticated encryption is supported, but version and recipient interoperability and ensuring AEAD rather than a legacy mode require explicit validation. It is not installed in the inspected image. |
| [libsodium secretstream](https://doc.libsodium.org/secret-key_cryptography/secretstream) | Authenticated chunks and a final tag are available, but this is an API rather than a complete interoperable file format; application framing would need a separate established specification and independently verified implementation. |
| [OpenSSL enc](https://docs.openssl.org/master/man1/openssl-enc/) | Unsuitable: the command does not support authenticated encryption. |

## Concrete environment blocker

On the available macOS ARM64 host, `age`, `rage` and `gpg` were absent from PATH. Docker was accessible outside the sandbox. The existing `python:3.13-slim` Debian 13.8 image, inspected with networking disabled, had no age, rage, gpg, libsodium in the dynamic linker cache, or Python nacl package; its package metadata had no candidate for GnuPG. A disposable container's `apt-get update` with a 25-second timeout did not complete (exit 124). No package was installed and the trusted worker image was not modified. The target Linux host, its distribution and a trusted, verifiable tool installation were not supplied. These observations do not establish that the tools are unavailable on that host.

Consequently there is no verified streaming implementation here, no above-64-MiB encrypted backup, no large-package corruption or recovery drill, and no representative streaming RAM or disk measurements. Prior Fernet synthetic drill and rejection measurements remain documented in [Phase 11.5b](phase115b-backup.md); they cannot be extrapolated to a streaming solution. Do not treat this investigation as a successful capacity remediation.

## Bounded interim configuration and next steps

For an isolated **synthetic** trial only, an operator could cap global PDF content at 24 MiB and 100 files, restrict the database snapshot to 32 MiB, and reserve the existing 2 MiB manifest maximum. This leaves roughly 6 MiB of the 64 MiB plaintext limit for ZIP metadata and margin; actual package creation and verification must still succeed, and Fernet's RAM use is substantially greater than the plaintext size. The database restriction is an external operational constraint, not enforced by the application or the capacity gate; monitoring and stopping writes before that threshold are necessary and do not guarantee coverage. This is not a production-ready configuration. Keep the existing gate blocked and hosted mode disabled.

Provision separate private, operator-owned storage for the original plaintext snapshot, encrypted output, temporary plaintext verification and isolated restore, with free-space monitoring and headroom for retained interrupted artifacts. A starting **planning estimate**, not a measured bound, is at least four times the maximum snapshot size plus operational headroom; account separately for live storage, prior backups and filesystem overhead. Measure peak allocated disk and RSS during a real full-limit drill on the target filesystem, including failures and concurrent processes. Protect staging at rest; deletion is not secure erasure. Keep backup keys separate from ciphertext in protected custody with a tested offline recovery copy. After interruption, preserve and inspect incomplete package, staging and restore artifacts; never use them as a completed backup.

To unblock: identify the actual target Linux distribution and obtain pinned, provenance-verified age and rage packages or binaries; verify interoperability and version support. Implement bounded streaming archive construction and extraction with strict path, entry count and size checks, private exclusive staging, complete authentication before publishing or restore, failure cleanup and documented crash recovery. Cover the configured maximum PDF, database and manifest limits including archive overhead; address the independently unbounded live database. Exercise synthetic data above 64 MiB, wrong keys, modification, truncation, interruptions, isolated restore and account recovery, and record resource peaks. Reassess the gate only after those checks and the remaining production controls pass. Preserve existing Fernet read compatibility.

## Verification

The existing capacity command returned exit 1 and reported `UNSUPPORTED; production readiness BLOCKED` with the default values above. Sequential regressions on the unchanged implementation:

```sh
.venv313/bin/python -m pytest -q tests/test_backup_capacity.py tests/test_encrypted_backup.py tests/test_restore.py tests/test_backup.py tests/test_documents.py tests/test_accounts.py tests/test_upload_recovery.py tests/test_delete_recovery.py
.venv313/bin/python -m pytest -q -rs
```

The focused run passed 118 tests; the full run passed 350, skipped 30 and emitted three deprecation warnings. The skips cover opt-in Linux and Docker tests and missing Tesseract language data. These regressions exercise the existing Fernet path; they are not evidence of streaming backup capacity.
