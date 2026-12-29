# Phase 07.4: locked held-out evaluation

This is one synthetic held-out evaluation of the Phase 07.3 selection from commit `c93feb1`, not an estimate of real-world performance. Before opening the held-out manifests, labels or PDFs, `experiments/phase074/freeze.json` recorded the Phase 07.3 code, schema, fitted scaler and coefficients, logistic threshold 0.05, baseline formula and threshold 0.75, aggregate and environment lock hashes. Its SHA-256 is `bc37eb5f7e9e30ec66a92b7054584938a95188b3d102fff18d027cdf33ed03c3`. The aggregate hash was checked against the Phase 07.3 report before that freeze. The evaluation then verified each held-out manifest against the frozen aggregate and each PDF against both the aggregate and manifest. The entry point uses the unchanged Phase 07.3 observation, candidate rules, baseline and physical-box scoring; logistic probabilities are computed from the frozen parameters, without fitting or tuning. The exclusive `evaluation-started.json` marker prevents a second run, including after an interrupted run.

The 15 PDFs comprise five families, 183 annotated numbers, 162 table pairs and 21 non-table numbers. There were no missing numeric tokens or correct header candidates: candidate recall was 162/162. All annotations were observed. Coverage is assigned numbers divided by annotated or observed numbers. Pair precision is TP/(TP+FP), recall is TP/(TP+FN); a wrong table assignment contributes both FP and FN. The predictions file contains all observations and error cases, including identities, truth, selected header and score. Exact pairing means the numeric value and physical header box match; it does not establish correct header transcription.

| Model | TP | FP | FN | Precision | Recall | F1 | Coverage | Non-table FP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic | 162 | 6 | 0 | 96.43% | 100% | 98.18% | 168/183 (91.80%) | 6 |
| Baseline | 42 | 102 | 120 | 29.17% | 25.93% | 27.45% | 144/183 (78.69%) | 3 |

| Family | Logistic TP / FP / FN | Logistic F1 | Logistic coverage | Baseline TP / FP / FN | Baseline F1 | Baseline coverage |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| indigo | 36 / 0 / 0 | 100% | 85.71% | 27 / 9 / 9 | 75% | 85.71% |
| lo-ember | 33 / 3 / 0 | 95.65% | 100% | 9 / 24 / 24 | 27.27% | 91.67% |
| lo-fjord | 33 / 3 / 0 | 95.65% | 100% | 0 / 18 / 33 | 0% | 50% |
| topaz | 33 / 0 / 0 | 100% | 84.62% | 6 / 24 / 27 | 19.05% | 76.92% |
| willow | 27 / 0 / 0 | 100% | 90% | 0 / 27 / 27 | 0% | 90% |

| Renderer | Logistic TP / FP / FN | Logistic F1 | Logistic coverage | Baseline TP / FP / FN | Baseline F1 | Baseline coverage |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| ReportLab | 96 / 0 / 0 | 100% | 86.49% | 33 / 60 / 63 | 34.92% | 83.78% |
| LibreOffice Draw | 66 / 6 / 0 | 95.65% | 100% | 9 / 42 / 57 | 15.38% | 70.83% |

Logistic confusion: 162 correct table assignments, zero wrong table assignments, zero table abstentions, six non-table assignments and 15 correct non-table abstentions. The six errors are `401`, `402`, `403` in lo-ember and `501`, `502`, `503` in lo-fjord, all assigned to `Reference`. Baseline confusion: 42 correct table assignments, 99 wrong table assignments, 21 table abstentions, three non-table assignments and 18 correct non-table abstentions. For instance, baseline selects `First` instead of `First quarter` in willow. Neither model had missing-token or missing-candidate cases. Missing candidates are categorised separately from ranking errors in the saved predictions; a missing candidate can also lead to a selected wrong pair, which the TP/FP/FN counts still capture.

Header identity is assessed by authored physical boxes, not Unicode text equality. Extracted Persian headers can contain visual presentation forms and ordering differences; these results do not measure their transcription, normalisation or reading order. These families contain near-template variants, are synthetic and use only two renderers; the sample is small, and non-table errors cluster by family. No held-out result was used to retrain, tune, alter candidate rules, or integrate the model into the MVP.

`report.json` contains exact per-family and per-renderer metrics, candidate recall and input provenance; `predictions.json` contains the complete error cases. The entry point is deliberately one-shot and is retained for audit rather than rerunning against this split. Regression tests use saved predictions and synthetic inputs, without reopening held-out PDFs. Run the suite with `TESSDATA_PREFIX="$PWD/tmp/tessdata" .venv313/bin/python -m pytest -q -rs`, with local socket access available.
