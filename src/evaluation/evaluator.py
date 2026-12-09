"""Ground-truth evaluation, accuracy calculation, and 5-biggest-mistakes analyzer."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

import openpyxl
import pandas as pd

from src.config import EXCEL_COLUMNS, GROUND_TRUTH_PATH, OUTPUT_DIR
from src.models import TraineeRecordResult

EVALUATED_FIELDS = [
    "Location",
    "Name",
    "Aadhaar Number",
    "Date of Birth",
    "Gender",
    "Phone Number",
    "Assessment Date",
    "Licence Number",
    "Licence Type",
    "Licence Expiry Date",
    "Check Status",
]


@dataclass
class MistakeDetail:
    sr_no: int
    record_id: str
    field_name: str
    expected_value: str
    extracted_value: str
    what_went_wrong: str
    issue_category: str  # OCR / Preprocessing / Extraction / Validation
    recommended_fix: str


@dataclass
class EvaluationSummary:
    field_metrics: List[Dict[str, Any]]
    overall_field_accuracy: float
    incorrect_extractions: List[Dict[str, Any]]
    missing_extractions: List[Dict[str, Any]]
    false_acceptances: List[Dict[str, Any]]
    correctly_flagged_reviews: List[Dict[str, Any]]
    biggest_mistakes: List[MistakeDetail]
    report_markdown: str


def _norm_compare(field: str, val: Any) -> str:
    s = "" if val is None else str(val).strip()
    if s.lower() == "nan":
        s = ""
    if field in {"Licence Number", "Licence Type"}:
        return re.sub(r"[\s\-]+", "", s).upper()
    return re.sub(r"\s+", " ", s).strip()


def load_ground_truth_df(gt_path: Path = GROUND_TRUTH_PATH) -> pd.DataFrame:
    """Load the ground-truth Excel sheet as strings."""
    df = pd.read_excel(gt_path, sheet_name="Ground Truth", dtype=str).fillna("")
    return df


def _classify_mistake(rec: TraineeRecordResult, field_name: str, expected: str, extracted: str) -> Tuple[str, str, str]:
    """Classify root cause of a discrepancy between extracted and expected value."""
    form_ocr = rec.ocr_results.get("form")
    if form_ocr and form_ocr.quality_metrics.get("is_blurry"):
        return (
            f"Application form was severely blurry (sharpness={form_ocr.quality_metrics.get('blur_variance')}), causing OCR failure on form-only fields.",
            "Preprocessing / OCR",
            "Prompt operator to recapture blurry forms (sharpness check at upload) or apply Wiener/blind deblurring before OCR.",
        )
    if not extracted and expected:
        return (
            f"Expected '{expected}' was not extracted from the document.",
            "Extraction",
            "Add multi-line proximity fallback or secondary document lookup when primary label box is faint.",
        )
    if field_name == "Check Status":
        return (
            f"Expected status '{expected}' but pipeline assigned '{extracted}' (Reason: {rec.reason}).",
            "Validation",
            "Refine confidence floor / cross-document matching rule for edge cases.",
        )
    return (
        f"OCR misread handwritten/noisy text ('{extracted}' instead of '{expected}').",
        "OCR",
        "Use dedicated handwriting recognition (TrOCR/CRNN) or enforce human confirmation when handwriting is detected.",
    )


def evaluate_against_ground_truth(
    results: List[TraineeRecordResult],
    gt_path: Path = GROUND_TRUTH_PATH,
) -> EvaluationSummary:
    """Compare pipeline output against ground_truth.xlsx and compute all evaluation metrics."""
    gt_df = load_ground_truth_df(gt_path)
    gt_by_sr: Dict[int, Dict[str, str]] = {}
    for _, row in gt_df.iterrows():
        sr = int(float(row["Sr No"]))
        gt_by_sr[sr] = {col: str(row.get(col, "")).strip() for col in row.index}

    total = len(results)
    field_correct_counts = {f: 0 for f in EVALUATED_FIELDS}
    incorrect_extractions: List[Dict[str, Any]] = []
    missing_extractions: List[Dict[str, Any]] = []
    false_acceptances: List[Dict[str, Any]] = []
    correctly_flagged_reviews: List[Dict[str, Any]] = []
    candidate_mistakes: List[MistakeDetail] = []

    for rec in results:
        row_dict = rec.to_excel_row()
        gt_row = gt_by_sr.get(rec.sr_no, {})
        expected_status = gt_row.get("Check Status", "")
        actual_status = row_dict.get("Check Status", "")

        if expected_status in {"Needs review", "Failed"} and actual_status == expected_status:
            correctly_flagged_reviews.append(
                {
                    "Sr No": rec.sr_no,
                    "Record ID": rec.record_id,
                    "Condition": gt_row.get("Test Condition", ""),
                    "Status": actual_status,
                    "Reason": rec.reason,
                }
            )

        if expected_status in {"Needs review", "Failed"} and actual_status == "Verified":
            false_acceptances.append(
                {
                    "Sr No": rec.sr_no,
                    "Record ID": rec.record_id,
                    "Expected Status": expected_status,
                    "Actual Status": actual_status,
                    "Condition": gt_row.get("Test Condition", ""),
                }
            )

        for field_name in EVALUATED_FIELDS:
            exp_val = _norm_compare(field_name, gt_row.get(field_name, ""))
            act_val = _norm_compare(field_name, row_dict.get(field_name, ""))
            if exp_val == act_val:
                field_correct_counts[field_name] += 1
            else:
                if not act_val and exp_val:
                    missing_extractions.append(
                        {
                            "Sr No": rec.sr_no,
                            "Record ID": rec.record_id,
                            "Field": field_name,
                            "Expected": exp_val,
                            "Extracted": "",
                            "Status": actual_status,
                        }
                    )
                else:
                    incorrect_extractions.append(
                        {
                            "Sr No": rec.sr_no,
                            "Record ID": rec.record_id,
                            "Field": field_name,
                            "Expected": exp_val,
                            "Extracted": act_val,
                            "Status": actual_status,
                        }
                    )
                what, cat, fix = _classify_mistake(rec, field_name, exp_val, act_val)
                candidate_mistakes.append(
                    MistakeDetail(
                        sr_no=rec.sr_no,
                        record_id=rec.record_id,
                        field_name=field_name,
                        expected_value=exp_val,
                        extracted_value=act_val or "<EMPTY>",
                        what_went_wrong=what,
                        issue_category=cat,
                        recommended_fix=fix,
                    )
                )

    field_metrics: List[Dict[str, Any]] = []
    total_correct = 0
    for field_name in EVALUATED_FIELDS:
        correct = field_correct_counts[field_name]
        total_correct += correct
        acc = round((correct / total) * 100.0, 2) if total else 0.0
        field_metrics.append(
            {
                "Field": field_name,
                "Correct": correct,
                "Total": total,
                "Accuracy (%)": acc,
            }
        )

    overall_acc = round((total_correct / (total * len(EVALUATED_FIELDS))) * 100.0, 2) if total else 0.0
    biggest_five = candidate_mistakes[:5]

    lines = [
        "# Ground-Truth Evaluation Report",
        "",
        f"- **Records Evaluated:** {total}",
        f"- **Overall Field Accuracy:** {overall_acc:.2f}% ({total_correct}/{total * len(EVALUATED_FIELDS)})",
        f"- **False Acceptances (Invalid/Uncertain marked Verified):** {len(false_acceptances)}",
        f"- **Correctly Flagged for Review / Failed:** {len(correctly_flagged_reviews)}",
        f"- **Missing Extractions:** {len(missing_extractions)}",
        f"- **Incorrect Extractions:** {len(incorrect_extractions)}",
        "",
        "## Field-Wise Accuracy",
        "",
        "| Field | Correct | Total | Accuracy (%) |",
        "|---|---:|---:|---:|",
    ]
    for m in field_metrics:
        lines.append(f"| {m['Field']} | {m['Correct']} | {m['Total']} | {m['Accuracy (%)']:.1f}% |")

    lines.extend(["", "## Top Biggest Mistakes Observed", ""])
    if not biggest_five:
        lines.append("No discrepancies observed against ground truth.")
    else:
        for idx, mk in enumerate(biggest_five, start=1):
            lines.extend(
                [
                    f"### {idx}. {mk.record_id} (Form #{mk.sr_no}) — `{mk.field_name}`",
                    f"- **Expected:** `{mk.expected_value}`",
                    f"- **Extracted:** `{mk.extracted_value}`",
                    f"- **What went wrong:** {mk.what_went_wrong}",
                    f"- **Issue category:** {mk.issue_category}",
                    f"- **How to fix:** {mk.recommended_fix}",
                    "",
                ]
            )

    report_md = "\n".join(lines)
    return EvaluationSummary(
        field_metrics=field_metrics,
        overall_field_accuracy=overall_acc,
        incorrect_extractions=incorrect_extractions,
        missing_extractions=missing_extractions,
        false_acceptances=false_acceptances,
        correctly_flagged_reviews=correctly_flagged_reviews,
        biggest_mistakes=biggest_five,
        report_markdown=report_md,
    )
