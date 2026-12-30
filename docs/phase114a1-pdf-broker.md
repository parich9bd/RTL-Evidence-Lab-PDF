# Phase 11.4a-1: local PDF broker

Experimental local operator tool only. Hosted mode remains disabled; the API and local demo do not use this broker. Do not use it to process private or untrusted documents as a production service. The same-user macOS tests do not establish an OS privilege boundary. Docker access is privileged.

Create a short, private socket directory and run from the repository root with the pinned worker image already installed and verified as described in [the launcher notes](phase113a2-pdf-sandbox.md):

```sh
mkdir -m 700 /tmp/rtl-pdf-broker-$UID
.venv313/bin/python -m api.pdf_broker /tmp/rtl-pdf-broker-$UID
```

In another terminal, with a synthetic PDF:

```sh
.venv313/bin/python -m api.pdf_broker_client /tmp/rtl-pdf-broker-$UID/broker.sock fixtures/phase02/pdf/harbour-1.pdf count
```

Stop with Ctrl-C. A pre-existing socket is never deliberately removed on startup; investigate stale endpoints before removing them. The directory must be owned by the broker user and private. The socket is mode 0600; OS peer credentials must identify the broker's own UID. One request per connection: a four-byte network-order length and JSON header containing exactly `operation`, `page`, `size`, followed by another length and the PDF bytes. Operations are `count`, `inspect`, `evidence`. The response is a length-prefixed JSON object. No paths, commands, flags, images or mounts are accepted. Header, PDF and response sizes are bounded; one client is admitted at a time, others receive busy. A deadline includes input and processing; disconnect and shutdown cancel the job and wait for launcher cleanup. The launcher's existing pinned image verification, validation, journal and recovery procedure remain authoritative. Failed jobs can leave a pending journal even after removal; follow the linked manual recovery procedure. Abrupt termination, daemon failure and late creates remain unresolved. Never delete a journal merely to resume service.

## Remaining Linux deployment and test plan

The default same-UID mode and 0700 directory cannot support distinct API and broker accounts. Before integration, independently review the Linux socket ownership, ACL and `SO_PEERCRED` policy for the dedicated API UID and broker-controlled directory. Run the broker under a separate dedicated identity with Docker socket access, a durable private journal and controlled service environment; deny the API identity Docker socket, group membership, Docker credentials and broker account access. Lock down socket parent directories, service configuration and other Docker clients. This requires implementation and review, not a permission change to the current prototype.

On the actual target Linux host, test authorised and unauthorised real UIDs, socket replacement and directory permissions, direct Docker denial from the API account, fixed image/flags, concurrent and malformed requests, size and output limits, disconnects, deadlines, broker termination, daemon failure/restart, uncertain creates, journal preservation and manual reconciliation. Verify worker isolation and resource controls independently with synthetic adversarial workloads. Document exact host/runtime versions, positive and negative controls and results. Do not claim a privilege boundary until these tests and security review pass; retain all other hosted release gates.

## Results

On macOS, Python 3.13 and Docker Desktop, sequential `RTL_TEST_PDF_IMAGE=1 .venv313/bin/python -m pytest -q tests/test_pdf_broker.py tests/test_pdf_container.py tests/test_pdf_container_journal.py tests/test_pdf_sandbox_image.py`: 34 passed. The broker tests compare synthetic English and repository Persian fixtures against the local worker for all three operations; this is not independent extraction ground truth. Rejected peers are simulated, not a real separate-user test. Full suite: `.venv313/bin/python -m pytest -q` 216 passed, 23 skipped, 3 deprecation warnings. Docker and socket tests require access outside the execution sandbox. Existing isolation and recovery limitations in the launcher documentation still apply.

## Phase 11.4a-2a: explicit Linux UID allowlist

The standalone broker also accepts `--peer-mode linux-allowlist --allow-uid UID` (repeat `--allow-uid` for each numeric UID). The default remains same-UID. Linux allowlist mode requires Linux `SO_PEERCRED` and a non-empty allowlist; invalid configuration fails before the socket is created. Each connection is checked before any request is read; missing, malformed or unauthorised credentials are rejected. There is no fallback to same-UID. UIDs are numeric, interpreted in the broker's user namespace, and should be assigned deliberately. Only callers able to traverse the parent directories can connect. In this mode the broker-owned socket directory must not be writable by group or others; its traversal permissions must be configured for the intended clients. The socket is mode 0666, so any process able to traverse the path can connect and the UID check is essential. Protect all parent directories and ACLs against replacement or untrusted writes; mode checks do not validate ACLs or parent directories.

