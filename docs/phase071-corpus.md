# Phase 07.1 synthetic corpus

`fixtures/phase071/source/layouts.json` is the authored source of 12 distinct family layouts. Each has three documents. Frozen manifests contain PDF SHA-256 hashes, dimensions, authored headers and one label for each numeric token. Coordinates are PDF points, with origin at bottom left, and represent the font text box, not the ink outline. Page indices start at zero. Labels preserve exact Unicode, including Persian digits and leading zeros. `null` table/header fields denote non-table metadata. Each document's `exceptions` array records ambiguous or unsupported cases; it is empty because this corpus deliberately excludes such cases rather than assigning uncertain labels. Group headings spanning columns are provided for context; the leaf header labels each numeric cell.

The split is by complete family: train 6 families / 18 documents / 180 tokens, validation 3 / 9 / 84, held-out 3 / 9 / 111. Per-family counts are in `counts.json`. These are frozen dataset artefacts; do not regenerate or revise them after training has begun without a new dataset version and new split freeze. No training or held-out model evaluation is performed in this phase.

Generation uses ReportLab's deterministic PDF mode and coordinates directly from authored drawing instructions and font metrics, not predictions. Tests compare all numeric PDF words and header text against source-derived labels, verify page bounds and hashes, render every page using PDFium and check ink within each token box. PDF text geometry and raster checks verify coordinates independently of the generator, but do not constitute human review of every rendered page or establish semantic validity for real documents.

Reproduce with the locked Python environment:

```sh
.venv313/bin/python fixtures/phase071/generate.py --family orchid  # optional pilot; writes pilot.json
.venv313/bin/python fixtures/phase071/generate.py
.venv313/bin/python -m pytest -q tests/test_phase071.py
.venv313/bin/python -m pytest -q
```

All content is synthetic. The source and generator are in `fixtures/phase071`; the bundled Vazirmatn font is licensed under `fixtures/fonts/OFL.txt` and DejaVu Sans under `fixtures/phase06/fonts/LICENSE.txt`. Dependencies are pinned by `requirements-phase07-lock.txt` (which includes the web lock). PDFs were generated using ReportLab; LibreOffice rendering is not represented, so renderer diversity remains an open limitation. Other limitations include small, clean, digitally generated tables, constrained vocabulary, limited fonts, no scanned pages, and no ambiguous examples. Documents within a family share a template and most values; they are not independent layouts. The corpus should not be treated as representative of production or used to claim generalisation to real PDFs.
