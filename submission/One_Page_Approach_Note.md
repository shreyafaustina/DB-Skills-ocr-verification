# One-Page Approach Note – DB Skills OCR Document Verification System

## 1. OCR Tools Evaluated & Selected
We benchmarked two free, 100% offline, privacy-preserving OCR engines across all 20 synthetic trainee records (60 documents: application forms, Aadhaar samples, driving licences):
- **RapidOCR (PaddleOCR ONNX Runtime) – Selected:** Achieved **97.73% overall field accuracy** (`8.14 s` avg per 3-document trainee record, `162.8 s` total), **0 false acceptances**, and **12/12** correct anomaly flags. Handled bordered form tables, deskewed scans (`REC-10`: `11/11` fields), and preserved line-level bounding boxes and confidence scores.
- **Tesseract OCR v5.5:** Faster (`2.29 s` per trainee, `45.75 s` total), but achieved only **68.64% overall field accuracy** because table border lines broke `--psm 6` text segmentation (`Location` 5%, `Phone` 15%, `Assessment Date` 10%) and yielded misleadingly high confidence (`0.94`) on printed headers while missing handwritten values (`REC-12`).

## 2. Information Extraction Approaches Evaluated & Selected
- **Approach 1 – Rule-Based Regex:** Deterministic keyword and regex extraction on flattened 1D OCR text (`96.82%` accuracy, `0.0486 s` for 20 records, 4 incorrect extractions when labels/values shifted across lines).
- **Approach 2 – AI/Contextual Layout-Aware JSON:** Uses 2D bounding-box spatial pairing (right-of label geometry), `RapidFuzz` semantic label matching, and optional PII-masked LLM JSON support (`97.73%` accuracy, `0.0684 s` offline, 2 incorrect extractions).
- **Selected – Hybrid (Contextual Layout + Rule Fallback):** Combines 2D spatial layout extraction with deterministic regex validation (`97.73%` accuracy, `215/220` fields, **100% `Check Status` accuracy**, **0 false acceptances**, `0.0974 s` for 20 records).

## 3. Why These Technologies Were Chosen
RapidOCR + OpenCV + RapidFuzz + OpenPyXL + Streamlit provide **zero API cost**, **complete offline execution**, **strict PII protection** (Aadhaar masked as `XXXX-XXXX-1234`; phone masked in logs and any external prompt), and transparent per-field confidence traceability on Windows.

## 4. Measured Field-Wise Accuracy (20 Records / 220 Evaluated Cells)
- **100% (20/20):** Name, Aadhaar Number, Gender, Licence Number, Licence Type, Licence Expiry Date, Check Status.
- **95% (19/20):** Date of Birth, Phone Number, Assessment Date.
- **90% (18/20):** Location.
- **Overall:** **97.73% (215/220)** with **0 false acceptances**.

## 5. Confidence Threshold & Justification
We enforce **`OCR_CONFIDENCE_THRESHOLD = 0.75`** globally and **`BLUR_VARIANCE_THRESHOLD = 85.0`** (Laplacian variance). Empirically, clean printed multi-character fields score `0.78–0.94`, whereas blurry/handwritten tokens drop below `0.75`. Because PaddleOCR's CTC head scores short 3–4 character closed-set tokens (`HMV`, `LMV`, `Male`) around `0.64–0.74` even on crisp print, we allow a **`0.62` corroborated floor** *only* when an exact valid category matches across two independent documents (e.g., Form + DL). Anything uncertain is marked **Needs review** rather than guessed.

## 6. Five Biggest Mistakes & Fixes
1. **REC-09 (`Location` missing):** Severe blur (`sharpness=1.06`) made form unreadable. *Fix:* Reject/warn on low-sharpness uploads at capture time or apply blind deblurring.
2. **REC-09 (`Phone Number` missing):** Same blurry-form root cause (`Preprocessing/OCR`). *Fix:* Real-time mobile camera blur gate before submission.
3. **REC-09 (`Assessment Date` missing):** Same blurry-form root cause (`Preprocessing/OCR`). *Fix:* Enforce sharpness check on upload.
4. **REC-11 (`Location`: `Luknow` vs `Lucknow`):** Handwritten `segoesc` OCR character drop (`OCR`). *Fix:* Flagged via cross-document mismatch; improve with TrOCR handwriting model or centre dropdown.
5. **REC-12 (`Date of Birth`: `9861-01-80` vs `08-10-1986`):** Cursive handwritten digits misread (`OCR`). *Fix:* Caught by date parser + Aadhaar cross-check (`Needs review`); route handwritten dates to TrOCR/human confirmation.

## 7. Key Learnings & 2-Week Roadmap
- **Key Learning:** High OCR confidence on document headers does not guarantee value accuracy (Tesseract on `REC-12`), and preventing false acceptance is more valuable operationally than inflating raw extraction scores.
- **With 2 Additional Weeks:** Integrate a lightweight TrOCR/CRNN model specifically for handwritten form boxes, add real-time mobile blur feedback, support multi-page PDF batch zip uploads, and add role-based review audit logs in SQLite.
