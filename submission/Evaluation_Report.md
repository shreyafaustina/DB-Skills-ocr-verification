# Ground-Truth Evaluation Report

- **Records Evaluated:** 20
- **Overall Field Accuracy:** 97.73% (215/220)
- **False Acceptances (Invalid/Uncertain marked Verified):** 0
- **Correctly Flagged for Review / Failed:** 12
- **Missing Extractions:** 3
- **Incorrect Extractions:** 2

## Field-Wise Accuracy

| Field | Correct | Total | Accuracy (%) |
|---|---:|---:|---:|
| Location | 18 | 20 | 90.0% |
| Name | 20 | 20 | 100.0% |
| Aadhaar Number | 20 | 20 | 100.0% |
| Date of Birth | 19 | 20 | 95.0% |
| Gender | 20 | 20 | 100.0% |
| Phone Number | 19 | 20 | 95.0% |
| Assessment Date | 19 | 20 | 95.0% |
| Licence Number | 20 | 20 | 100.0% |
| Licence Type | 20 | 20 | 100.0% |
| Licence Expiry Date | 20 | 20 | 100.0% |
| Check Status | 20 | 20 | 100.0% |

## Top Biggest Mistakes Observed

### 1. REC-09 (Form #9) — `Location`
- **Expected:** `Chennai`
- **Extracted:** `<EMPTY>`
- **What went wrong:** Application form was severely blurry (sharpness=1.06), causing OCR failure on form-only fields.
- **Issue category:** Preprocessing / OCR
- **How to fix:** Prompt operator to recapture blurry forms (sharpness check at upload) or apply Wiener/blind deblurring before OCR.

### 2. REC-09 (Form #9) — `Phone Number`
- **Expected:** `9840110109`
- **Extracted:** `<EMPTY>`
- **What went wrong:** Application form was severely blurry (sharpness=1.06), causing OCR failure on form-only fields.
- **Issue category:** Preprocessing / OCR
- **How to fix:** Prompt operator to recapture blurry forms (sharpness check at upload) or apply Wiener/blind deblurring before OCR.

### 3. REC-09 (Form #9) — `Assessment Date`
- **Expected:** `19-11-2026`
- **Extracted:** `<EMPTY>`
- **What went wrong:** Application form was severely blurry (sharpness=1.06), causing OCR failure on form-only fields.
- **Issue category:** Preprocessing / OCR
- **How to fix:** Prompt operator to recapture blurry forms (sharpness check at upload) or apply Wiener/blind deblurring before OCR.

### 4. REC-11 (Form #11) — `Location`
- **Expected:** `Lucknow`
- **Extracted:** `Luknow`
- **What went wrong:** OCR misread handwritten/noisy text ('Luknow' instead of 'Lucknow').
- **Issue category:** OCR
- **How to fix:** Use dedicated handwriting recognition (TrOCR/CRNN) or enforce human confirmation when handwriting is detected.

### 5. REC-12 (Form #12) — `Date of Birth`
- **Expected:** `08-10-1986`
- **Extracted:** `9861-01-80`
- **What went wrong:** OCR misread handwritten/noisy text ('9861-01-80' instead of '08-10-1986').
- **Issue category:** OCR
- **How to fix:** Use dedicated handwriting recognition (TrOCR/CRNN) or enforce human confirmation when handwriting is detected.
