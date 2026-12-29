# Phase 06.1: Experimental table discovery and mixed-page handling

## Freeze and scope

`geometry_v3` is a separate experimental candidate; `src/extract.py` is unchanged and the workspace continues to use `geometry_v2`. The candidate searches for repeated numeric rows and aligned tracks, takes a nearby preceding text row as the header, spatially decodes RTL glyphs including presentation forms, and abstains for ties or multiple labels. It preserves value strings. Its thresholds are geometric heuristics, not confidence estimates; it does not use benchmark labels or page-specific coordinates.

The Phase 06 six-page corpus was development data. After evaluating it, commit `0f1ce22` froze v3 at SHA-256 `7a823eaac8ed3116b23116a264c50e6e800a89ca5c5dc8d09942fb6d0eed3f0f` before the fresh corpus was authored. The fresh source documents and manifest were committed in `600fb8e` before evaluation. No candidate tuning was performed after the fresh comparison.

The fresh four-page synthetic corpus was separately authored as ODF XML rather than the Phase 06 HTML, and rendered with LibreOffice Writer. It varies table width, 3–5 columns, 2–4 data rows, left/centre/right alignment and ruled/borderless tables; it includes Persian/English labels, repeated equal numbers and leading-zero identifiers. It was created by the same experimenter using the same LibreOffice stack and DejaVu Sans font, not by an independent team. These small, related synthetic corpora do not establish real-world reliability. No statistical significance claim is made.

## Comparison

The Phase 06 physical-region scoring protocol is unchanged: exact Unicode numeric strings and header–value pairs divided by expected regions; coverage is matched non-abstained predictions divided by expected regions, regardless of correctness. Abstentions are counted over all emitted tokens; missing and extra are unmatched expected regions and predictions. Numeric exact counts include abstentions. Thus coverage is not accuracy and a wrong assignment can count as covered. No digit normalisation or stripping zeros is applied.

| Dataset | Method | Numeric exact | Pairs | Coverage | Abstentions / emitted | Missing | Extra |
|---|---|---:|---:|---:|---:|---:|---:|
| Development | baseline | 72/72 | 0/72 | 0/72 | 138/138 | 0 | 66 |
| Development | v2 | 72/72 | 0/72 | 0/72 | 138/138 | 0 | 66 |
| Development | v3 | 72/72 | 63/72 | 63/72 | 9/72 | 0 | 0 |
| Fresh | baseline | 47/47 | 0/47 | 24/47 | 46/106 | 0 | 59 |
| Fresh | v2 | 47/47 | 0/47 | 13/47 | 89/106 | 0 | 59 |
| Fresh | v3 | 47/47 | 47/47 | 47/47 | 0/47 | 0 | 0 |

Fresh per-document pair counts for baseline / v2 / v3 were: clinic-stock **0/0/9** of 9; market-order **0/0/16** of 16; depot-close **0/0/10** of 10; and supply-receipt **0/0/12** of 12. The paired v3 minus v2 pair-count differences were +9, +16, +10 and +12 respectively. Numeric exact differences were zero for all four documents. Per-document counts, all failures and paired differences for all metrics are in the JSON reports.

A development failure remains: on `invoice-north.pdf`, v3 finds the exact `00012` but abstains rather than assigning its `کد` header; the same occurs for that column's other rows. A fresh-corpus legacy failure shows why assignment status must not be interpreted as correctness: v2 assigns `receipt` to the `00450` value whose authored header is `شماره`. V3's perfect result on these four synthetic pages does not test merged headers, multiline values, sparse rows, several tables, complex graphics, numeric metadata or real-world PDFs. It can select the wrong repeated structure, omit unsupported cells, or associate a nearby but unrelated header. Header ties are emitted as abstentions, but numeric tokens that cannot be associated with a unique track are currently omitted rather than emitted as explicit abstentions; they count as missing under this protocol. The MVP should not be switched on this evidence.

## Mixed pages and exports

The Phase 06 mixed-page finding was made against the then-current API and remains preserved in its frozen report. The API now classifies a page with selectable characters and any detected PDF image as `mixed`; pages with detected images but no characters are `scanned`. Both are visibly marked for human review, receive no extracted cells and are excluded by the existing reviewed JSON/CSV gate. A logo can trigger this conservative classification. Conversely, PDF image detection cannot prove a page is entirely digital: vectorised scans, unsupported image encodings or other representations may evade it. Manual inspection remains necessary; this is not a guarantee of safe document classification. The old standalone Python viewer is unchanged and retains its prior heuristic.

## Reproduction

Use the Python 3.13 environment in the README, from the repository root:

```bash
.venv313/bin/python -m evaluation.phase061 fixtures/phase06/manifest.json reports/phase061-development.json --v3-sha256 7a823eaac8ed3116b23116a264c50e6e800a89ca5c5dc8d09942fb6d0eed3f0f
.venv313/bin/python -m evaluation.phase061 fixtures/phase061/manifest.json reports/phase061-heldout.json --v3-sha256 7a823eaac8ed3116b23116a264c50e6e800a89ca5c5dc8d09942fb6d0eed3f0f
TESSDATA_PREFIX="$PWD/tmp/tessdata" .venv313/bin/python -m pytest -q -rs
cd frontend
npm run lint && npm run typecheck
NEXT_DIST_DIR=.next-build npm run build
PLAYWRIGHT_CHROME=1 npm run test:e2e
```

The evaluator checks PDF and legacy extractor hashes; the fresh manifest and command also check the candidate hash. The fresh corpus's ODF sources and generator are committed for inspection; re-rendering with a different LibreOffice version or fonts can change the PDFs and invalidate their frozen hashes. The committed PDFs, not regenerated ones, are the evaluation inputs.
