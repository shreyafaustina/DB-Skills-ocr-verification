# OCR & Information Extraction Benchmark Results (Measured)

## 1. OCR Engine Comparison (All 20 Records / 60 Documents)

| Metric | RapidOCR (PaddleOCR ONNX) | Tesseract OCR v5.5 |
|---|---:|---:|
| Overall Field Accuracy (%) | 97.73% | 95.00% |
| Total Time (60 docs) | 168.86 s | 49.71 s |
| Avg Time / Trainee (3 docs) | 8.44 s | 2.49 s |
| False Acceptances | 0 | 0 |
| Correctly Flagged Reviews/Fails | 12 | 12 |
| Cost / Offline / Privacy | Free / 100% Offline / Local | Free / 100% Offline / Local |

## 2. Information Extraction Comparison (Using RapidOCR)

| Metric | Rule-Based (Regex) | AI/Contextual Layout (JSON) | Hybrid (Layout + Rule) |
|---|---:|---:|---:|
| Overall Field Accuracy (%) | 96.82% | 97.73% | 97.73% |
| Extraction + Validation Time (20 records) | 0.0396 s | 0.0622 s | 0.0907 s |
| Missing Extractions | 3 | 3 | 3 |
| Incorrect Extractions | 4 | 2 | 2 |
| False Acceptances | 0 | 0 | 0 |
