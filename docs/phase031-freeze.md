# Phase 03.1 freeze

The development comparison used only Phase 03 development templates. The frozen candidate is `sparse` in `src/ocr31.py` with SHA-256 `75f12511f01983f12719f2c26736dcf3b756f1695d4108115b65c03a8c2fecfe`. It uses Tesseract PSM 11 without thresholding and groups OCR words by vertical overlap. No OCR value is normalised. The candidate was selected for development pair accuracy and character error rate, despite one fewer exact number and three missing cells. The fresh templates are to be evaluated once after this freeze, without adjustment based on their outcomes.
