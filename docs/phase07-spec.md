# Phase 07.1: Dataset specification

## Goal
Train a future supervised model to associate numeric values with their correct table headers in Persian/English digital PDFs; include non-table numeric tokens as negative examples.

## Dataset
Create at least 12 distinctly authored layout families, 3 PDF documents per family, using LibreOffice and ReportLab where feasible. Include simple and complex tables, multiple tables per page, sparse rows, multi-word and merged headers, repeated equal numbers, leading zeros, Persian/Latin digits, numeric metadata and non-table pages. Use synthetic data only. Vary fonts and layout without duplicating templates across families.

## Ground truth
Annotate each physical numeric token with document ID, page index, exact Unicode value, bbox in PDF points, table ID or non-table label, and correct header ID/text/bbox or null. Label from authored source and independently verify coordinates against rendered PDFs, never use extractor predictions as truth. Record ambiguous/unsupported cases explicitly. Keep source files, generators, provenance and licences.

## Split
Assign whole layout families to train (6), validation (3), held-out (3); no document or family overlap. Freeze manifests and PDF SHA-256 hashes before training. Add tests for disjoint splits, hash integrity, label validity, coordinate bounds, exact strings, and negative examples. Save counts by split and family. Preserve previous fixtures, extractors and reports unchanged. No model training, no evaluation on held-out documents, no changes to MVP.

Run dataset tests and existing Python suite. Document commands, corpus size and synthetic-data limitations.
