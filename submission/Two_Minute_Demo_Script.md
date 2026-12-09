# Two-Minute Demonstration Video Script – DB Skills OCR Verification System

**Target Duration:** 2:00 (120 seconds)  
**Presenter:** AI Product Intern Candidate  
**Live App:** `streamlit run app.py`

---

### 0:00–0:20 | Business Problem & Objective
- **Visual:** Show title screen / `Dashboard & Results` header in Streamlit + a sample folder (`REC-01`) containing Application Form, Aadhaar sample, and Driving Licence sample.
- **Narration:** *"DB Skills trains truck and bus drivers across India. Currently, staff manually type trainee details from paper application forms, Aadhaar cards, and driving licences into Excel—which is slow and error-prone. I built an offline, privacy-first OCR verification system that extracts 12 assessment fields, cross-checks all three documents, flags uncertain or invalid records for human review, and outputs manager-ready Excel reports."*

### 0:20–0:45 | Application Interface & Unseen Document Upload
- **Visual:** Switch to **Unseen Document Mode** tab, show sidebar settings (`RapidOCR` + `Hybrid` extraction + `OpenCV Preprocessing`), and upload an unseen Application Form (PDF or PNG), Aadhaar card, and Driving Licence.
- **Narration:** *"In the Streamlit interface, operators can either batch-process trainee folders or use **Unseen Document Mode** for live documents in PNG, JPG, JPEG, or PDF format. Notice there are zero hardcoded sample values—every uploaded document runs through our 7-stage OpenCV, OCR, and validation pipeline."*

### 0:45–1:15 | Preprocessing, OCR & Structured Extraction
- **Visual:** Click **Process Unseen Trainee Documents**, expand **Raw OCR Text & Preprocessing Quality Metrics** and **Field-Level Traceability**, and briefly show `REC-10` (tilted +12.5° deskewed cleanly) and `REC-09` (blurry image sharpness=1.06).
- **Narration:** *"First, OpenCV measures image sharpness, corrects document tilt using Hough-based deskewing, and enhances contrast. Next, RapidOCR extracts text with bounding boxes and confidence scores. Our Hybrid extractor fuses 2D spatial layout matching with deterministic regexes—achieving 97.73% field accuracy across 60 test documents compared to 68.64% with Tesseract."*

### 1:15–1:35 | Cross-Document Verification, Privacy & Flagged Review
- **Visual:** Switch to **Dashboard & Results** (showing 20 records: 8 Verified, 8 Needs review, 4 Failed) and **Human Review & Correction** tab showing `REC-13` (Name mismatch) and `REC-14` (Expired licence).
- **Narration:** *"Rather than guessing or silently overwriting conflicts, the system enforces a 0.75 confidence threshold and cross-verifies all three documents. Aadhaar numbers are masked to `XXXX-XXXX-1234`, name mismatches like `Suresh Kumar Yadav` versus `Suresh Kumar Verma` are preserved as **Needs review**, and expired licences or invalid phones are marked **Failed** with plain-language reasons. Staff can inspect and correct flagged records right here."*

### 1:35–1:50 | Excel Workbook, Manager Insights & Natural Language Query
- **Visual:** Show **Manager Insights** tab (chart of licences expiring within 90 days by centre), click **Download Output Excel**, briefly show `Output_Records.xlsx` (13 columns + conditional formatting), and run a preset query in **Natural Language Query**.
- **Narration:** *"Managers get a formatted Excel workbook with conditional formatting, a separate Flagged Answers sheet, and a centre-wise chart of licences expiring within 90 days—plus a deterministic natural-language query tab backed directly by Pandas."*

### 1:50–2:00 | Key Outcome & Honest Limitations
- **Visual:** Show **Evaluation & Benchmarks** tab (`97.73%` accuracy, `0` false acceptances, `100%` status accuracy).
- **Narration:** *"Across 20 synthetic records, the system achieved 100% check-status accuracy with zero false acceptances. Its main limitation is severe blur and cursive handwriting on dates—both of which are safely flagged for human verification rather than guessed. Thank you!"*
