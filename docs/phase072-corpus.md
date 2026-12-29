# Phase 07.2: LibreOffice renderer diversity

Phase 07.2 adds six independently specified synthetic ODF Draw layout families, with three PDFs per family. The layouts use positioned Draw text frames and graphic cells/rules to make tables; they are not Writer table objects. They include sparse cells, multi-word headers, multiple tables, Persian and Latin digits, leading zeros and a non-table numeric reference on every page. All text is synthetic. Each family's documents share a layout and most values; they are not independent layouts.

| Split | New families | New PDFs | New numeric tokens | Combined families | Combined PDFs | Combined tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | 3 | 9 | 123 | 9 | 27 | 303 |
| Validation | 1 | 3 | 48 | 4 | 12 | 132 |
| Held-out | 2 | 6 | 72 | 5 | 15 | 183 |
| Total | 6 | 18 | 243 | 18 | 54 | 618 |

The new split manifests, PDF and ODF hashes, per-family counts and aggregate references are in `fixtures/phase072/`. `aggregate.json` pins the existing Phase 07.1 manifests and PDFs as well as the new ones. `phase071-files.json` records every file in the frozen Phase 07.1 directory; tests compare the complete file set and bytes against that inventory. The original corpus was not regenerated or modified.

## Authorship and verification

`source/layouts.json` defines the content, frame positions, rows, columns and header-to-cell relationships before export. `generate.py` writes one ODG per document and exports it with LibreOffice Draw. It then locates the characters inside each authored frame and records their measured PDF text boxes; **the precise boxes are measured from PDF text geometry**, not independently authored pixel outlines. Labels and header assignments come from the source column and row, never from a model or the application extractor. Boxes use PDF points and a bottom-left origin; page indices start at zero. PDF character boxes are typographic bounds, not glyph ink outlines. Empty `exceptions` arrays mean no ambiguous cases were intentionally included.

Tests independently read each ODF's frame text and positions, compare every frame's contents and boxes against the PDF, check every numeric character and word has a label, verify the assigned source header, and check rasterised ink inside each numeric box. They also verify document and family disjointness, source/PDF hashes, aggregate links, counts, font source hashes and the Phase 07.1 byte inventory. This is automated geometry and raster verification, not human inspection of every page or proof of generalisation.

## Renderer and fonts

The new documents were exported with **LibreOfficeDev 26.8.0.0.alpha0**, build `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5`, using `draw_pdf_Export` on macOS arm64. The exact environment and font-file hashes are recorded in `provenance.json`. Phase 07.1 was generated with ReportLab 5.2.0 in the original environment. The ODF styles request DejaVu Sans and Liberation Sans; the PDFs record the actual embedded font names per document. LibreOffice used DejaVu Sans for Persian digits where Liberation Sans lacked glyphs. The matching LibreOffice-bundled font source files are preserved as `fixtures/phase06/fonts/DejaVuSans.ttf` and `fixtures/phase072/fonts/LiberationSans-Regular.ttf`, with their respective licences beside them. Matching family names and bundled font hashes document the available sources; they do not prove which font file LibreOffice selected on every host.

The layouts do not include Persian-script headers, real-world documents, Writer or Calc export paths, scans, or deliberately ambiguous cases. LibreOffice's PDF output and ODG ZIP metadata may vary by version, fonts and environment; regeneration is therefore a new freeze, not a byte-for-byte reproduction guarantee. Keep the existing manifests and PDFs unchanged once training has begun.

## Commands

The existing Python 3.13 environment installs dependencies from `requirements-phase07-lock.txt`. LibreOffice must be available as `soffice`. The generator refuses to overwrite the frozen documents unless `--replace` is supplied; use that option only when deliberately creating a new dataset freeze, since it replaces PDFs, annotations and hashes. A single-family pilot can be made in a clean copy with `--family lo-amber`.

```sh
.venv313/bin/python -m pytest -q tests/test_phase071.py tests/test_phase072.py
.venv313/bin/python -m pytest -q
# Only in a clean copy or when deliberately creating a new freeze:
.venv313/bin/python fixtures/phase072/generate.py
```

No model training or held-out scoring is part of this phase.
