# Phase 11.3a-3: Linux worker isolation observations

This is evidence from a local experiment, **not a hosted security certification**. The CLI remains a trusted, single-job operator tool. Hosted mode remains disabled. A separate broker, authentication, authorisation, storage, deployment, recovery and adversarial review remain outstanding; do not process private or untrusted PDFs on the strength of these tests.

## Method and observations

On Docker Desktop server 29.9.3, Linux arm64, kernel 7.0.14-linuxkit, cgroup v2, the tests built a separate synthetic probe image from the existing `rtl-pdf-worker:phase113a2` image. The test substitutes that image ID in the launcher process only: the production `IMAGE` constant is unchanged and callers cannot select an image. The probe uses the launcher's actual `_arguments`, daemon selection, journal, deadline, output limit and explicit removal. The only network-policy change was in a separate positive-control container: bridge networking reached a harmless HTTP endpoint on the test host before the isolated probe attempted the same address and port. All input, host markers and endpoint content were synthetic.

Observed in the isolated probe:

- The connection to the controlled endpoint failed with `ENETUNREACH`; the bridge positive control received HTTP 200. This tests that endpoint and runtime, not every possible network escape.
- The synthetic host file and synthetic host account-file path were absent, a synthetic account marker was absent from the container's `/etc/passwd`, the synthetic parent environment marker was absent, and `/var/run/docker.sock` and `/root/.docker/config.json` were absent. The image has its own `/etc/passwd`; the test does not read or compare real host accounts or secrets and does not prove every host path is inaccessible.
- UID and GID were 65532. The effective capability mask was zero; creating an ICMP raw socket failed with `EPERM`. `/proc/self/status` reported no-new-privileges 1 and seccomp mode 2. This does not independently identify the seccomp profile or verify every denied syscall.
- Writing to the root filesystem failed with `EROFS`. Executing a file in `/tmp` failed with `EACCES`. A sequential write reached 16,777,216 bytes before `ENOSPC` (the exact limit observed on this runtime).
- Cgroup files reported memory 536,870,912 bytes, CPU quota/period 100000/100000, and PID limit 32. A synthetic allocation exceeded the memory limit and Docker reported the exact probe container as OOM-killed. The worker started 31 children and the next fork failed with `EAGAIN`. The CPU quota was read from the cgroup; CPU throttling under sustained contention was **not** measured.
- Synthetic timeout and oversized-output jobs raised the expected launcher errors, retained the pending journal and completed the launcher's explicit removal and absence verification. The OOM and observation jobs also retained the journal because they return errors. Existing journal tests simulate uncertain creation and failed or unverified removal and check that the journal remains. These simulations do not prove recovery after an actual daemon or host failure.
- Through the unmodified pinned worker and launcher, English synthetic and repository Persian fixtures matched the local worker for count, inspect and evidence operations (six comparisons). This is a comparison to the local implementation, not independent ground truth for extraction.

The probe's bridge positive control is not the sandbox policy. All isolation observations above use `--network none` and the same other launcher restrictions. The test substitutes a different executable and therefore does not prove the production worker has identical application behaviour. Tests do not establish isolation against a malicious kernel, daemon, privileged host operator, alternative Docker configuration, daemon restarts, or a late create after uncertain failure. No broad container cleanup is performed; the positive-control and worker jobs use unique names and explicit removal.

Run sequentially on a trusted local runtime with the pinned worker image already available:

```sh
RTL_TEST_PDF_PROBE=1 .venv313/bin/python -m pytest -q -s tests/test_pdf_isolation_probe.py
RTL_TEST_PDF_IMAGE=1 .venv313/bin/python -m pytest -q tests/test_pdf_container.py tests/test_pdf_container_journal.py tests/test_pdf_sandbox_image.py
RTL_TEST_PDF_PROBE=1 RTL_TEST_PDF_IMAGE=1 .venv313/bin/python -m pytest -q -rs tests
```

The probe requires Docker Desktop's `host.docker.internal` for the positive control, cgroup v2, loopback/host networking for the synthetic endpoint, and permission to build a local test image. Unsupported environments fail rather than claiming isolation. See [operator recovery](phase113a2-pdf-sandbox.md#operator-recovery-checkpoint) before handling a retained pending journal.
