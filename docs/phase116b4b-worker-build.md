# Phase 11.6b-4b: verified offline worker candidate

**Candidate verified locally; release remains blocked.** Starting point: `249e100c1ba5fb825cce02c0a286222ff220b22a`. The existing launcher trust identity and hosted-mode setting were not changed. This evidence is limited to Docker Desktop, Linux/arm64 and synthetic data; it is not a target-host security assessment.

## Base and artifact verification

Docker Desktop 4.99.0, Engine 29.9.3, reported Linux/arm64. The pinned base reference is `python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f`. A direct `docker image inspect` of that reference returned `No such image`; a disposable no-cache BuildKit stage resolved it from the local BuildKit store (`CACHED`). Within that stage Python reported 3.13.18, SOABI `cpython-313-aarch64-linux-gnu`, glibc 2.41 and Linux aarch64. `python -m pip debug --verbose` listed `cp313-cp313-manylinux_2_27_aarch64`, compatible with the Pillow wheel. The probe image was Linux/arm64; these observations do not independently attest the publisher or base image.

The official [Pillow release metadata](https://pypi.org/pypi/Pillow/13.0.0/json) listed the non-yanked [CPython 3.13 Linux arm64 wheel](https://files.pythonhosted.org/packages/fb/3c/cd0770e96d20bfd990db024bcbd43897ff3e88da1f4782cf90ea231b1d4f/pillow-13.0.0-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl). A bounded `curl -fSL --retry 2 --connect-timeout 10 --max-time 35` download completed; `shasum -a 256` returned `19b66ca0a4d25cc0200b381ce824c7ea090db61427315e73cfb05dbf1b35c369`, matching the metadata. The other seven pinned wheels were obtained from PyPI with `pip download --only-binary=:all: --no-deps` using Linux arm64 / CPython 3.13 compatibility options. Each complete wheel's SHA-256 was compared with its non-yanked filename entry in its version-specific PyPI JSON metadata. The exact filenames, versions and hashes are in [the arm64 lock](../sandbox/pdf/requirements-linux-arm64.lock). The same registry supplies artifacts and expected hashes; this establishes consistency, not independent publisher provenance.

## Offline build

With Docker BuildKit and the pinned base already available, a wheelhouse can be populated on a networked machine using the committed hashes, transferred to the build host, and used offline. The lock supports only the listed Linux arm64 wheels and Python ABI; update it deliberately when changing dependencies or platforms.

```sh
mkdir -p /private/tmp/rtl-worker-wheelhouse
python3 -m pip download --index-url https://pypi.org/simple --require-hashes --only-binary=:all: --no-deps \
  --platform manylinux_2_28_aarch64 --platform manylinux_2_27_aarch64 \
  --platform manylinux_2_17_aarch64 --platform manylinux2014_aarch64 \
  --python-version 3.13 --implementation cp --abi cp313 \
  --dest /private/tmp/rtl-worker-wheelhouse -r sandbox/pdf/requirements-linux-arm64.lock
docker build --no-cache --network=none --platform linux/arm64 --progress=plain \
  --build-context worker_wheels=/private/tmp/rtl-worker-wheelhouse \
  --iidfile /private/tmp/rtl-worker-image-id \
  -f sandbox/pdf/Dockerfile.offline -t rtl-pdf-worker:candidate .
docker run --rm --network none --entrypoint /usr/local/bin/python rtl-pdf-worker:candidate -m pip check
docker run --rm --network none --entrypoint /usr/local/bin/python rtl-pdf-worker:candidate -m pip list --format=freeze
```

The observed build used `/private/tmp/rtl116b4b-wheelhouse`, tag `rtl-pdf-worker:phase116b4b`, and `/private/tmp/rtl116b4b-image-id`. Build instructions were not cached; the pinned base was reused locally. The wheelhouse is a read-only build mount and pip uses `--no-index`, `--only-binary=:all:` and `--require-hashes` with the install step network disabled. The candidate image ID was `sha256:ad3505ae526767d07b263645ea8eb1c160892479b5c9a60c471d2f6c95f5e09b` (Linux/arm64). Image IDs may vary with build metadata; this is the tested local image, not a promise of bit-identical builds. Installed worker packages match all eight lock pins; the base also supplied pip 26.2.2. Both build-time and candidate `pip check` reported `No broken requirements found.` A separate no-cache build against a copied wheelhouse with an appended byte in Pillow failed with `THESE PACKAGES DO NOT MATCH THE HASHES FROM THE REQUIREMENTS FILE`; it did not produce a candidate.

## Synthetic regressions

A disposable copy of `api`, `src`, `tests` and `fixtures` was made under `/private/tmp/rtl116b4b-test`. Only in that copy, the launcher image constant was changed to the candidate's exact ID, and the image-test and isolation-probe references were changed from `rtl-pdf-worker:phase113a2` to `rtl-pdf-worker:phase116b4b`. The real launcher remains pinned to `sha256:381a86d1962100ec94f29e6a92adee917788fb64f2f82fa124be7ce7555891c6`. The existing host `.venv313` supplied the comparison worker and pytest. From the disposable copy, the following ran sequentially:

```sh
RTL_TEST_PDF_IMAGE=1 '/Users/alfa/Desktop/RTL Evidence Lab/.venv313/bin/python' -m pytest -q -rs tests/test_pdf_sandbox_image.py
RTL_TEST_PDF_IMAGE=1 '/Users/alfa/Desktop/RTL Evidence Lab/.venv313/bin/python' -m pytest -q -rs tests/test_pdf_broker.py tests/test_pdf_container.py tests/test_pdf_container_journal.py
RTL_TEST_PDF_PROBE=1 '/Users/alfa/Desktop/RTL Evidence Lab/.venv313/bin/python' -m pytest -q -rs tests/test_pdf_isolation_probe.py
```

Results respectively: **6 passed**, **33 passed**, **10 passed**. They include synthetic English and Persian count, inspect and evidence comparisons, real-worker broker cases, launcher and journal handling, network and filesystem isolation observations, resource limits, timeout, oversized output and cleanup cases. An initial broker run without the opt-in variable passed 27 and skipped six; the subsequent run above included all six. After testing, `docker ps -a --filter name=rtl-pdf-` returned no containers. These tests do not prove cleanup across daemon crashes or power loss, nor isolation on the actual target host.

The earlier Pillow resolution failure remains unexplained; successful downloads now do not establish its original cause. [CVE-2026-137940](phase116b2-python-remediation.md) remains a release blocker: this build does not remediate it. Publisher and base-image provenance, OS and native-library vulnerability coverage, target-host verification and independent security review remain open. Hosted mode remains disabled; no deployment or launcher trust change is authorised by this result.
