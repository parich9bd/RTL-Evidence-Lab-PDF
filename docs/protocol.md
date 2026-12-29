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
