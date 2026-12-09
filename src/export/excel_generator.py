"""Professionally formatted Excel workbook generator using OpenPyXL."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.config import EXCEL_COLUMNS, GROUND_TRUTH_PATH, LICENCE_EXPIRY_WARNING_DAYS, OUTPUT_DIR, get_today
from src.evaluation.evaluator import EvaluationSummary, load_ground_truth_df
from src.models import TraineeRecordResult
from src.utils.date_utils import parse_date_ddmmyyyy

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _style_header(ws: openpyxl.worksheet.worksheet.Worksheet, num_cols: int, bg_hex: str = "1E3A8A") -> None:
    fill = PatternFill("solid", fgColor=bg_hex)
    font = Font(bold=True, color="FFFFFF", size=11)
    for col in range(1, num_cols + 1):
        c = ws.cell(row=1, column=col)
        c.fill = fill
        c.font = font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = THIN_BORDER
    ws.row_dimensions[1].height = 28


def results_to_dataframe(results: List[TraineeRecordResult]) -> pd.DataFrame:
    """Convert TraineeRecordResult list into a DataFrame with exact required column order."""
    rows = [r.to_excel_row() for r in results]
    if not rows:
        return pd.DataFrame(columns=EXCEL_COLUMNS)
    return pd.DataFrame(rows, columns=EXCEL_COLUMNS)


def generate_output_workbook(
    results: List[TraineeRecordResult],
    out_path: Path = OUTPUT_DIR / "Output_Records.xlsx",
    evaluation: Optional[EvaluationSummary] = None,
    today: Optional[date] = None,
) -> Path:
    """Create the complete multi-sheet Excel workbook with conditional formatting & charts."""
    ref_today = today or get_today()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    # 1. Main Sheet: Trainee Records (exact 13 columns)
    ws_main = wb.active
    ws_main.title = "Trainee Records"
    ws_main.append(EXCEL_COLUMNS)
    _style_header(ws_main, len(EXCEL_COLUMNS))

    for r in results:
        row_dict = r.to_excel_row()
        ws_main.append([row_dict[col] for col in EXCEL_COLUMNS])

    last_row = max(2, len(results) + 1)
    for row_idx in range(2, len(results) + 2):
        for col_idx in range(1, len(EXCEL_COLUMNS) + 1):
            cell = ws_main.cell(row=row_idx, column=col_idx)
            cell.border = THIN_BORDER
            align_h = "center" if col_idx in {1, 4, 5, 6, 7, 8, 10, 11, 12} else "left"
            cell.alignment = Alignment(horizontal=align_h, vertical="center", wrap_text=(col_idx == 13))

    ws_main.freeze_panes = "A2"
    ws_main.auto_filter.ref = f"A1:{get_column_letter(len(EXCEL_COLUMNS))}{last_row}"

    widths_main = [8, 14, 24, 18, 15, 10, 15, 16, 20, 14, 18, 16, 52]
    for idx, w in enumerate(widths_main, start=1):
        ws_main.column_dimensions[get_column_letter(idx)].width = w

    # Conditional formatting on Check Status column (Column L = index 12)
    status_range = f"L2:L{last_row}"
    ws_main.conditional_formatting.add(
        status_range,
        CellIsRule(
            operator="equal",
            formula=['"Verified"'],
            fill=PatternFill("solid", fgColor="DCFCE7"),
            font=Font(color="166534", bold=True),
        ),
    )
    ws_main.conditional_formatting.add(
        status_range,
        CellIsRule(
            operator="equal",
            formula=['"Needs review"'],
            fill=PatternFill("solid", fgColor="FEF3C7"),
            font=Font(color="92400E", bold=True),
        ),
    )
    ws_main.conditional_formatting.add(
        status_range,
        CellIsRule(
            operator="equal",
            formula=['"Failed"'],
            fill=PatternFill("solid", fgColor="FEE2E2"),
            font=Font(color="991B1B", bold=True),
        ),
    )

    # 2. Sheet: Validation Summary
    ws_sum = wb.create_sheet("Validation Summary")
    ws_sum.append(["Metric", "Value"])
    _style_header(ws_sum, 2, bg_hex="0F766E")

    total_cnt = len(results)
    verified_cnt = sum(1 for r in results if r.check_status == "Verified")
    review_cnt = sum(1 for r in results if r.check_status == "Needs review")
    failed_cnt = sum(1 for r in results if r.check_status == "Failed")

    summary_rows = [
        ("Total Trainees Processed", total_cnt),
        ("Verified Records", verified_cnt),
        ("Records Requiring Review", review_cnt),
        ("Failed Records", failed_cnt),
        ("Overall Verification Rate (%)", round((verified_cnt / total_cnt) * 100.0, 2) if total_cnt else 0.0),
    ]
    if evaluation is not None:
        summary_rows.append(("Ground-Truth Overall Field Accuracy (%)", evaluation.overall_field_accuracy))
        summary_rows.append(("False Acceptances", len(evaluation.false_acceptances)))

    for metric, val in summary_rows:
        ws_sum.append([metric, val])

    if evaluation is not None and evaluation.field_metrics:
        ws_sum.append([])
        ws_sum.append(["Field", "Correct", "Total", "Accuracy (%)"])
        hdr_row = ws_sum.max_row
        for c_idx in range(1, 5):
            cell = ws_sum.cell(row=hdr_row, column=c_idx)
            cell.fill = PatternFill("solid", fgColor="1E3A8A")
            cell.font = Font(bold=True, color="FFFFFF")
        for fm in evaluation.field_metrics:
            ws_sum.append([fm["Field"], fm["Correct"], fm["Total"], fm["Accuracy (%)"]])

    ws_sum.column_dimensions["A"].width = 40
    ws_sum.column_dimensions["B"].width = 18
    ws_sum.column_dimensions["C"].width = 12
    ws_sum.column_dimensions["D"].width = 16

    # 3. Sheet: Flagged Records
    ws_flag = wb.create_sheet("Flagged Records")
    flag_headers = ["Sr No", "Record ID", "Location", "Name", "Check Status", "Flagged Fields", "Reason"]
    ws_flag.append(flag_headers)
    _style_header(ws_flag, len(flag_headers), bg_hex="B45309")

    for r in results:
        if r.check_status != "Verified":
            flagged_fields = ", ".join(r.failed_fields + r.needs_review_fields) or "Document Quality"
            ws_flag.append([r.sr_no, r.record_id, r.location, r.name, r.check_status, flagged_fields, r.reason])

    ws_flag.freeze_panes = "A2"
    for idx, w in enumerate([8, 12, 14, 24, 15, 28, 56], start=1):
        ws_flag.column_dimensions[get_column_letter(idx)].width = w

    # 4. Sheet: Manager Insights
    ws_mgr = wb.create_sheet("Manager Insights")
    ws_mgr.append(
        ["Training Centre", "Total Trainees", "Verified", "Needs Review", "Failed", "Expiring <= 90 Days", "Expired"]
    )
    _style_header(ws_mgr, 7, bg_hex="1D4ED8")

    centres: Dict[str, Dict[str, int]] = {}
    for r in results:
        centre = r.location.strip() if r.location.strip() else "Unknown / Missing"
        bucket = centres.setdefault(
            centre,
            {"total": 0, "verified": 0, "review": 0, "failed": 0, "exp90": 0, "expired": 0},
        )
        bucket["total"] += 1
        if r.check_status == "Verified":
            bucket["verified"] += 1
        elif r.check_status == "Needs review":
            bucket["review"] += 1
        else:
            bucket["failed"] += 1

        exp_dt = parse_date_ddmmyyyy(r.licence_expiry_date)
        assess_dt = parse_date_ddmmyyyy(r.assessment_date)
        ref_dt = max(assess_dt, ref_today) if assess_dt else ref_today
        if exp_dt:
            if (assess_dt and exp_dt <= assess_dt) or exp_dt <= ref_today:
                bucket["expired"] += 1
            elif 0 < (exp_dt - ref_dt).days <= LICENCE_EXPIRY_WARNING_DAYS:
                bucket["exp90"] += 1

    for centre, stats in sorted(centres.items()):
        ws_mgr.append(
            [
                centre,
                stats["total"],
                stats["verified"],
                stats["review"],
                stats["failed"],
                stats["exp90"],
                stats["expired"],
            ]
        )

    for idx, w in enumerate([22, 16, 12, 14, 10, 20, 12], start=1):
        ws_mgr.column_dimensions[get_column_letter(idx)].width = w

    # Embedded BarChart: Expiring <= 90 Days & Total by Training Centre
    if len(centres) > 0:
        chart = BarChart()
        chart.type = "col"
        chart.title = "Trainees & Licences Expiring <= 90 Days by Centre"
        chart.y_axis.title = "Count"
        chart.x_axis.title = "Training Centre"
        data_ref = Reference(ws_mgr, min_col=6, max_col=7, min_row=1, max_row=len(centres) + 1)
        cats_ref = Reference(ws_mgr, min_col=1, min_row=2, max_row=len(centres) + 1)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        chart.width = 16
        chart.height = 10
        ws_mgr.add_chart(chart, "A" + str(len(centres) + 4))

    wb.save(out_path)
    return out_path


def generate_flagged_answers_excel(
    results: List[TraineeRecordResult],
    out_path: Path = OUTPUT_DIR / "Flagged_Answers_List.xlsx",
    gt_path: Path = GROUND_TRUTH_PATH,
) -> Path:
    """Create Deliverable 4: Flagged answers list with Form #, Field, Extracted, Reason, Expected."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    gt_by_sr: Dict[int, Dict[str, str]] = {}
    if gt_path.exists():
        gt_df = load_ground_truth_df(gt_path)
        for _, row in gt_df.iterrows():
            gt_by_sr[int(float(row["Sr No"]))] = {c: str(row.get(c, "")).strip() for c in row.index}

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Flagged Answers"
    headers = [
        "Form Number",
        "Record ID",
        "Field Name",
        "Extracted Value",
        "Flag Status",
        "Reason for Flagging",
        "Expected Value (Ground Truth)",
    ]
    ws.append(headers)
    _style_header(ws, len(headers), bg_hex="991B1B")

    for r in results:
        gt_row = gt_by_sr.get(r.sr_no, {})
        row_dict = r.to_excel_row()
        flagged_any = False
        for field_name, f_status in r.field_statuses.items():
            if f_status != "Verified":
                flagged_any = True
                ws.append(
                    [
                        r.sr_no,
                        r.record_id,
                        field_name,
                        row_dict.get(field_name, "") or "<EMPTY>",
                        f_status,
                        r.field_reasons.get(field_name, r.reason),
                        gt_row.get(field_name, ""),
                    ]
                )
        if not flagged_any and r.check_status != "Verified":
            ws.append(
                [
                    r.sr_no,
                    r.record_id,
                    "Document Level",
                    "-",
                    r.check_status,
                    r.reason,
                    gt_row.get("Check Status", ""),
                ]
            )

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:G{max(2, ws.max_row)}"
    for idx, w in enumerate([13, 12, 20, 24, 15, 52, 26], start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    wb.save(out_path)
    return out_path
