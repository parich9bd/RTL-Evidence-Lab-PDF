# RTL Evidence Lab

A local Python experiment in extracting Persian and English PDF tables without losing the connection between a value and its column.

A reviewer checking an inventory report can spot a garbled word. A perfectly transcribed quantity silently filed under the price column is harder to catch. Converting a code like `۰۰۱۰` into an integer can destroy evidence too. [Microsoft MarkItDown issue #2336](https://github.com/microsoft/markitdown/issues/2336) describes related reading-order and column-association problems in Arabic PDFs. This project tests its own methods on synthetic Persian and English tables.

### Research question
Does using PDF geometry preserve header–value relationships more reliably than pairing words in reading order?

## Phase 01 · Local research prototype

The intended users are analysts, document reviewers and engineers evaluating extraction pipelines. The prototype generates fixtures, extracts cells, records uncertainty and measures failures. The proposed web application would let a reviewer select a value, see the source region, correct the association and approve an export. That interface and approval workflow are planned.

## How it works

1. ReportLab renders logical records from [frozen ground truth](fixtures/truth.json). Arabic Reshaper and python-bidi prepare display text with [Vazirmatn v33.003](https://github.com/rastikerdar/vazirmatn/tree/v33.003), distributed with its [SIL Open Font Licence](fixtures/fonts/OFL.txt).
2. pdfplumber reads words and glyph positions from the PDF alone. Both methods group words by line and share a restricted Persian presentation-form decoder. Numeric tokens stay as Unicode strings.
3. **Baseline** pairs the nth word in each row with the nth header word. **Geometry** groups words between vertical lines spanning the table. It can keep multi-word labels together and skip empty positions. Without boundaries it abstains.
4. The evaluator matches predicted boxes to expected page regions and compares strings. Only generation and scoring read the answer key.

Each output record includes a one-based page number, value box in PDF points `[left, top, right, bottom]` from the top left, original value, nullable header and status. `assigned` means the rule produced a candidate. `review` flags a positional count mismatch or a grouped label. `abstain` retains the value with a null header. These flags are heuristic and can miss errors.

## Reproduce locally

Tested with native CPython 3.14 on Apple Silicon. Use the repository root. Dependency installation needs package access. Generation, tests and evaluation run offline.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
python fixtures/generate.py
python -m evaluation.run --split dev
python -m pytest -q
python -m evaluation.run
python -m src.extract fixtures/pdf/dispatch-1.pdf geometry
python -m src.extract fixtures/pdf/dispatch-1.pdf baseline
```

The PDFs are committed, so regeneration is optional. The full evaluation rewrites [results](reports/results.json), including machine-dependent timings. For a new experiment, develop on the dev split before running the full tests and evaluation.

## Repository

| Path | Purpose |
| --- | --- |
| [src](src/) | PDF-only extraction and JSON command line |
| [fixtures](fixtures/) | Synthetic records, font, generator and 20 single-page PDFs |
| [tests](tests/) | pytest coverage of cell evidence, strings and scoring |
| [evaluation](evaluation/) | Paired benchmark runner |
| [reports](reports/) | Counts, timings and individual failures |
| [docs](docs/) | [Protocol and visual checks](docs/protocol.md) |

## Evaluation

Five templates contribute four documents each. Three templates are for development and two are held out. Every method sees the same documents. Pair accuracy requires both strings to match at the expected location. Numeric accuracy ignores header assignment. Both use all non-empty expected cells, including abstentions. Missing and extra count unmatched regions and predictions respectively. Abstention rate uses all emitted values.

## Limits and roadmap

Phase 01 covers one horizontal table per page, a single header line and single-token numeric cells. Cases share one renderer, font and row spacing. Templates are authored locally and visible in the repository. This small, non-blind benchmark cannot establish general reliability on real documents. Arbitrary bidirectional runs, logical-order encodings, fragmented values, merged cells, rotated text and scans are outside scope. No OCR, training, uploads or hosted inference are involved.

Next, test borderless column detection on fresh templates with a locked evaluation protocol. Later work could add evidence highlighting, human correction and reviewed export. Production readiness remains unassessed.

## Phase 02 · Borderless experiment

`geometry_v2` keeps the Phase 01 methods intact. For ruled tables it uses the original geometry method. For borderless tables it clusters values whose horizontal boxes overlap across at least two rows, then associates header words with nearby clusters. Ties, unsupported labels, singleton clusters and clusters containing multiple values in one row result in abstention. The thresholds are heuristics, not calibrated confidence estimates. Different alignment between rows can break clustering. Nearby unrelated headers can still be assigned incorrectly, including with an `assigned` status. Review all outputs before use.

The new corpus is in [fixtures/phase02](fixtures/phase02/). Its three development and two held-out templates were fixed before implementing the method. They use the same font and basic page layout as Phase 01, so they are not independent of the overall generator design. An additional isolated ambiguous PDF tests abstention but is not included in the benchmark. This limits the uncertainty assessment.

Run the development-only evaluation while modifying the method, then run all tests and the paired report:

```bash
python fixtures/phase02/generate.py
python fixtures/phase02/generate_ambiguous.py
python -m evaluation.phase02 --corpus phase02 --split dev
python -m pytest -q
python -m evaluation.phase02
python -m src.extract fixtures/phase02/pdf/harbour-1.pdf geometry_v2
```

The last evaluation writes [Phase 02 results](reports/phase02-results.json), including per-template counts, timings and failures. It does not overwrite the [original Phase 01 report](reports/results.json). Both corpora remain small synthetic examples. Results do not establish statistical significance or real-world reliability. Future work should add challenging ambiguous PDF fixtures, varied renderers and a genuinely independent evaluation set.

## Phase 03 · OCR prototype

The local OCR adapter in `src/ocr.py` uses Tesseract with `fas+eng`, and renders image-only pages using pypdfium2. Install Tesseract and its Persian and English trained data locally, then confirm `tesseract --list-langs` includes both codes. On Homebrew, `brew install tesseract tesseract-lang` provides the engine and language data. Alternatively, install the two official [trained data files](https://tesseract-ocr.github.io/tessdoc/Data-Files) and set `TESSDATA_PREFIX` to their directory.

```bash
mkdir -p tmp/tessdata
curl -fL https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/fas.traineddata -o tmp/tessdata/fas.traineddata
curl -fL https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/eng.traineddata -o tmp/tessdata/eng.traineddata
export TESSDATA_PREFIX="$PWD/tmp/tessdata"
tesseract --list-langs
python fixtures/phase03/generate.py
python -m pytest -q
python -m evaluation.phase03
python -m src.ocr fixtures/phase03/pdf/orchard-1.pdf
```

The OCR adapter emits raw Tesseract strings and confidence scores. Scores are not calibrated probabilities. OCR cells use a zero-based `page_index` and top-left PDF point coordinates. Each associated OCR value requires review. Unassociated values abstain. Pages with selectable characters use the original text extraction pipeline, which returns its existing one-based `page` field. The adapter rejects rotated or cropped image pages. Text detection by presence of any character can misclassify mixed-content pages. It supports a single header row and repeated value tracks, and does not reliably recover complex tables or every OCR word. OCR preprocessing, headers and associations can fail independently. No numeric repair is performed.

The Phase 03 scans and evaluation are synthetic. Five templates share a renderer, font and row layout, with different column widths and text. They are not fully independent. Image resolution and mild noise/blur vary by case. One development scan places a shared header between adjacent value tracks and omits the second header. The measured [OCR results](reports/phase03-results.json) include per-document errors. Scans are evaluated as an end-to-end pipeline, so segmentation errors can add extra tokens. Character error rate includes unnormalised OCR control characters. The reported numbers do not establish real-world performance.

## Phase 03.1 · OCR segmentation investigation

The frozen `sparse` candidate in `src/ocr31.py` uses Tesseract PSM 11 and groups words by vertical overlap. The Phase 03 baseline remains available. The [development report](reports/phase031-dev.json) compares the baseline, spatial grouping, fixed thresholding and sparse OCR. The [fresh held-out report](reports/phase031-heldout.json) compares only the frozen candidate with the baseline. Fresh templates still share the Phase 03 renderer and font. The [freeze record](docs/phase031-freeze.md) records the method and selection trade-off.

The OCR document adapters now expose a zero-based `page_index` for both text and image pages. This changes the earlier text-page adapter output, which used one-based `page`; the standalone Phase 01 extractor remains unchanged. Values are returned as Tesseract supplied them, including any control characters. Source boxes remain in top-left PDF points.

The fresh test exposed a severe parsing failure in one sparse OCR output. A token contains multiple TSV records, inflating character error rate and causing missing values. The frozen method was not adjusted after the held-out run. It is an unresolved defect and these results are not ready for deployment.

For Phase 04, **the interface must visibly label all scanned-document results as requiring human review until independently validated**, regardless of OCR confidence or association status.

```bash
export TESSDATA_PREFIX="$PWD/tmp/tessdata"
python -m evaluation.phase031
python fixtures/phase031/generate.py
python -m evaluation.phase031 --fresh
python -m pytest -q
```

## Phase 03.2 · Strict TSV parsing

The new `src/ocr32.py` candidate retains the Phase 03.1 OCR and layout algorithm and uses `src/tsv.py` to parse Tesseract output as physical tab-separated lines. Quotes are literal. A malformed schema, record, confidence or coordinate raises a line-numbered error instead of silently merging records. The Phase 03.1 implementation and reports remain unchanged. The saved regression fixture reproduces the unmatched quote from `quartz-2.pdf`.

The [development](reports/phase032-dev.json) and [fresh held-out](reports/phase032-heldout.json) results were identical between the frozen and repaired candidates on aggregate. No quote-merging case occurred in those evaluation splits. The [freeze record](docs/phase032-freeze.md) documents the candidate before fresh fixtures were created. These scans remain synthetic and share a renderer and font. Scanned results remain experimental and require human review.

```bash
export TESSDATA_PREFIX="$PWD/tmp/tessdata"
python -m evaluation.phase032
python fixtures/phase032/generate.py
python -m evaluation.phase032 --fresh
python -m pytest -q
```

## Phase 04 · Local digital PDF viewer

Run the local research viewer from the repository root:

```bash
source .venv/bin/activate
python -m viewer.server --port 8765
```

Open `http://127.0.0.1:8765`, choose a PDF and select a value to highlight its source box. The server binds to loopback only. PDF bytes are processed in memory and are not intentionally saved or sent to a cloud service. The viewer supports up to 30 pages and 10 MiB per file. It uses geometry v2 for pages containing selectable text. Detection is based on whether a page has any text, so mixed image/text pages can be misclassified. Rotated or cropped pages are rejected. The extraction engine supports limited table layouts, and may omit or incorrectly associate values. Always verify the page.

Image-only pages are displayed with a visible **human review required** warning. The viewer does not run OCR, edit values, persist reviews or export results. OCR remains experimental. This local server is a research prototype and is not designed for public network deployment or untrusted multi-user use.

On the saved Phase 03.1 `quartz-2.pdf` reproduction, the frozen parser emitted one 994-character token and missed 7/8 expected values. The repaired parser emitted nine tokens, with 0 missing and one extra. It preserved 4/8 expected numeric strings exactly and assigned no correct header–value pairs. This known failure case was used for debugging, so it is not an independent evaluation.

## Phase 04.1 · Local web workspace

The new Next.js workspace uses the existing `geometry_v2` extractor through a local FastAPI service. PDF.js renders the original PDF in the browser; selecting a value highlights its source coordinates. English and Persian controls switch the interface direction. The original Python viewer above and all extraction engines remain available.

The following setup was verified on macOS with Python 3.13.9, Node.js 24.12.0 and local Google Chrome. Install Python 3.13 and Node.js first. From the repository root, create a separate environment (replace `python3.13` with the path to your Python 3.13 executable if needed):

```bash
python3.13 -m venv .venv313
source .venv313/bin/activate
python -m pip install -r requirements-web-lock.txt
cd frontend
npm ci
cd ..
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd frontend
npm run dev -- --hostname 127.0.0.1
```

Open http://127.0.0.1:3000. To run the checks from the repository root:

```bash
TESSDATA_PREFIX="$PWD/tmp/tessdata" .venv313/bin/python -m pytest -q
cd frontend
npm run lint
npm run typecheck
NEXT_DIST_DIR=.next-build npm run build
PLAYWRIGHT_CHROME=1 npm run test:e2e
```

The full Python run requires Tesseract and the `fas` and `eng` language data described in Phase 03 above; without them the OCR integration case is skipped. The browser test starts both services and requires ports 13000 and 18000 to be free. The command above uses an installed Google Chrome, as in the verified setup. Alternatively run `npx playwright install chromium` once and use `npm run test:e2e` to use Playwright's Chromium. The Python lock captures the tested environment; `requirements-web.txt` remains the top-level dependency specification.
Only run these development services on loopback. The API accepts PDFs up to 10 MiB and 30 pages, rejects rotated or cropped pages, and processes bytes in memory. The API classifies pages with both text and detected PDF images as mixed, and image-only pages as scanned. Neither is extracted or eligible for reviewed export. This conservative heuristic can flag ordinary logos and can miss raster content not represented as a detected PDF image. OCR is experimental and is not run here; mixed and scanned pages require human review. Extraction is limited to the supported layouts and can omit or misassociate values; verify every result against the source. This is a local foundation, not a hardened public multi-user service.

## Phase 05 · Human review and local exports

Select an extracted cell to compare its immutable original header and value with editable proposed strings. Choose **Approve**, **Reject** or **Mark unreviewed** explicitly. Extractor statuses are independent of human decisions. Editing either proposal resets the decision to unreviewed. Decisions and corrections are kept only in the current browser session; switching documents asks before discarding changes, and refresh or closing the tab loses them. Download an audit before leaving if you need a record; importing or resuming an audit is not supported.

Each cell ID combines the SHA-256 fingerprint of the original PDF bytes, one-based page number and a fingerprint of its bounding box and occurrence. It is stable for the same document and extractor output; changes to the PDF or extraction geometry may change IDs. Boxes use top-left PDF points. The audit JSON contains all extracted cells and their original and proposed strings, source page, box, extractor status and human decision. Reviewed JSON and CSV include only explicitly approved digital cells. The CSV prefixes every field with an apostrophe to make spreadsheet formula interpretation and numeric coercion less likely; use JSON for exact strings. No numeric normalisation is performed.

Scanned and mixed pages remain unsupported for extraction: OCR is experimental and no values on those pages can be approved in this workspace. Image detection is conservative but incomplete; all evidence still requires human verification. Exports are local files selected by the user and are not an authentication or tamper-proof audit system. The application is intended for a single local user; do not expose either service on the network.

The browser tests use separate loopback ports 13000 and 18000; keep those ports free when running `PLAYWRIGHT_CHROME=1 npm run test:e2e`. The frontend's optional `NEXT_PUBLIC_API_PORT` changes only the loopback API port and must be set at build time for production builds.

## Phase 06 · Renderer-transfer evaluation

The frozen LibreOffice-authored synthetic benchmark, criteria, per-document results and mixed-page limitation are documented in [the Phase 06 research report](docs/phase06-renderer-transfer.md). The pre-evaluation manifest and original PDFs are committed under `fixtures/phase06`; previous reports and extraction algorithms remain unchanged. Run `.venv313/bin/python -m evaluation.phase06` from the repository root to verify their hashes and reproduce the saved aggregate and failures.

## Phase 06.1 · Experimental table discovery

The frozen experimental `geometry_v3` candidate and its development and fresh-corpus comparisons are documented in [the Phase 06.1 report](docs/phase061-results.md). The workspace continues to use `geometry_v2`; the candidate is not a production replacement.

## Phase 07 · Python environment

The Phase 07 dependency lock extends the existing web lock with scikit-learn and its resolved dependencies. It was checked with Python 3.13.9 on macOS ARM64. Install it into a Python 3.13 virtual environment with `python -m pip install -r requirements-phase07-lock.txt`, then check the environment with `python -m pip check`.

### Experimental glyph evidence review (Phase 09.1)

With the local API and frontend running, open a digital PDF and choose **Experimental evidence review**. Select glyphs on the rendered page, propose a group, and explicitly link selected physical header glyphs. Verify the source and unresolved relationships yourself before accepting; edits revoke approval. Approved evidence has a separate JSON download and does not alter the existing extraction exports. For a safe demonstration use `frontend/tests/fixtures/review-multipage.pdf`. See [the workflow and limitations](docs/phase091-evidence-workspace.md).

### Portable evidence-review sessions (Phase 09.2)

In Evidence Review, **Download Review Session** saves the current groups and review history as local JSON. Reopen the exact same PDF and choose **Resume Review Session (JSON)** to validate and restore it. Imported reviews are unauthenticated; previously approved groups require a fresh human check and acceptance before approved export. Session files can contain document text and decisions, so store them carefully. See [the session workflow and format](docs/phase092-review-sessions.md).
