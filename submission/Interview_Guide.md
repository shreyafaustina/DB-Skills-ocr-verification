# Interview Preparation Guide – DB Skills OCR Assessment

This guide summarizes every major module in simple, clear language so you can confidently explain technical decisions during your AI Product Internship interview.

---

## 1. Synthetic Dataset & Ground Truth (`src/data_gen/generate_synthetic_data.py`)
- **What it does:** Generates 20 completely fictional trainee records × 3 documents each (Application Form, Aadhaar sample, Driving Licence sample = 60 PNGs) plus `ground_truth.xlsx`.
- **Why it is required:** Protects privacy (zero real PII) while realistically testing clean cases, blurry scans (`REC-09`), tilted scans (`REC-10`), handwritten forms (`REC-11`, `REC-12`), name mismatches (`REC-13`), expired/expiring licences, invalid phones, missing fields, DOB mismatches, invalid DL formats, and future assessment dates.
- **How it works:** Uses Pillow (`ImageDraw`, `ImageFilter`) and NumPy noise/rotation transforms, clearly stamping every document `SYNTHETIC TEST DOCUMENT`.
- **Technology:** Pillow + NumPy + OpenPyXL.
- **Alternatives considered:** Manual scanning or third-party datasets (rejected due to privacy risk and lack of paired 3-document ground truth).
- **Limitations:** Uses Windows handwriting fonts rather than diverse real-world pen strokes; real paper scans also vary in lighting shadows.
- **How to explain:** *"To avoid using real personal data while still stress-testing real failure modes, I built a deterministic synthetic generator that creates 60 paired documents with deliberate blur, tilt, handwriting, and cross-document mismatches."*

## 2. Image Preprocessing (`src/preprocessing/image_processor.py`)
- **What it does:** Loads PNG/JPG/JPEG/PDF pages, measures sharpness, corrects tilt (deskewing), crops scanner margins, removes speckle noise, and enhances contrast.
- **Why it is required:** Raw mobile photos and scans are often tilted, low-contrast, or blurry, which hurts OCR accuracy.
- **How it works:** Uses `pypdfium2` for PDF-to-image rendering, Laplacian variance (`< 85.0` -> blurry), Hough line transform (`HoughLinesP`) to detect and rotate tilted pages back straight, bilateral filtering, and CLAHE contrast enhancement.
- **Technology:** OpenCV (`cv2`) + `pypdfium2`.
- **Alternatives considered:** `pdf2image` + Poppler (rejected because Poppler requires separate Windows binary installation, whereas `pypdfium2` installs via pip cleanly).
- **Limitations:** Extreme motion blur (`sharpness=1.06`) cannot be magically recovered without risking hallucinated text—so we detect and flag it instead.
- **How to explain:** *"Before OCR runs, OpenCV checks blur sharpness and straightens tilted pages. On our tilted test record (`+12.5°`), deskewing recovered all 11 out of 11 fields."*

## 3. OCR Engine (`src/ocr/ocr_engine.py`)
- **What it does:** Extracts text lines, bounding boxes, and confidence scores `[0.0, 1.0]` from preprocessed images.
- **Why it is required:** Converts pixels into machine-readable text while keeping uncertainty signals.
- **How it works:** Wraps both **RapidOCR (PaddleOCR ONNX)** and **Tesseract OCR v5.5** behind one unified `OCRDocumentResult` interface, handling errors gracefully without crashing.
- **Technology selected:** **RapidOCR** (`97.73%` field accuracy across 60 docs vs Tesseract's `68.64%`).
- **Alternatives considered:** Tesseract OCR (struggled on bordered table cells and tilted layouts) and cloud OCR APIs like Google Vision / Textract (rejected due to cost, internet dependency, and sending unmasked PII externally).
- **Limitations:** Slower on CPU than Tesseract (`8.14 s` vs `2.29 s` per trainee) and weaker on cursive handwriting (`REC-12`).
- **How to explain:** *"I benchmarked Tesseract and RapidOCR on all 60 documents. Tesseract ran faster, but table borders caused it to miss Location and Phone fields (`68.64%` accuracy), whereas RapidOCR achieved `97.73%` accuracy completely offline with zero API cost."*

## 4. Information Extraction (`src/extraction/`)
- **What it does:** Maps raw OCR lines and boxes into structured trainee JSON fields with source traceability.
- **Why it is required:** Raw OCR text is unstructured; downstream validation needs exact field-level values.
- **How it works:** Compares **Rule-Based Regex** (`rule_extractor.py`, `96.82%`), **2D Contextual Layout-Aware JSON** (`ai_extractor.py`, `97.73%`, using bounding-box row geometry + `RapidFuzz` label matching + optional PII-masked LLM), and **Hybrid** (`hybrid_extractor.py`, `97.73%`).
- **Alternatives considered:** Pure regex (can accidentally capture the next row's label when a field is blank) or sending raw text to cloud LLMs (privacy risk unless Aadhaar/phone are masked first).
- **Limitations:** Relies on recognizable label-value spatial layout when running offline without an LLM.
- **How to explain:** *"Our Hybrid extractor uses 2D bounding-box geometry so a blank field never steals the next line's label, plus fuzzy label matching and regex fallbacks—and masks Aadhaar and phone numbers before any optional external LLM call."*

## 5. Validation & Cross-Document Verification (`src/validation/`)
- **What it does:** Validates field formats (12-digit Aadhaar, 10-digit mobile `6–9`, `DD-MM-YYYY` dates, Indian DL format, official vehicle classes, expiry > assessment date & 90-day warning) and cross-checks Form vs Aadhaar vs Driving Licence.
- **Why it is required:** OCR confidence alone does not prove correctness, and typos/mismatches across documents must never be silently overwritten.
- **How it works:** Assigns `Verified`, `Needs review` (low confidence `< 0.75`, blurry, missing, conflicting, or expiring `<= 90` days), or `Failed` (confirmed invalid format/rule violation). Uses a `0.62` corroborated floor only for short closed-set categories (`HMV`, `Male`) confirmed identically on two documents.
- **Limitations:** Strict Indian DL regex (`SSRRYYYYNNNNNNN`) may need expansion for older pre-2000 regional state formats.
- **How to explain:** *"We separate `Needs review` from `Failed`: if the system isn't sure due to blur, handwriting, or mismatch, it flags `Needs review` with a plain-English reason and zero false acceptances."*

## 6. Excel Export, Evaluation & Analytics (`src/export/`, `src/evaluation/`, `src/analytics/`)
- **What it does:** Produces the 13-column formatted Excel workbook (`Output_Records.xlsx`) with conditional formatting & embedded charts, evaluates against `ground_truth.xlsx`, generates `Flagged_Answers_List.xlsx`, and supports deterministic NL queries.
- **Why it is required:** Gives training centre staff an audit-ready spreadsheet and gives managers instant visibility into expiring licences by centre.
- **How to explain:** *"The Excel output preserves the exact 13-column assessment order, masks all Aadhaar numbers to `XXXX-XXXX-1234`, highlights status colours automatically, and includes a centre-wise chart of licences expiring within 90 days."*
