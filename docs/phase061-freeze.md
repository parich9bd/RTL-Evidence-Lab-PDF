# Phase 06.1 candidate freeze

Frozen before authoring or evaluating the Phase 06.1 fresh corpus: `src/geometry_v3.py` SHA-256 `7a823eaac8ed3116b23116a264c50e6e800a89ca5c5dc8d09942fb6d0eed3f0f`.

The candidate discovers repeated rows with numeric tokens, uses horizontal tracks to identify columns, chooses a nearby preceding text row as the header, and abstains when a header-to-track association is tied or non-unique. It preserves value strings. Header decoding orders RTL glyphs spatially and normalises presentation forms. This is a fixed heuristic, not learned from ground-truth labels; it is limited to one selected table, repeated numerical rows and simple one-token headers. Image-bearing pages are excluded from this candidate.

Phase 06 is development evidence, not held out. The pre-freeze development report gives v3 72/72 exact values, 63/72 exact pairs, 63/72 coverage, 9/72 abstentions, zero missing and zero extras. Both legacy methods give 0/72 pairs and 0/72 coverage, 138 abstentions and 66 extras. The thresholds and method are frozen for the fresh evaluation. The MVP continues to use geometry_v2. No code change will be made based on fresh results in this evaluation.
