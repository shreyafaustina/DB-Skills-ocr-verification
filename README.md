# DB Skills â€“ OCR-Based Document Processing and Verification System

An end-to-end, offline-first, privacy-preserving Python + Streamlit application that automates reading driver training application forms, Aadhaar samples, and driving licences, cross-verifies fields across documents, flags uncertain or invalid values as **Needs review** / **Failed**, and exports formatted Excel workbooks and manager insights.

## Key Features

- **60 Synthetic Test Documents (20 Fictional Trainees Ã— 3 Docs)**: Includes clean records plus mandatory edge cases (blurry form, tilted form/Aadhaar, handwritten cursive forms, cross-document name mismatch, expired licence, expiring within 90 days, invalid phone, missing location, DOB mismatch, invalid DL format, and future assessment date).
- **7-Stage Modular Pipeline**:
  1. Document Upload (`PNG`, `JPG`, `JPEG`, `PDF` via `pypdfium2`)
  2. OpenCV Preprocessing (resize, blur variance check, Hough deskewing, margin cropping, bilateral denoise, CLAHE contrast enhancement, adaptive thresholding)
  3. Dual OCR Engine Support (**RapidOCR / PaddleOCR ONNX** vs **Tesseract OCR v5.5**) with graceful error handling
  4. Hybrid Information Extraction (**Rule-Based Regex** + **2D Contextual Layout-Aware Structured JSON** + optional PII-masked LLM adapter)
  5. Cross-Document Verification (Form vs Aadhaar vs Driving Licence without silently overwriting mismatches)
  6. Field-Specific Validation & 3-Tier Confidence System (`Verified`, `Needs review`, `Failed`)
  7. Formatted Excel Export (`Trainee Records`, `Validation Summary`, `Flagged Records`, `Manager Insights` with embedded chart)
- **Privacy & Transparency**: Masks Aadhaar (`XXXX-XXXX-1234`) in Excel outputs, logs, and any external transmissions; masks phone numbers in logs and external LLM calls; preserves source document and confidence traceability.
- **Streamlit Web App + Unseen Document Mode + Safe Natural Language Queries**: Upload unseen documents live during interviews, inspect and correct flagged records, and query processed data safely with deterministic Pandas queries.

## Project Structure

```text
db-skills-ocr-system/
â”œâ”€â”€ app.py                                # Streamlit multi-tab web application
â”œâ”€â”€ requirements.txt                      # Python dependencies
â”œâ”€â”€ README.md                             # Project documentation & setup guide
â”œâ”€â”€ data/
â”‚   â”œâ”€â”€ ground_truth.xlsx                 # Ground-truth answer sheet (20 trainees)
â”‚   â””â”€â”€ synthetic_records/REC-01..REC-20/ # 60 synthetic documents + manifest.json
â”œâ”€â”€ outputs/                              # Generated Excel workbooks, charts, benchmarks
â”œâ”€â”€ submission/                           # Final assessment deliverables (Deliverables 2-6)
â”œâ”€â”€ scripts/
â”‚   â””â”€â”€ build_all_outputs.py              # Runs batch pipeline, evaluation, Excel, charts
â”œâ”€â”€ src/
â”‚   â”œâ”€â”€ config.py                         # Paths, thresholds, domain vocabularies, logging
â”‚   â”œâ”€â”€ models.py                         # Dataclasses for OCR, extraction, and validation
â”‚   â”œâ”€â”€ data_gen/generate_synthetic_data.py
â”‚   â”œâ”€â”€ preprocessing/image_processor.py
â”‚   â”œâ”€â”€ ocr/ocr_engine.py
â”‚   â”œâ”€â”€ extraction/
â”‚   â”‚   â”œâ”€â”€ rule_extractor.py
â”‚   â”‚   â”œâ”€â”€ ai_extractor.py
â”‚   â”‚   â””â”€â”€ hybrid_extractor.py
â”‚   â”œâ”€â”€ validation/
â”‚   â”‚   â”œâ”€â”€ field_validator.py
â”‚   â”‚   â””â”€â”€ cross_verifier.py
â”‚   â”œâ”€â”€ pipeline/document_pipeline.py
â”‚   â”œâ”€â”€ export/excel_generator.py
â”‚   â”œâ”€â”€ evaluation/evaluator.py
â”‚   â”œâ”€â”€ experiments/benchmark_ocr_and_extraction.py
â”‚   â”œâ”€â”€ analytics/
â”‚   â”‚   â”œâ”€â”€ insights.py
â”‚   â”‚   â””â”€â”€ nl_query.py
â”‚   â””â”€â”€ utils/
â”‚       â”œâ”€â”€ date_utils.py
â”‚       â””â”€â”€ privacy.py
â””â”€â”€ tests/
    â””â”€â”€ test_pipeline.py                  # 14 pytest tests covering all 12 required scenarios
```

## Installation & Execution (Windows)

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.14.5)
- Optional for Tesseract comparison: [Tesseract OCR for Windows](https://github.com/UB-Mannheim/tesseract/wiki) installed at `C:\Program Files\Tesseract-OCR\tesseract.exe`

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Generate Synthetic Data (Optional â€“ already included in `data/`)
```powershell
python -m src.data_gen.generate_synthetic_data
```

### 4. Run OCR & Extraction Benchmarks
```powershell
python -m src.experiments.benchmark_ocr_and_extraction
```

### 5. Run Full Pipeline & Generate Submission Deliverables
```powershell
python -m scripts.build_all_outputs
```

### 6. Run Automated Test Suite
```powershell
python -m pytest -v tests/test_pipeline.py
```

### 7. Launch Streamlit Web Interface
```powershell
python -m streamlit run app.py
```

## Measured Benchmark & Evaluation Highlights

- **RapidOCR vs Tesseract (60 docs):** RapidOCR achieved **97.73%** overall field accuracy (**0** false acceptances, **12/12** flagged anomalies caught, 8.44 s/trainee) compared to Tesseract v5.5 at **95.00%** (2.49 s/trainee). RapidOCR was 2.73 percentage points more accurate, while Tesseract was approximately 3.4x faster.
- **Hybrid Extraction vs Rule-Based:** Hybrid 2D layout + regex extraction achieved **97.73%** field accuracy (**215/220** fields) and **100.0% (20/20)** `Check Status` classification accuracy, outperforming pure 1D regex (**96.82%**).

