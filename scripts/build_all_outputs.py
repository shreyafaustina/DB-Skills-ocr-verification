"""Run end-to-end batch pipeline, evaluation, charts, and populate submission/ deliverables."""

from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from src.analytics.insights import build_manager_summary, save_manager_charts
from src.analytics.nl_query import answer_natural_language_query
from src.config import EXPERIMENTS_DIR, GROUND_TRUTH_PATH, OUTPUT_DIR, PROJECT_ROOT, SUBMISSION_DIR, SYNTHETIC_DOCS_DIR
from src.evaluation.evaluator import evaluate_against_ground_truth
from src.export.excel_generator import generate_flagged_answers_excel, generate_output_workbook
from src.pipeline.document_pipeline import process_batch


def _df_to_md(df) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return "\n".join(lines)


def main() -> None:
    today = date.today()

    results = process_batch(
        base_dir=SYNTHETIC_DOCS_DIR,
        ocr_engine="rapidocr",
        extraction_method="hybrid",
        apply_preprocessing=True,
        today=today
    )
    eval_summary = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)

    out_xlsx = generate_output_workbook(
        results,
        OUTPUT_DIR / "Output_Records.xlsx",
        evaluation=eval_summary,
        today=today,
    )
    flag_xlsx = generate_flagged_answers_excel(
        results,
        OUTPUT_DIR / "Flagged_Answers_List.xlsx",
        GROUND_TRUTH_PATH,
    )
    eval_md_path = OUTPUT_DIR / "Evaluation_Report.md"
    eval_md_path.write_text(eval_summary.report_markdown, encoding="utf-8")

    chart_path = save_manager_charts(results, OUTPUT_DIR, today=today)

    # Populate submission/ folder with Deliverables 2, 3, 4
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_xlsx, SUBMISSION_DIR / "Output_Records.xlsx")
    shutil.copy2(GROUND_TRUTH_PATH, SUBMISSION_DIR / "Answer_Sheet_Ground_Truth.xlsx")
    shutil.copy2(flag_xlsx, SUBMISSION_DIR / "Flagged_Answers_List.xlsx")
    shutil.copy2(eval_md_path, SUBMISSION_DIR / "Evaluation_Report.md")
    shutil.copy2(chart_path, SUBMISSION_DIR / "manager_insights_chart.png")

    # Save 3 NL query examples for verification
    nl_examples = [
        "Which trainees have licences expiring within the next 90 days?",
        "How many trainees belong to each training centre?",
        "Which records require manual verification?",
    ]
    nl_lines = ["# Natural Language Query Examples (Measured Output)", ""]
    for q in nl_examples:
        ans, df = answer_natural_language_query(q, results, today=today)
        nl_lines.append(f"## Q: {q}")
        nl_lines.append(ans)
        nl_lines.append("")
        nl_lines.append(_df_to_md(df) if not df.empty else "_No matching rows_")
        nl_lines.append("")
    (OUTPUT_DIR / "nl_query_examples.md").write_text("\n".join(nl_lines), encoding="utf-8")

    print(eval_summary.report_markdown)
    print(f"\nSaved deliverables to {SUBMISSION_DIR}")


if __name__ == "__main__":
    main()
