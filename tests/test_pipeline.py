"""Comprehensive pytest test suite covering all 12 required scenarios from Section 14."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import openpyxl
import pypdfium2 as pdfium
import pytest
from PIL import Image

from src.config import EXCEL_COLUMNS, GROUND_TRUTH_PATH, SYNTHETIC_DOCS_DIR
from src.evaluation.evaluator import evaluate_against_ground_truth
from src.export.excel_generator import generate_flagged_answers_excel, generate_output_workbook
from src.models import DocumentExtraction, FieldTrace, OCRDocumentResult
from src.pipeline.document_pipeline import process_batch, process_single_trainee
from src.utils.privacy import mask_aadhaar, mask_phone, mask_text_pii
from src.validation.cross_verifier import verify_and_validate_record
from src.validation.field_validator import (
    validate_assessment_date,
    validate_dob,
    validate_licence_expiry,
    validate_licence_number,
    validate_phone,
)

REF_TODAY = date(2026, 12, 6)


def test_aadhaar_and_phone_masking():
    assert mask_aadhaar("9012 3456 0101") == "XXXX-XXXX-0101"
    assert mask_phone("9820110101") == "XXXXXX0101"
    redacted = mask_text_pii("Aadhaar 9012 3456 0101 and Mobile 9820110101")
    assert "9012 3456 0101" not in redacted
    assert "9820110101" not in redacted
    assert "XXXX-XXXX-0101" in redacted
    assert "XXXXXX0101" in redacted


def test_clean_document():
    res = process_single_trainee(
        sr_no=1,
        record_id="REC-01",
        form_path=SYNTHETIC_DOCS_DIR / "REC-01" / "application_form.png",
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-01" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-01" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.check_status == "Verified"
    assert res.aadhaar_number_masked == "XXXX-XXXX-0101"
    assert res.name == "Aarav Deshmukh"


def test_blurry_document_flagged_needs_review():
    res = process_single_trainee(
        sr_no=9,
        record_id="REC-09",
        form_path=SYNTHETIC_DOCS_DIR / "REC-09" / "application_form.png",
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-09" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-09" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.check_status == "Needs review"
    assert res.ocr_results["form"].quality_metrics["is_blurry"] is True
    assert "blurry" in res.reason.lower()


def test_tilted_document_deskewed_and_verified():
    res = process_single_trainee(
        sr_no=10,
        record_id="REC-10",
        form_path=SYNTHETIC_DOCS_DIR / "REC-10" / "application_form.png",
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-10" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-10" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.ocr_results["form"].quality_metrics["deskew_applied"] is True
    assert res.check_status == "Verified"
    assert res.name == "Rohan Joshi"


def test_handwritten_documents_flagged_needs_review():
    for sr, rec_id in [(11, "REC-11"), (12, "REC-12")]:
        res = process_single_trainee(
            sr_no=sr,
            record_id=rec_id,
            form_path=SYNTHETIC_DOCS_DIR / rec_id / "application_form.png",
            aadhaar_path=SYNTHETIC_DOCS_DIR / rec_id / "aadhaar_card.png",
            dl_path=SYNTHETIC_DOCS_DIR / rec_id / "driving_licence.png",
            today=REF_TODAY,
        )
        assert res.check_status == "Needs review"
        assert res.reason


def test_name_mismatch_detected_without_silently_replacing():
    res = process_single_trainee(
        sr_no=13,
        record_id="REC-13",
        form_path=SYNTHETIC_DOCS_DIR / "REC-13" / "application_form.png",
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-13" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-13" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.check_status == "Needs review"
    assert "mismatch" in res.reason.lower()
    assert "Suresh Kumar Yadav" in res.reason
    assert "Suresh Kumar Verma" in res.reason


def test_invalid_phone_number():
    status, _, reason = validate_phone("5432110116", confidence=0.95)
    assert status == "Failed"
    assert "6, 7, 8, or 9" in reason


def test_invalid_dates_and_future_assessment_date():
    status_dob, _, _ = validate_dob("31-02-1990", confidence=0.95, today=REF_TODAY)
    assert status_dob == "Failed"
    status_future, _, _ = validate_assessment_date("25-01-2027", confidence=0.95, today=REF_TODAY)
    assert status_future == "Failed"


def test_expired_and_expiring_soon_licence():
    status_exp, _, _ = validate_licence_expiry("15-08-2025", "24-11-2026", confidence=0.95, today=REF_TODAY)
    assert status_exp == "Failed"
    status_90, _, _ = validate_licence_expiry("10-01-2027", "25-11-2026", confidence=0.95, today=REF_TODAY)
    assert status_90 == "Needs review"


def test_missing_field_flagged():
    res = process_single_trainee(
        sr_no=17,
        record_id="REC-17",
        form_path=SYNTHETIC_DOCS_DIR / "REC-17" / "application_form.png",
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-17" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-17" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.location == ""
    assert res.check_status == "Needs review"
    assert "Missing Location" in res.reason


def test_incorrect_licence_format():
    status, _, _ = validate_licence_number("DL99XYZ123", confidence=0.95)
    assert status == "Failed"


def test_unreadable_ocr_does_not_crash():
    # Pass a non-existent path -> pipeline must handle gracefully without crashing
    res = process_single_trainee(
        sr_no=99,
        record_id="UNREADABLE-99",
        form_path=Path("non_existent_form.png"),
        aadhaar_path=None,
        dl_path=None,
        today=REF_TODAY,
    )
    assert res.check_status == "Needs review"
    assert "OCR error" in res.reason


def test_unseen_pdf_document_mode(tmp_path: Path):
    # Convert REC-01 application_form.png into a brand new unseen PDF and process it
    img = Image.open(SYNTHETIC_DOCS_DIR / "REC-01" / "application_form.png").convert("RGB")
    pdf_path = tmp_path / "unseen_form.pdf"
    img.save(pdf_path, "PDF")

    res = process_single_trainee(
        sr_no=1,
        record_id="UNSEEN-PDF",
        form_path=pdf_path,
        aadhaar_path=SYNTHETIC_DOCS_DIR / "REC-01" / "aadhaar_card.png",
        dl_path=SYNTHETIC_DOCS_DIR / "REC-01" / "driving_licence.png",
        today=REF_TODAY,
    )
    assert res.check_status == "Verified"
    assert res.name == "Aarav Deshmukh"


def test_excel_generation_and_ground_truth_evaluation(tmp_path: Path):
    results = process_batch(SYNTHETIC_DOCS_DIR, ocr_engine="rapidocr", extraction_method="hybrid", today=REF_TODAY)
    eval_summary = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)
    assert len(eval_summary.false_acceptances) == 0
    assert eval_summary.overall_field_accuracy >= 90.0

    out_xlsx = generate_output_workbook(results, tmp_path / "out.xlsx", evaluation=eval_summary, today=REF_TODAY)
    flag_xlsx = generate_flagged_answers_excel(results, tmp_path / "flagged.xlsx", GROUND_TRUTH_PATH)

    wb = openpyxl.load_workbook(out_xlsx)
    assert wb.sheetnames == ["Trainee Records", "Validation Summary", "Flagged Records", "Manager Insights"]
    ws = wb["Trainee Records"]
    headers = [ws.cell(row=1, column=i).value for i in range(1, 14)]
    assert headers == EXCEL_COLUMNS
    assert ws.max_row == 21
    assert flag_xlsx.exists()
