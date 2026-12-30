# Phase 08.4a synthetic stress corpus

This is a new, source-authored synthetic stress test, not a human-reviewed real-world benchmark. It was generated after the character extractor and [protocol](phase084a-protocol.md) were fixed. Neither extractor nor either classifier has been run on the frozen corpus, and no Phase 08.2 or Phase 08.3 artefact was changed.

The freeze contains eight single-page PDFs: four rendered with ReportLab and four with LibreOffice Draw; four pages use Persian/Arabic-script digit examples and four English/Latin digit examples. Layout positions vary. The **48 authored numeric spans** comprise 32 table cells, eight non-table numbers and eight digits embedded in row labels. They include leading zeroes, decimal/grouping marks and slash-separated values. Source layouts record exact text, page, character-containing regions, token-containing regions and row/column and physical header-cell identities. Header text occupies a small part of each wide cell.

Ground truth comes from authoring instructions and font advances or explicitly positioned character frames, not extraction. The LibreOffice pages deliberately use separate, overlapping containing frames per character; those frames are not glyph-ink outlines and may produce fragmented extraction. Direction and glyph order, particularly in Persian, remain experimental and require explicit ambiguity handling. This corpus does not establish real-world performance or visual completeness.

The manifest pins PDF and source bytes, the authored layout, the protocol, the relevant extractor and geometry code, the synthetic extractor tests, generator and font. Run the preflight without text extraction using:

```sh
.venv313/bin/python -m experiments.phase084.preflight
```

Preflight verifies the pinned manifest, hashes, page count and dimensions, region bounds, character reconstruction and class counts. It does not evaluate token extraction, validate glyph rendering, score candidates or run models. Phase 08.4b should pre-register its extraction-coverage and candidate-availability comparison, use this unchanged freeze, and report ambiguity and fragmentation rather than silently repairing them.
