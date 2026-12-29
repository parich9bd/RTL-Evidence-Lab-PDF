# Phase 01 protocol

The logical records and template split in `fixtures/truth.json` were fixed before extractor implementation. They are the source for rendering, independent of PDF parsing or predictions. The generator and scorer share a declared layout contract, so a rendering bug could affect both. Visual review checks the rendered tables against the logical records.

| Split | Template | Design |
| --- | --- | --- |
| Development | ledger | Four dense columns, alternating scripts |
| Development | stock | Three columns, two-word English label |
| Development | dispatch | Five columns, one empty interior position |
| Held out | hybrid | Four columns, bilingual label and interior gap |
| Held out | summary | Three borderless columns |

The four variants change values and alignment. The held-out designs were known during implementation. Their scores were reserved for evaluation. This tests template transfer within a single generator. It does not isolate a causal effect of RTL direction from spacing or label length.

## Reference coordinates and scoring

Each page is 540 × 200 points. Starting 20 points from the left, accumulate the declared widths in physical left-to-right order. The header occupies y = 20–60 from the top. Three 40-point data rows follow. JSON null denotes an intentionally empty position. A prediction must fit entirely inside an unclaimed non-empty region on page 1. Predictions are processed in extraction order. The first match consumes the region even if its strings are wrong. Duplicates, blank-position predictions and invalid boxes count as extra. Unclaimed regions count as missing.

Every non-empty reference value is numeric. Equality is code-point exact with no numeric conversion, digit substitution or trimming. Review candidates count as predictions. An abstention can earn numeric credit only. Results are summed over cells, so larger templates contribute more. No statistical independence between cells is assumed.

Each elapsed time covers opening, parsing, assigning and closing one PDF with a monotonic timer. Method order alternates per file. Totals exclude imports, generation, scoring and report writing. Single runs are sensitive to caching and scheduling.

## Visual review

With Poppler available, render every page from the repository root.

```bash
mkdir -p tmp/pdfs
for file in fixtures/pdf/*.pdf; do
  pdftoppm -singlefile -r 144 -png "$file" "tmp/pdfs/$(basename "$file" .pdf)"
done
```

Check connected Persian forms, bilingual reading order, digit scripts, zero padding, empty slots, label alignment, clipping and overlap. Compare with the corresponding case in the JSON file. The automated tests separately re-read each predicted crop.

# Phase 02 protocol

The Phase 02 records and split were frozen before implementing geometry v2. The SHA-256 of `fixtures/phase02/truth.json` is `78ef4f3a472d53106c0a5d28fc68e21f652f61dee7730b17de7993513007a5c1`. Three templates (harbour, clinic and station) are development examples. Atlas and delta are held out. Each template has four variants, missing cells and mixed digit scripts. All are borderless and have varied column widths and alignment. Delta brings neighbouring value positions closer, but it does not produce an abstention in the measured run. An additional, separate rendered PDF places one header equidistant between two tracks. Its six leading-zero values must all be preserved with abstentions in the regression test. It is an adversarial test, not part of the 20-document benchmark, and does not have a uniquely identifiable header association.

Phase 02 reuses the physical region scoring contract above. Pair accuracy divides exact header and value matches by all non-empty expected cells. Numeric accuracy has the same denominator. Coverage is non-null header predictions over emitted predictions. Accuracy among assigned is correct pairs over non-null header predictions, including review candidates and extra predictions. If no predictions are assigned the denominator is zero and accuracy is undefined. Abstention rate uses emitted predictions. An omitted reference is missing, while duplicate and invalid-region predictions are extra. The report retains individual failures and reports review separately.

The new method has no access to the reference data. It requires horizontal overlap across at least two rows and rejects components with more than one word in any row. Header proximity uses fixed distance and tie thresholds selected on development fixtures. It groups nearby header words and relies on the shared restricted presentation-form decoder. Unsupported writing, missing repeated evidence and ambiguous header proximity can lead to abstention. A geometrically plausible but incorrect association can still be returned. Times measure one parse and extraction per PDF and are unsuitable for precise performance claims.

# Phase 03 protocol

Twenty image-only scans derive from `fixtures/phase03/truth.json`, using three development templates and two held-out templates. Each has two easy and two degraded scans. Resolution is 180 or 240 dpi, and degradation adds deterministic noise and mild blur. These designs share the same font and row layout. A development scan places a header between two tracks and omits a neighbouring header. `tests/test_phase03.py` checks that the PDFs have no selectable text.

The OCR scorer matches emitted value-box centres to expected page regions and does not normalise Unicode or correct digits. Character error rate is Levenshtein edits over the total expected value characters, including missing values as deletions and extra values as insertions. Numeric accuracy and pair accuracy use the number of expected non-empty cells. Header association is recorded separately from numeric recognition. Coverage and abstention use emitted value tokens. Tesseract confidence is an uncalibrated engine score. Times include PDF rendering and OCR process startup. The run used Tesseract 5.5.6 on arm64 with the tessdata_fast 4.1.0 files. The SHA-256 values are `db1c0a91208aff00d3cf1ed2c1d23f76419afd5f024688b4f71adc3f2ce4a505` for fas and `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2` for eng. Tesseract segmentation can place header tokens in value rows. Such tokens count as extra and contribute insertions to CER. The OCR geometry adapter applies similar overlap and header proximity logic to geometry v2, but operates on OCR words rather than reusing its restricted presentation-form decoder. All associated OCR values are marked for review.

# Phase 03.1 protocol

The Phase 03 development set was used for candidate comparison. The original held-out set was not used for tuning. Before generating the fresh held-out examples, `docs/phase031-freeze.md` recorded the candidate and source hash. The fresh set has three templates with four scans each, using the same generator, font, page dimensions and scoring regions as Phase 03. It is a new template split but not an independently produced corpus. Results remain synthetic and are not statistical evidence of real-world reliability.

The new scorer uses the Phase 03 raw Unicode metric and region matching. Coverage and abstentions divide by emitted tokens. Character edits include extra-token insertions and missing-value deletions. Digit scripts are not normalised. `reports/phase031-dev.json` and `reports/phase031-heldout.json` contain all runs and failures. The sparse candidate has a severe TSV parsing issue on `quartz-2.pdf`, where one emitted token contains multiple lines of TSV. This inflates CER and conceals several missing tokens. It must be fixed in a subsequent experiment with a newly frozen method and untouched evaluation set.
