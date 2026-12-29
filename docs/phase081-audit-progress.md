# Phase 08.1: two-page audit progress

This is a partial audit, **not a frozen pilot or benchmark**. Two individual spans have been visually checked; the remaining draft spans, page coverage, and a second independent header-identity check have not. No inference or tuning was performed. These observations must not be used as complete page-level ground truth.

## Sources and rights

- Rezaeian et al., “Citation Analysis of post-graduate students' theses of Medical School of Ahvaz Jundishapur University of Medical Sciences in 1999–2011”, *Jentashapir Journal of Cellular and Molecular Biology* 3(2), 2012, pp. 361–371, PDF page 7 (printed page 367). [Publisher record and CC BY-NC 4.0 licence](https://brieflands.com/journals/jjcmb/articles/76899); [source PDF](https://brieflands.com/journals/jjcmb/articles/76899.pdf). SHA-256: `12cf5219473f9cf1f7425fb1f620872a826b0d62c32b599e9f28e633a02424b1`. The licence requires attribution and limits reuse to non-commercial purposes.
- CDC NNDSS, “Table 1. Annual Reported Cases of Notifiable Diseases and Rates per 100,000, United States, Excluding U.S. Territories and Non-U.S. Residents, 2023”, PDF page 1. [CDC record, marked public domain](https://stacks.cdc.gov/view/cdc/251097); [source PDF](https://stacks.cdc.gov/view/cdc/251097/cdc_251097_DS1.pdf). SHA-256: `12ea35fc4fe1b7c228d6b13c5ef9c9f2e689d44adf4c1f1056a072268f61dd16`.

## Two isolated observations

The pages were rendered using PDFium at 288 dpi. Both pages have zero rotation and crop boxes equal to their media boxes. For these two observations, a small crop was visually inspected, and the bounding rectangle of pixels darker than 250/255 within that crop was measured. Pixel boxes are left/top inclusive and right/bottom exclusive; PDF boxes are bottom-left origin, converted at 4 pixels per point. These are threshold-dependent **raster ink bounds**, not exact vector outline bounds. The crops were selected separately from the extractor's character boxes; they contain the digits and exclude the table rules. The visual representation describes glyph shapes, not a way to infer the encoded Unicode code points.

| Page and span | Encoded Unicode from draft | Visually observed representation | Digit-normalised | Pixel ink bounds | PDF ink bounds (pt) | Header observed |
| --- | --- | --- | --- | --- | --- | --- |
| Persian, first count | `٤٤٩` (U+0664 U+0664 U+0669) | Persian-shaped `۴۴۹` | `449` | `[1451, 487, 1503, 514]` | `[362.75, 713.5, 375.75, 720.25]` | `تعداد استناد` |
| CDC, first case count | `150` (U+0031 U+0035 U+0030) | `150` | `150` | `[1839, 502, 1879, 522]` | `[459.75, 661.5, 469.75, 666.5]` | `Case Count` |

The original drafts contain 43 and 68 proposed numeric spans respectively; these are extractor-derived draft counts, not independently established coverage. All other spans remain unresolved for this audit. In particular, the Persian draft's three-point enlargement has not been validated and must not be treated as an ink box. The two CDC numeric fragments in the COVID-19 row label require an explicit classification policy; they are not numeric data cells. Neither the two observations above nor the existing draft checks establish that all numbers, glyph bounds, or header associations on either page have been reviewed.
