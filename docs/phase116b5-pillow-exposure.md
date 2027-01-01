# Phase 11.6b-5: Pillow exposure and remediation assessment

**Release remains blocked.** Assessed on 2027-01-01 UTC at `979e9cd12f52c2139a1be139b2339212bfb8e266`. Pillow 13.0.0 remains installed in the web environment and worker; no verified fixed distribution was available from PyPI during this assessment. This is a scoped investigation, not proof that arbitrary PDFs are safe.

## Advisory and available releases

The [Pillow maintainer advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) lists affected versions `<=13.0.0` and identifies 13.1.0 as patched. [GitHub's reviewed CVE-2026-137940 entry](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9), updated 2026-12-22, likewise lists `<=13.0.0` but says no patched version. These records differ in their patched-version fields. The maintainer's [release discussion](https://github.com/python-pillow/Pillow/issues/10276) says the fix was merged in [PR #10641](https://github.com/python-pillow/Pillow/pull/10641) and is planned for 13.1.0. At approximately 08:10 UTC, the official [PyPI JSON index](https://pypi.org/pypi/Pillow/json) reported latest 13.0.0 and no 13.1.0 release files; `curl https://pypi.org/pypi/Pillow/13.1.0/json` returned HTTP 404. Thus an upgrade to a published, verified fixed wheel cannot yet be made. A planned release or merged source change is not evidence of an available verified distribution.

The reported failure requires an ImageMath integer divide or modulo involving a signed 32-bit mode-I pixel at `INT32_MIN` and a `-1` divisor. The advisory describes a crafted TIFF as one way to provide that pixel; on affected systems the operation can raise a hardware exception and terminate the process. Supplying an image by itself is not the complete trigger: the vulnerable arithmetic must also execute. GitHub rates the issue moderate with availability impact; the maintainer's advisory assigns low severity. This assessment does not rely on either score as a measure of this application's exploitability.

## Application and worker paths

- `api/main.py` routes inspect and evidence requests through `api.pdf_backend.run_pdf`; document upload in `api/documents.py` requests page count through the same backend. The default local backend starts `api/pdf_worker.py` as a bounded subprocess; the optional broker uses the container launcher. Hosted startup remains disabled and the API middleware checks loopback hosts and clients.
- The worker imports pdfplumber at module load and uses pypdfium2 for page count. Inspect uses pdfplumber page characters and image-object metadata, then `src.extract.extract_page` for digital pages. Evidence uses pdfplumber character geometry and rejects pages with image objects. These checks occur after PDF libraries have begun parsing; they are not a sanitisation boundary. The worker does not invoke the research OCR modules.
- Repository searches of `api` and `src` found no direct `ImageMath`, `_imagingmath`, `lambda_eval`, or `unsafe_eval` use. A source search of installed pdfplumber and pdfminer found no `ImageMath` reference. pdfplumber's optional `Page.to_image` imports Pillow for visualisation; the reviewed worker and extractor do not call that method. This static inspection does not prove that every indirect or dynamically loaded path is unreachable, and it is not a crafted-PDF exploitability test. No path from an untrusted PDF to the specific ImageMath arithmetic was established.
- Separate research OCR code renders pages to Pillow images; `src/ocr31.py` and `src/ocr32.py` also use `ImageOps.grayscale` and thresholding. These modules are outside the reviewed API worker path but would be affected by removing Pillow. Their use of Pillow is not evidence that they invoke the vulnerable ImageMath operation.

The local subprocess has file, CPU and other limits but is explicitly not a security sandbox; the experimental container adds controls tested only on Docker Desktop. A native process crash can fail a request, and repeated failures could affect availability. No conclusion is drawn that a PDF can trigger this specific CVE through the reviewed paths, or that the existing boundaries eliminate other PDF or native-library vulnerabilities. Continue using trusted synthetic inputs only; do not enable hosted mode or process untrusted/private material on the strength of this assessment.

## Removal and next steps

Installed metadata for pdfplumber 0.11.11 requires `Pillow>=13.0.0`, and reportlab 5.2.0 in the web/research requirements also requires Pillow. In a disposable writable container derived from the previously tested candidate `sha256:ad3505ae526767d07b263645ea8eb1c160892479b5c9a60c471d2f6c95f5e09b`, the following exited 1 with `pdfplumber 0.11.11 requires pillow, which is not installed.`:

```sh
docker run --rm --network none --user 0 --entrypoint /bin/sh rtl-pdf-worker:phase116b4b \
  -c 'python -m pip uninstall -y pillow >/dev/null && python -m pip check'
```

Removal would leave an unsupported dependency graph and break the direct OCR imports; it is not a safe drop-in remediation. No dependency pins, worker build, launcher identity or advisory settings were changed. Consequently no new candidate image or remediation regression run is claimed. The earlier [worker build and synthetic regressions](phase116b4b-worker-build.md) remain applicable only to their stated image and environment.

When an official fixed release is actually available, verify its advisory status, compatibility and artifact hashes, update all applicable locks, rebuild without cached instructions, and run the focused worker, broker and isolation checks and full backend regressions sequentially. Independently reassess publisher provenance, operating-system and native-library coverage, target-host isolation and the remaining [release gates](phase11-readiness.md). A dependency upgrade alone does not establish production readiness.
