# Phase 06: Renderer-transfer evaluation

## Scope and freeze

This small synthetic transfer experiment is not evidence of general reliability. Six one-page digital invoice and inventory documents were authored as HTML and exported by LibreOfficeDev 26.8.0.0.alpha0 Writer/Web, using DejaVu Sans (the bundled font and licence are in `fixtures/phase06/fonts`). This differs from the earlier ReportLab/Vazirmatn fixture pipeline. The PDFs embed DejaVu Sans; LibreOffice also used Liberation Sans Bold for some title glyphs. All data are invented, not copied from real or private documents.

The pages contain Persian and English headers, ASCII and Persian digits, leading-zero identifiers, repeated equal numbers and neighbouring `Qty`/`Count` or stock/count columns. A seventh, separate page contains a rasterised synthetic inventory table and a selectable caption on the same page. It is excluded from quantitative digital-page metrics.

Before either method ran on these pages, commit `68c2683` locked the PDFs and hashes, authored ground truth, one-based physical cell regions, eligibility/exclusions, extractor hash and scoring protocol in `fixtures/phase06/manifest.json`, together with the evaluation script. The methods are the existing `baseline` and `geometry_v2` in the same frozen `src/extract.py`; neither was tuned after evaluation. All six eligible pages were evaluated by both methods. No bootstrap or significance claim is made.

## Results

Numeric exact match is an exact Unicode value match in the correct physical region divided by all 72 expected cells, **including cells for which the extractor abstained**. Pair accuracy additionally requires the exact authored header. Coverage is matched non-abstaining predictions divided by 72. Abstentions are counted over all emitted tokens, including extras; missing and extra are unmatched expected regions and predictions respectively. No digit conversion, zero stripping or text-based matching is used. Each region can match at most one emitted box. The frozen manifest contains the full procedure.

| Method | Numeric exact | Header–value pairs | Coverage | Abstentions | Missing | Extra |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 72/72 | 0/72 | 0/72 | 138/138 | 0 | 66 |
| geometry_v2 | 72/72 | 0/72 | 0/72 | 138/138 | 0 | 66 |

Every digital document had the same counts: 12/12 exact values, 0/12 pairs, 0/12 covered, 23 abstentions among 23 emitted tokens, 0 missing and 11 extras. Consequently, the paired difference `geometry_v2 − baseline` is zero for each reported count in each of the six documents and in aggregate. The exact strings being present in abstained boxes does not make them usable header–value evidence. The extra count includes tokens from titles, metadata and table headers, not only spurious numbers.

On `invoice-north.pdf`, for example, the expected `کد` / `00012` cell was emitted as `00012` with no header and status `abstain`; a slash from the title was also emitted as an extra. Both methods treat the first extracted line as the header row, although these documents put a bilingual title and invoice metadata before the table. The first line's Persian words are not the presentation-form grammar accepted by the existing label function. These observations explain this failure mode for this corpus; they do not establish that a single change would solve other layouts. See `reports/phase06-results.json` for every document, prediction-level failure and paired difference.

## Mixed scan/text limitation

`mixed-scan.pdf` has 41 selectable characters and one raster image on its single page. The current workspace determines `digital` from the presence of any selectable character, so it classifies this mixed page as digital and does not display the scanned-page warning. The table within the image is not extracted as digital text. This is a material safety limitation: selectable captions can hide a scanned table from the current warning, and a user should inspect the source rather than assume the page is fully digital. The mixed page was not included in the quantitative scores.

## Reproduction

Use the tested Python 3.13 environment and dependencies described in the README. From the repository root:

```bash
.venv313/bin/python -m evaluation.phase06
TESSDATA_PREFIX="$PWD/tmp/tessdata" .venv313/bin/python -m pytest -q -rs
```

The evaluator checks the committed PDF and extractor hashes before writing only `reports/phase06-results.json`. The saved PDFs are the evaluation inputs; `generate.py` and the HTML sources document authorship. Regenerating PDFs with another LibreOffice version, host fonts or PDF metadata can change bytes and layout and will not satisfy the frozen hashes. Do not regenerate the manifest or tune methods against these results. To re-render a separate, non-scored copy with LibreOffice available on `PATH`:

```bash
cp -R fixtures/phase06 /private/tmp/phase06-render
.venv313/bin/python /private/tmp/phase06-render/generate.py
```

The committed PDFs, rather than that re-rendered copy, are the scored inputs. The source pages share a table structure, rendering stack and font; six correlated synthetic pages provide a narrow stress test, not a population sample or independent real-world validation.
