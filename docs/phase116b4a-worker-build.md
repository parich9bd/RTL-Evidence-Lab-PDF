# Phase 11.6b-4a: worker rebuild blocked

**Blocked; no candidate image was produced.** This checkpoint records a failed rebuild from `4f36f4686fab5bf004037c968373039585688ace`. It does not change the worker, the trusted launcher image or the hosted-mode setting.

## Reproduction

On 2027-01-01, Docker Desktop 4.99.0 / Engine 29.9.3 reported Linux/arm64; the client host was Darwin/arm64. After starting Docker Desktop, the following exited 1:

```sh
docker build --no-cache --progress=plain -f sandbox/pdf/Dockerfile -t rtl-pdf-worker:phase116b4a .
```

BuildKit resolved the pinned base `python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f` from its local store (`CACHED`); the subsequent Dockerfile instructions ran without layer cache. Pip downloaded metadata for pdfplumber, pdfminer.six and pypdfium2, then reported:

```text
ERROR: Could not find a version that satisfies the requirement Pillow==13.0.0 (from versions: none)
ERROR: No matching distribution found for Pillow==13.0.0
```

The failure alone does not distinguish registry connectivity from incompatibility. The Dockerfile uses Python 3.13; [PyPI's release metadata](https://pypi.org/pypi/Pillow/13.0.0/json) reports Pillow requires Python >=3.11 and lists a non-yanked `pillow-13.0.0-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl` with SHA-256 `19b66ca0a4d25cc0200b381ce824c7ea090db61427315e73cfb05dbf1b35c369`. This is a CPython 3.13 Linux arm64 wheel requiring a compatible manylinux/glibc environment; actual base-image tag compatibility was not independently verified in this run.

An HTTPS request to the release metadata returned HTTP 200 outside the restricted execution sandbox; the same request inside it failed with `curl: (6) Could not resolve host: pypi.org`. Direct downloads from the [official PyPI file host](https://files.pythonhosted.org/packages/fb/3c/cd0770e96d20bfd990db024bcbd43897ff3e88da1f4782cf90ea231b1d4f/pillow-13.0.0-cp313-cp313-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl) failed: first `curl: (28) SSL connection timeout`, then a retry reported `Operation timed out after 100002 milliseconds with 234039 out of 6515908 bytes received`, followed by two 100-second timeouts with zero bytes received. Therefore the published digest was **not verified against a complete downloaded wheel**. Metadata availability does not establish file-host availability to the Docker build or prove the precise pip failure cause.

## Inputs and constraints

The unchanged worker pins are `pdfplumber==0.11.11`, `pdfminer.six==20260107`, `pypdfium2==5.16.1`, `Pillow==13.0.0`, `cryptography==51.0.1`, `cffi==2.1.1`, `pycparser==3.12`, and `charset-normalizer==3.5.3`. Installed package metadata in the existing host Python 3.13 environment reports pdfplumber requires `pdfminer.six==20260107`, `Pillow>=13.0.0` and `pypdfium2>=5.15.2`; pdfminer.six requires `charset-normalizer>=2.0.0` and `cryptography>=36.0.0`; cryptography requires `cffi>=2.0.0` for CPython, and cffi requires pycparser for CPython. This host metadata is not evidence of a fresh Linux installation. The build has version pins and a base digest, but no complete artifact hash lock or independent publisher/base-image attestation.

## Verification and outstanding work

No image ID, installed-version report or `pip check` exists for a fresh candidate. The synthetic English and Persian count, inspect and evidence comparisons, isolation, resource-limit, broker and cleanup regressions were **not run against a fresh image**. The earlier cached-image results in [Phase 11.6b-3](phase116b3-stabilisation.md) remain limited to that image. The trusted launcher image remains `sha256:381a86d1962100ec94f29e6a92adee917788fb64f2f82fa124be7ce7555891c6`.

Retry with reliable access to both the package index and file host, verify the downloaded artifact against independently obtained metadata, then build without cached instructions and run the candidate-specific checks in a disposable copy. Do not replace launcher trust based on this failed attempt. [CVE-2026-137940](phase116b2-python-remediation.md), Python artifact and publisher provenance, base-image provenance and OS/native-library coverage remain unresolved; even a successful build would not resolve the CVE. Hosted mode remains disabled and release remains blocked.
