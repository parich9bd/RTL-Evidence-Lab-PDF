# Phase 08.1 AI-reviewed exploratory pilot freeze

This is a separately labelled, two-page exploratory pilot. The user authorised this limited freeze based on Clarkson's independent AI-assisted visual review and local coordinate checks, and explicitly stated that they did not perform a human annotation audit. It is not a human-reviewed benchmark, a claim of visual completeness, or evidence of real-world generalisation. The stricter audit in `docs/phase081-region-protocol.md` remains unfinished. No model inference, tuning or scoring has been performed or is authorised by this freeze.

## Frozen artefacts and provenance

The annotations are the existing corrected candidates, not regenerated annotations. Their SHA-256 hashes are:

| Artefact | SHA-256 |
| --- | --- |
| `fixtures/phase081/persian_rezaeian_2012_p7-candidate.json` | `a53065bfa14815d10fd0f4a2e81e85b4b530b6b7fdbd143db246fc4d51223498` |
| `fixtures/phase081/english_cdc_nndss_2023_p1-candidate.json` | `88b1a84e0506a0525301688ca238d3301bdb836b6c02f7e0c3e77d93ddc9312f` |
| `fixtures/phase081/persian-proposed-regions.csv` | `61491688c5fe4073803d49e1d0b968763788d0c3fc3ebea29edd9b2c4b4ce338` |
| `output/pdf/phase081-annotation-review-pack.pdf` | `52013b0a0a8a0300b6b1e64fd283460c07c546f96c5db64847a6d4d777e7e799` |

The review pack and candidate copies in `output/pdf/` are historical, preceding the Persian corrections; they are not the frozen annotation candidates. The source PDFs are identified by URL, page index and hash in the candidates and `docs/phase081-audit-progress.md`. The Persian source is CC BY-NC 4.0 with attribution required; the CDC record identifies its source as public domain. The local source PDFs are not included in this freeze.

## Validation and limitations

The candidates contain 43 Persian and 68 English spans, with unique IDs. Local checks verified source hashes, positive in-page token rectangles, no positive-area token overlaps, digit normalisation and containment within recorded cells. The English inventory comprises 62 table data cells, four non-table spans and two disease-label fragments; the Persian inventory comprises 20 table cells and 23 other spans. The two English label fragments are not numeric data or positive header associations.

Clarkson's supplied review reported a separate visual inventory and identified the original Persian token-region problem. The 43 corrected regions came from user-supplied pixel rectangles and were transformed and mechanically checked against the source, as described in `docs/phase081-independent-review.md`. The reviewer did not receive source PDF bytes or candidate JSON and did not verify their hashes or coordinates. The corrected overlay received AI-assisted follow-up, not the requested human confirmation. The checks do not prove complete glyph containment, visual coverage, correct geometry of all cells and headers, or an independent coordinate audit. Ambiguities around Persian punctuation and attached prose remain for human review. Review assertions and mechanical checks must not be represented as human verification.

The review and remaining work are documented in `docs/phase081-independent-review.md`; the original partial audit is retained as a historical record. The human-reviewed benchmark remains unfinished until the stricter protocol's coverage, coordinate and human confirmation work is completed.
