# Phase 07.3: controlled header-ranking experiment

This experiment is synthetic-only research. It does not change the MVP, train on held-out families, or score them. It consumes only train and validation references from the Phase 07.2 aggregate manifest: 27 train PDFs / 303 numeric annotations / 9 families and 12 validation PDFs / 132 annotations / 4 families. `load_split` rejects all other split names before reading a manifest. The aggregate contains held-out references, but the experiment does not open their manifests, PDFs or labels. Regression tests guard those file accesses. Existing corpus files and reports remain frozen.

## Method

PDF text and geometry are read by pdfplumber. Numeric words are considered independently. Header candidates are contiguous sequences of up to five alphabetic words on one visual line within the script's fixed horizontal and vertical search windows above the token. These are observable text and coordinates, with no supplied table boundaries or truth boxes. The numerical features in `feature-schema.json` capture normalised positions, alignment, word count, nearby numeric row/column support and intervening text. They contain no document/family IDs, renderer identity, target labels, header text identity or authored boxes. Candidate discovery precedes matching to annotations.

After discovery, supervision matches exact Unicode numeric values and their physical PDF boxes to authored numeric annotations, then matches candidate header boxes to the annotated physical header box within 0.02 points. A matching box identifies the authored header, including Persian headers whose PDF text may use visual presentation forms. Hence the reported pair metric measures exact numeric value and physical header identity, not a separate test of Unicode-normalised header transcription. Missing numeric tokens and missing correct header candidates remain false negatives and are listed separately in the report. One numeric token yields at most one pair. A score below the selected threshold, or no candidates, selects the explicit no-header option.

The geometry baseline uses the fixed formula in `run.py`. Logistic regression uses standardisation and L2 regularisation; the small decision tree uses balanced class weights and at most 4, 8 or 16 leaves. Hyperparameters are chosen with three-fold family-grouped CV on training families only, using pair F1 at a fixed 0.5 threshold. Each scaler is fitted within its training fold. Both chosen models are then fitted on all train families. For each of the baseline and learned models, thresholds from 0.05 to 0.95 in increments of 0.05 are selected on validation by F1, then precision, then the lower threshold. The final model is selected on validation F1, then precision, with baseline/logistic/tree order as the last tie-break. Fixed random seed, CV results, fitted parameters, thresholds, input hashes, package versions and the executable feature schema are saved in `experiments/phase073/`.

Precision is TP/(TP+FP) and recall is TP/(TP+FN), over exact numeric-header pairs. An incorrect assignment counts as both an FP and an FN; an abstention on a table token counts as an FN. Coverage is assigned numeric tokens divided by all annotated or observed numeric tokens, including non-table tokens. Non-table false positives count annotated non-table tokens incorrectly assigned any header. Per-family and renderer results and examples are in `report.json`; they are descriptive validation results, not independent test estimates.

## Results

Candidate recall was **270/270 (100%)** on train and **117/117 (100%)** on validation; there were no missing numeric tokens or missing correct candidates in either split. Candidate recall does not mean the ranker chose the right candidate.

| Validation model | Threshold | TP | FP | FN | Precision | Recall | F1 | Coverage | Non-table FP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Geometry baseline | 0.75 | 18 | 69 | 99 | 20.7% | 15.4% | 17.6% | 65.9% | 0 |
| Logistic regression | 0.05 | 111 | 0 | 6 | 100% | 94.9% | 97.4% | 84.1% | 0 |
| Decision tree | 0.05 | 78 | 15 | 39 | 83.9% | 66.7% | 74.3% | 70.5% | 0 |

Logistic regression was selected (C=1). Validation results by family and renderer for that model:

| Group | TP | FP | FN | F1 | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| birch | 18 | 0 | 0 | 100% | 85.7% |
| coral | 24 | 0 | 6 | 88.9% | 72.7% |
| lo-dune | 45 | 0 | 0 | 100% | 93.8% |
| saffron | 24 | 0 | 0 | 100% | 80.0% |
| ReportLab | 66 | 0 | 6 | 95.7% | 78.6% |
| LibreOffice Draw | 45 | 0 | 0 | 100% | 93.8% |

For example, the model abstained on `coral-1` values `۱۱` and `۲۲` under `تعداد` despite the correct candidate being available. These errors recur across the family's three variants. The selected threshold is at the lower edge of the tested grid, and the same small validation set was used to tune thresholds, compare models and report results, so these numbers are optimistic and sensitive to the search. Families have only three near-template variants each; zero non-table false positives on this small synthetic sample is not a real-world guarantee. Phase 07.2 has no Persian-script headers and uses Draw shapes rather than Writer or Calc tables. Neither corpus establishes performance on real documents, scans, unseen renderers, complex scripts or ambiguous cases.

## Reproduction

Use the locked environment in `requirements-phase07-lock.txt`; scikit-learn must be 1.7.2. The command overwrites only Phase 07.3 experiment outputs and refuses other corpus splits. The output is deterministic in the locked environment and checked byte-for-byte by the tests.

```sh
.venv313/bin/python experiments/phase073/run.py
.venv313/bin/python -m pytest -q tests/test_phase073.py
TESSDATA_PREFIX="$PWD/tmp/tessdata" .venv313/bin/python -m pytest -q -rs
```