The disposable Linux integration test (`tests/test_pdf_broker_linux_integration.py`) ran in a network-disabled Linux container using a harmless in-process worker. The broker ran as root solely to start clients that dropped supplementary groups, GID and UID to distinct unprivileged numeric identities 65534 and 65533. The authorised client received the expected response; the other connection was rejected and the worker was called only once. The test also checked the socket mode. This verifies `SO_PEERCRED` enforcement in that container's user namespace, not a deployed service boundary or the behaviour of all Linux configurations. It does not test Docker access restrictions, host account isolation, ACLs, parent directory protection, user-namespace mappings, socket replacement attacks, service configuration, worker isolation, resource limits or recovery. Those controls and the target-host tests below remain necessary. No API integration or deployment is included.

## Phase 11.4a-2b1: opt-in Linux filesystem validation

This standalone broker can validate a pre-provisioned filesystem boundary with `--peer-mode linux-allowlist --allow-uid CLIENT_UID --journal-directory /absolute/private/journal --socket-gid SHARED_GID`. Both new options are required together. The broker must run as a non-root UID and primary GID, and the shared GID must be non-root and belong to the broker's primary or supplementary groups. Each allowed UID must be non-root and different from the broker UID. Use distinct dedicated accounts and a dedicated shared group; the group also needs to be available to the intended client. The broker does not create accounts, assign groups, create these directories or repair their permissions.

The socket directory must already be owned by the broker UID and shared GID with mode `0750`; the journal directory must be owned by the broker UID and its primary GID with mode `0700`. They must be separate, non-nested absolute paths. Every component from `/` through each directory must be a directory owned by root or the broker, must not be group- or world-writable, and must have neither a POSIX access ACL nor a default ACL. Components are opened without following symlinks. An unsupported or failed ACL check rejects startup, as do missing components and incorrect ownership or modes. The broker creates the endpoint with a restrictive umask, assigns its shared GID and changes its mode to `0660`; it still verifies `SO_PEERCRED` against the UID allowlist. It does not remove a pre-existing endpoint. The journal path is passed to the existing launcher; its recovery requirements are unchanged.

These checks assume the kernel and filesystem report ownership, modes and ACLs correctly, and that root and the broker identity are trusted not to replace or modify the checked paths after validation. Mount namespace and mount administration, non-POSIX access mechanisms, broker process integrity, service configuration and account/group administration are outside this check. The legacy same-UID default is unchanged. The earlier allowlist mode without both new options is also unchanged and **does not provide this filesystem validation**; it is not a substitute for this opt-in boundary.

### Disposable Linux results

On Docker Desktop's Linux `7.0.14-linuxkit` aarch64, Python `3.13.18`, the following ran against the repository mounted read-only, with networking disabled and no host Docker socket or other host directories mounted. The container's writable overlay is disposable; a tmpfs was unsuitable here because it reported ACL operations as unsupported, which the validator correctly rejected.

```sh
docker run --rm --network none \
  --mount "type=bind,src=$PWD,dst=/work,readonly" -w /work \
  -e PYTHONDONTWRITEBYTECODE=1 -e RTL_DISPOSABLE_LINUX_TEST=1 \
  python:3.13-slim sh -c 'mkdir -m 755 /boundary && exec python -m unittest discover -s tests/linux_boundary -v'
```

Result: **5 tests passed**. Root in the disposable container only prepared fixtures and launched child processes with broker UID/GID 21001, client UID/GID 21002, untrusted UID/GID 21003, and shared GID 21004. The non-root broker used a harmless in-process worker. The authorised client received a valid response; the untrusted client had shared-group access to the socket but was rejected by the credential allowlist. The API-like client could neither read nor write an existing private journal file nor create a file there. The endpoint had the expected broker UID, shared GID and `0660` mode. Negative cases rejected unsafe ancestor/socket/journal modes, wrong socket owner or group, symlinked final and ancestor components, actual POSIX access and default ACLs, an existing stale socket, and a simulated unsupported ACL check. The stale socket remained in place. These are container observations, not a target-host security claim.

Sequential local results on macOS: `RTL_TEST_PDF_IMAGE=1 .venv313/bin/python -m pytest -q tests/test_pdf_broker.py tests/test_pdf_container.py tests/test_pdf_container_journal.py tests/test_pdf_sandbox_image.py` **39 passed**; `.venv313/bin/python -m pytest -q` **221 passed, 29 skipped, 3 deprecation warnings**. The Linux harness is explicitly skipped outside its disposable environment. A prior local run was interrupted after discovering that the new harness lacked that guard; it was corrected before the reported successful runs.

Before any hosted use, verify the boundary on the actual target Linux host, including real service identities, all ancestor mounts and access-control mechanisms, group memberships, direct Docker socket and credentials denial to the API account, service hardening, socket replacement under the actual deployment environment, and failure/recovery behaviour. Independently review and test worker isolation, resource controls, daemon failures, uncertain creates, journal preservation and manual reconciliation. This phase does not integrate the API, test a Docker socket restriction, enable hosted mode, or resolve those release gates.
