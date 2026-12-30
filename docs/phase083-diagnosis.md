# Phase 08.3 post-hoc exploratory diagnosis

This inventory is a post-hoc inspection of the same two AI-reviewed pilot pages and their saved predictions. It is not a fresh evaluation, a human-audited benchmark or a claim of improved accuracy. Neither model was run again; Phase 08.2 artefacts, scores, annotations and thresholds are unchanged. The new rules were written down in [phase083-protocol.md](phase083-protocol.md) before raw extracted words were inspected. The machine-readable [inventory](../experiments/phase083/inventory.json) has one record per table cell, with page-local annotation ID, row, column, source region, matching words and candidate evidence. Source and annotation hashes were verified before reading raw words from the two authorised pages.

## Numeric observations

| Diagnosis | Persian cells | CDC cells | Total |
| --- | ---: | ---: | ---: |
| Uniquely matched in Phase 08.2 | 11 | 14 | 25 |
| Matching separator-containing raw word excluded by `isdecimal()` | 0 | 42 | 42 |
| Matching decimal-only word, but region match failed | 9 | 6 | 15 |
| Embedded/fragmented, ambiguous or no overlapping matching raw word | 0 | 0 | 0 |
| **Total table cells** | **20** | **62** | **82** |

These categories describe the observed evidence, not the success of the new extractor. For example, CDC `n005` is annotated as `0.04` at `[567.9, 659.119, 581.821, 667.619]`; pdfplumber extracted the word `0.04` at `[568.9, 660.1185, 580.821, 666.6185]`. The old observer rejects that word because `0.04`.isdecimal() is false. The experimental scanner preserves the original `0.04`; this diagnosis does not establish a new match or accuracy result.

For Persian `n003`, annotated `١` at `[213.666672, 709, 221.333344, 722.666687]`, the raw decimal word `١` occupies `[214.32, 706.548, 219.0672, 717.588]`. The intersection covers roughly **38.9% of the annotated box**, below the frozen 50% requirement. CDC `n006`, annotated `7` at `[465.25, 633.119, 470.753, 641.619]`, has an extracted word at `[466.25, 634.1185, 469.7535, 640.6185]`; its intersection covers roughly **48.7% of the annotated box**. These are geometry-rule failures; the evidence alone does not establish whether the extracted or annotated boundary is more accurate.

## Header candidates for the 25 matched table tokens

| Diagnostic outcome | Persian | CDC | Total |
| --- | ---: | ---: | ---: |
| Narrow candidate uniquely contained in correct cell but rejected by symmetric rule | 11 | 8 | 19 |
| No candidate in correct cell | 0 | 6 | 6 |
| Symmetric candidate or ambiguous overlapping cells | 0 | 0 | 0 |

The other 57 table cells have no uniquely matched legacy observation, so their candidate availability is **not assessed**. This denominator matters: these counts cannot be extrapolated to all 82 cells.

For CDC `n004` (`150`), the saved `Case Count` candidate `[400.06, 699.4485, 434.2045, 705.9485]` lies in the correct header cell `[361.5, 696, 472.5, 708]`. It satisfies the new candidate-containment diagnostic but is too small to cover half of the full cell, so it fails the original symmetric rule. The new rule does not establish transcription correctness, determine which candidate a model would select, or change any earlier score.

For the six CDC cells with no correct-cell candidate, the saved candidate list is empty. For `n036` (`174`), the number's upper PDF edge is `302.6185`; the extracted Case Count text's lower edge is approximately `699.4485`. Their vertical gap is about `396.83` points, exceeding the legacy half-page limit of `396` points. The other five cells are farther below that header. This is candidate-generation evidence, distinct from a narrow-header region mismatch. No model was rerun to establish it.

## Experimental components and next evaluation

[diagnostics.py](../experiments/phase083/diagnostics.py) provides `extract_numeric_tokens(words)` and `match_header_cell(candidate, cells)`. The scanner keeps Unicode digit forms, leading zeros and supported internal separators, returns numeric substrings even inside labels, and never joins across word boundaries. Returned geometry belongs to the entire source word; character-level geometry and quantitative/non-table classification remain unresolved. The header diagnostic requires an inclusive centre inside a unique leaf cell and at least 50% of the **candidate** area inside it; overlapping cells remain ambiguous. It does not replace the original symmetric token-region rule.

The next evaluation should pre-register the exact extractor, character geometry, matching rules and treatment of fragments on independently annotated, **unseen documents**. Freeze those documents, hashes, code and reporting denominators before observation; keep annotations out of the prediction path. Include independent human verification and report extraction coverage, candidate availability and association outcomes separately. Do not select thresholds or alter rules using these pilot outcomes.
