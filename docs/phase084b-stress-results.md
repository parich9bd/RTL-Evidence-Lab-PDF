# Phase 08.4b locked synthetic stress-corpus results

This is a **synthetic stress test**, not a human-reviewed real-world benchmark or a classifier evaluation. The eight source-authored pages and 48 spans were frozen in Phase 08.4a before this one-shot run. The two unchanged extraction methods were observed on all pages before the source layout was loaded for scoring. No model was run or trained; no annotations, thresholds or previous results were changed. The execution freeze and exclusive marker are in `experiments/phase084/`; they bind the runner, inputs and protocol. A started or interrupted run must not be repeated as if it were the first.

## Exact text and region coverage

Matches require digit-normalised identity, the frozen symmetric region test and mutual uniqueness. The final column counts the subset retaining the exact original Unicode string; in this run every accepted match did so. “Missing” means no eligible token match under this rule; “ambiguous” includes unresolved partial/split competition. Counts are authored spans, not predictions.

| Method | Renderer | Spans | Matched | Missing | Ambiguous | Exact Unicode and region |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Legacy | ReportLab | 24 | 12 | 12 | 0 | 12 |
| Legacy | LibreOffice Draw | 24 | 0 | 12 | 12 | 0 |
| **Legacy** | **Both** | **48** | **12** | **24** | **12** | **12** |
| Character | ReportLab | 24 | 24 | 0 | 0 | 24 |
| Character | LibreOffice Draw | 24 | 0 | 12 | 12 | 0 |
| **Character** | **Both** | **48** | **24** | **12** | **12** | **24** |

| Method and renderer | Table data matched / total | Non-table matched / total | Label fragments matched / total |
| --- | ---: | ---: | ---: |
| Legacy, ReportLab | 4 / 16 | 4 / 4 | 4 / 4 |
| Legacy, LibreOffice | 0 / 16 | 0 / 4 | 0 / 4 |
| Character, ReportLab | 16 / 16 | 4 / 4 | 4 / 4 |
| Character, LibreOffice | 0 / 16 | 0 / 4 | 0 / 4 |
| **Legacy, both** | **4 / 32** | **4 / 8** | **4 / 8** |
| **Character, both** | **16 / 32** | **4 / 8** | **4 / 8** |

Prediction-level accounting is distinct from the table above. Legacy emitted 36 predictions: 12 matched, 12 unmatched, 12 split/merged, zero ambiguous and zero invalid. Character emitted 60: 24 matched, 12 unmatched, 24 split/merged, zero ambiguous and zero invalid. All 60 character predictions carried the unresolved word-boundary flag; none was flagged for ambiguous glyph order. A word boundary is a potential fragmentation warning, not proof of fragmentation; no fragments were joined. The 12 ambiguous authored spans in each method arise from partial-token competition, even though no prediction received the separate `ambiguous` status.

## Exact preservation and candidate availability

Categories overlap. Each numerator counts authored spans with a matched prediction that preserves the complete original Unicode string and region; denominators are authored spans in that category.

| Method / renderer | Leading zero | Non-ASCII digits | Internal separators |
| --- | ---: | ---: | ---: |
| Legacy / ReportLab | 4 / 8 | 6 / 12 | 0 / 12 |
| Legacy / LibreOffice | 0 / 8 | 0 / 12 | 0 / 12 |
| **Legacy / both** | **4 / 16** | **6 / 24** | **0 / 24** |
| Character / ReportLab | 8 / 8 | 12 / 12 | 12 / 12 |
| Character / LibreOffice | 0 / 8 | 0 / 12 | 0 / 12 |
| **Character / both** | **8 / 16** | **12 / 24** | **12 / 24** |

Correct physical leaf-header candidate availability, using the predeclared unique-cell containment rule, was **4 / 32** table spans for legacy and **16 / 32** for character. Conditional on a uniquely matched table token, it was **4 / 4** and **16 / 16**, respectively. All available cases were ReportLab; LibreOffice had zero matched table tokens, so its conditional denominator is zero. This is candidate availability, not header transcription or model accuracy.

## Evidence and limits

- On ReportLab page `stress01`, authored `s01-n2` is `۱۲٫۵`. The raw word is `۱۲٫۵` at display `[445, 194.45, 466.89, 206.45]`. The legacy observer omits it because the full word is not `isdecimal()`; the character extractor retains the exact string and its character union. The authored and observed regions satisfy the frozen numeric matcher.
- On LibreOffice page `stress05`, authored `s05-n2` is `۱۲٫۵`. The extracted words are `۱۲٫` and `۵`; the character extractor reports `۱۲` and `۵` separately and does not invent a join. The annotation is ambiguous under the fixed partial-token rule. This corpus deliberately draws characters in separate frames, so this is a stress case rather than a representative estimate of document frequency.
- On `stress05`, authored `s05-n1` is `۰۰۷` in containing region `[288, 596, 330, 614]`. Both methods observe the intact text in approximately `[295.09, 596.74, 319.53, 608.73]`, but its intersection covers less than half the authored region. It is missing under the symmetric rule. The broad, overlapping source-authored character frames are not ink bounds; this result cannot distinguish extractor error from the strict region contract.

Complete page words, character evidence, token rectangles and header candidates are in `experiments/phase084/observations.json`; per-span matches, classifications, candidate evidence and renderer totals are in `experiments/phase084/evaluation-report.json`. The source layout and PDFs remain immutable. The run deliberately did not address word joining, glyph ordering outside a word, or any app integration. A next step is a separately frozen study of fragmentation and ground-truth region definitions on independently authored, unseen documents; do not tune on this corpus.
