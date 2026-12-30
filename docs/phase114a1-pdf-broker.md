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
