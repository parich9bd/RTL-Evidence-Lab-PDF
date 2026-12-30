# TWO-PAGE AI-REVIEWED EXPLORATORY PILOT

This is not a human-audited benchmark and does not support real-world generalisation. The one-shot run used only the two pages in the AI-reviewed Phase 08.1 freeze. The unchanged Phase 07.4 logistic parameters and geometry baseline used thresholds 0.05 and 0.75 respectively; neither model was trained or tuned. Both pages' predictions were complete before annotations were parsed. The annotation files remained immutable. The hash-verified input and code manifest was written before observation, followed by the exclusive execution marker; an interrupted run must not be retried as a first run. Source PDFs are not included in these artefacts. The manifest records the inputs, software versions and hashes. The marker binds it to the run.

## Results

The fixed [Phase 08.2b protocol](phase082-scoring.md) compares a candidate's physical rectangle with the independently annotated **whole leaf-header region**. It requires the candidate to cover at least half the leaf region as well as vice versa. A smaller text rectangle may be a correct transcription of a header yet fail physical matching. No rule was changed after results were observed. Precision is undefined when there are no assignments counted as association FP or TP. F1 uses `2 TP / (2 TP + FP + FN)`.

| Page | Method | TP | FP | FN | Precision | Recall | F1 | Assignments / observed tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Persian | Logistic | 0 | 15 | 20 | 0 | 0 | 0 | 15 / 24 |
| Persian | Baseline | 0 | 7 | 20 | 0 | 0 | 0 | 7 / 24 |
| CDC | Logistic | 0 | 13 | 62 | 0 | 0 | 0 | 14 / 23 |
| CDC | Baseline | 0 | 0 | 62 | undefined | 0 | 0 | 0 / 23 |
| **Both** | **Logistic** | **0** | **28** | **82** | **0** | **0** | **0** | **29 / 47** |
| **Both** | **Baseline** | **0** | **7** | **82** | **0** | **0** | **0** | **7 / 47** |

The CDC logistic total includes one assigned label fragment, which is deliberately excluded from association FP. Non-table assignments counted as FP: logistic Persian 2 and CDC 1; baseline 0 on both. Of the two CDC label fragments, one matched and one was missing. The matched fragment was assigned by logistic and abstained on by baseline. Fragments are not positive numeric-header pairs.

| Page | Annotated spans | Table cells | Non-table | Label fragments | Matched annotations | Unmatched predictions | Ambiguous / invalid predictions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Persian | 43 | 20 | 23 | 0 | 13 (30.2%) | 11 | 0 / 0 |
| CDC | 68 | 62 | 4 | 2 | 17 (25.0%) | 6 | 0 / 0 |
| Both | 111 | 82 | 27 | 2 | 30 (27.0%) | 17 | 0 / 0 |

No prediction was categorised split/merged by the fixed matcher. Every observed table cell lacked a candidate that qualified as its correct physical leaf: 11 of 11 matched table tokens on Persian and 14 of 14 on CDC. The overall candidate recall is **0 / 82** annotated table cells; conditional on a uniquely matched observation it is **0 / 25**. The remaining 9 Persian and 48 CDC table annotations had no uniquely matched observation. These missing-observation counts include any unresolved token match; they do not prove the extractor generated no overlapping text. Since no correct physical candidate was available, there are no measurable ranking errors or abstentions *with a correct candidate* under this rule. This does not imply the models would rank correctly under a different header rule.

The observer accepts only extracted words for which `text.isdecimal()` is true. It therefore does not emit a complete token containing decimal points, commas, slashes or hyphens; it may omit or split such text according to PDF word extraction. The matcher normalises Unicode decimal digits but preserves separators exactly. Missing or unmatched observations also reflect geometry and extraction differences; they must not all be attributed to separators.

## Concrete evidence

All coordinates below are bottom-left PDF points. Full token, candidate, score and match records are in `experiments/phase082/predictions.json` and `report.json`; prediction and annotation indices connect the files.

- CDC annotation `n004`, token `150`, region `[458.25, 659.119, 470.76, 667.619]`, matched the extracted token `[459.25, 660.1185, 469.7605, 666.6185]`. Its physical Case Count header region is `[361.5, 696, 472.5, 708]`. The text candidate `Case Count` has region `[400.06, 699.4485, 434.2045, 705.9485]`: it is too small to cover half the physical header, so it is not an eligible physical match. Logistic selected `[387.756, 719.492, 525.804, 727.492]` instead. Baseline abstained. This example separates physical-region failure from transcription.
- Persian annotation `n004`, token `٤٤٩`, region `[361.333344, 709, 378.333344, 722.666687]`, matched extracted `[361.92, 706.548, 376.0944, 717.588]`. Its expected count-header region is `[341.5, 725.5, 397, 752.5]`; the extracted two-word header rectangle `[348.48, 728.84976, 389.49744, 739.88976]` fails the fixed whole-region coverage test. Logistic selected a title-region candidate `[366.48, 752.31924, 484.07172, 762.27924]`.
- CDC non-table token `2023`, annotation `n003`, region `[526.996, 718.492, 546.244, 728.492]`, was assigned by logistic to the title candidate `United States: Annual Tables`, region `[376.851, 749.9945, 518.2545, 760.4945]`. This is a non-table FP.

## Reproduction and follow-up

`python -m experiments.phase082.run` is intentionally one-shot: it refuses to run if the freeze or marker exists. The committed prediction and scoring files are the record of this run, not an invitation to rerun inference. The focused synthetic runner, observer and scorer tests passed (27); the full suite passed (123 passed, 1 skipped). The skipped test required Tesseract `fas` and `eng` language data, which were unavailable; one Starlette deprecation warning was also reported.

A sensible next step is a separate, pre-registered review of annotation geometry, extraction coverage and physical-header matching, including human review of the two pages. Any revised matching protocol or expanded evaluation must be specified and frozen separately; these results must remain unchanged.
