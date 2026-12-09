"""Streamlit Web Application for DB Skills OCR Document Processing & Verification."""

from __future__ import annotations

import json
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Dict, List

import pandas as pd
import streamlit as st

from src.analytics.insights import build_manager_summary
from src.analytics.nl_query import answer_natural_language_query
from src.config import (
    EXCEL_COLUMNS,
    EXPERIMENTS_DIR,
    GROUND_TRUTH_PATH,
    OCR_CONFIDENCE_THRESHOLD,
    OUTPUT_DIR,
    SYNTHETIC_DOCS_DIR,
)
from src.evaluation.evaluator import evaluate_against_ground_truth
from src.export.excel_generator import (
    generate_flagged_answers_excel,
    generate_output_workbook,
    results_to_dataframe,
)
from src.models import TraineeRecordResult
from src.pipeline.document_pipeline import process_batch, process_single_trainee
from src.utils.privacy import mask_aadhaar

st.set_page_config(
    page_title="DB Skills – OCR Form Verification System",
    page_icon="📄",
    layout="wide",
)

st.title("DB Skills – Automated Form OCR & Verification System")
st.caption(
    "Privacy-first, offline-capable document processing pipeline for driver training application forms, "
    "Aadhaar samples, and driving licences. Uncertain or conflicting fields are flagged as **Needs review** instead of guessing."
)


def _init_state() -> None:
    if "batch_results" not in st.session_state:
        st.session_state["batch_results"] = []
    if "unseen_result" not in st.session_state:
        st.session_state["unseen_result"] = None


_init_state()


def _status_badge_color(val: str) -> str:
    if val == "Verified":
        return "background-color: #dcfce7; color: #166534; font-weight: 600;"
    if val == "Needs review":
        return "background-color: #fef3c7; color: #92400e; font-weight: 600;"
    if val == "Failed":
        return "background-color: #fee2e2; color: #991b1b; font-weight: 600;"
    return ""


def _save_uploaded_to_temp(uploaded_file, target_dir: Path, prefix: str) -> Path:
    suffix = Path(uploaded_file.name).suffix or ".png"
    out = target_dir / f"{prefix}{suffix}"
    out.write_bytes(uploaded_file.getvalue())
    return out


# Sidebar Controls
with st.sidebar:
    st.header("Pipeline Settings")
    ocr_engine = st.selectbox(
        "OCR Engine",
        options=["rapidocr", "tesseract"],
        index=0,
        help="RapidOCR (PaddleOCR ONNX) is recommended based on benchmarked table & skew accuracy.",
    )
    extraction_method = st.selectbox(
        "Information Extraction",
        options=["hybrid", "ai", "rule"],
        index=0,
        help="Hybrid combines 2D contextual layout JSON extraction with regex fallback.",
    )
    apply_preproc = st.checkbox("Enable OpenCV Preprocessing (Deskew/CLAHE/Denoise)", value=True)
    st.info(f"Confidence Threshold: **{OCR_CONFIDENCE_THRESHOLD:.2f}** (below this -> Needs review)")

    if st.button("Run Batch on 20 Sample Records", type="primary", use_container_width=True):
        with st.spinner("Running 7-stage OCR & verification pipeline across 60 documents..."):
            res = process_batch(
                base_dir=SYNTHETIC_DOCS_DIR,
                ocr_engine=ocr_engine,
                extraction_method=extraction_method,
                apply_preprocessing=apply_preproc,
            )
            st.session_state["batch_results"] = res
            eval_summary = evaluate_against_ground_truth(res, GROUND_TRUTH_PATH)
            generate_output_workbook(res, OUTPUT_DIR / "Output_Records.xlsx", evaluation=eval_summary)
            generate_flagged_answers_excel(res, OUTPUT_DIR / "Flagged_Answers_List.xlsx", GROUND_TRUTH_PATH)
            (OUTPUT_DIR / "Evaluation_Report.md").write_text(eval_summary.report_markdown, encoding="utf-8")
        st.success(f"Processed {len(res)} trainee records.")


tabs = st.tabs(
    [
        "Dashboard & Results",
        "Unseen Document Mode",
        "Human Review & Correction",
        "Manager Insights",
        "Evaluation & Benchmarks",
        "Natural Language Query",
    ]
)

results: List[TraineeRecordResult] = st.session_state["batch_results"]

# ---------------- TAB 1: DASHBOARD & RESULTS ----------------
with tabs[0]:
    if not results:
        st.warning(
            "No batch results in session yet. Click **Run Batch on 20 Sample Records** in the sidebar "
            "or test a live document in **Unseen Document Mode**."
        )
    else:
        total = len(results)
        verified_n = sum(1 for r in results if r.check_status == "Verified")
        review_n = sum(1 for r in results if r.check_status == "Needs review")
        failed_n = sum(1 for r in results if r.check_status == "Failed")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Records Processed", total)
        c2.metric("Verified", verified_n)
        c3.metric("Needs Review", review_n)
        c4.metric("Failed", failed_n)

        
        df = results_to_dataframe(results)
        st.subheader("Extracted & Verified Trainee Records (13 Required Columns)")

        search_name = st.text_input(
            "Search Trainee by Name",
            placeholder="Enter full or partial trainee name..."
        )

        filtered_df = df.copy()

        if search_name.strip():
            filtered_df = df[
                df["Name"].fillna("").astype(str).str.contains(
                    search_name.strip(),
                    case=False,
                    na=False
                )
            ]

        st.caption(f"Showing {len(filtered_df)} of {len(df)} records")

        styled_df = filtered_df.style.map(
            _status_badge_color,
            subset=["Check Status"]
        )
        st.dataframe(styled_df, width="stretch", hide_index=True)


        st.subheader("Export Deliverables")
        eval_summary = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)
        out_xlsx = generate_output_workbook(results, OUTPUT_DIR / "Output_Records.xlsx", evaluation=eval_summary)
        flag_xlsx = generate_flagged_answers_excel(results, OUTPUT_DIR / "Flagged_Answers_List.xlsx", GROUND_TRUTH_PATH)

        d1, d2, d3 = st.columns(3)
        with d1:
            st.download_button(
                "Download Output Excel (.xlsx)",
                data=out_xlsx.read_bytes(),
                file_name="Output_Records.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with d2:
            st.download_button(
                "Download Flagged Records (.xlsx)",
                data=flag_xlsx.read_bytes(),
                file_name="Flagged_Answers_List.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with d3:
            st.download_button(
                "Download Evaluation Report (.md)",
                data=eval_summary.report_markdown.encode("utf-8"),
                file_name="Evaluation_Report.md",
                mime="text/markdown",
                use_container_width=True,
            )

# ---------------- TAB 2: UNSEEN DOCUMENT MODE ----------------
with tabs[1]:
    st.subheader("Unseen Document Mode (Live Interview Demonstration)")
    st.write(
        "Upload any new Application Form, Aadhaar document, and Driving Licence (PNG, JPG, JPEG, or PDF). "
        "This runs the exact same pipeline with zero hardcoded sample values."
    )
    u1, u2, u3 = st.columns(3)
    with u1:
        f_form = st.file_uploader("1. Application Form", type=["png", "jpg", "jpeg", "pdf"], key="u_form")
    with u2:
        f_aadhaar = st.file_uploader("2. Aadhaar Card", type=["png", "jpg", "jpeg", "pdf"], key="u_aadhaar")
    with u3:
        f_dl = st.file_uploader("3. Driving Licence", type=["png", "jpg", "jpeg", "pdf"], key="u_dl")

    status_cols = st.columns(3)
    status_cols[0].write(f"Form: {'Uploaded (' + f_form.name + ')' if f_form else 'Not uploaded'}")
    status_cols[1].write(f"Aadhaar: {'Uploaded (' + f_aadhaar.name + ')' if f_aadhaar else 'Not uploaded'}")
    status_cols[2].write(f"Driving Licence: {'Uploaded (' + f_dl.name + ')' if f_dl else 'Not uploaded'}")

    if st.button("Process Unseen Trainee Documents", type="primary"):
        if not (f_form or f_aadhaar or f_dl):
            st.error("Please upload at least one document to process.")
        else:
            with tempfile.TemporaryDirectory() as tmpdir:
                tdir = Path(tmpdir)
                p_form = _save_uploaded_to_temp(f_form, tdir, "form") if f_form else None
                p_aad = _save_uploaded_to_temp(f_aadhaar, tdir, "aadhaar") if f_aadhaar else None
                p_dl = _save_uploaded_to_temp(f_dl, tdir, "dl") if f_dl else None

                with st.spinner("Running preprocessing, OCR, structured extraction, and cross-verification..."):
                    unseen_res = process_single_trainee(
                        sr_no=1,
                        record_id="UNSEEN-01",
                        form_path=p_form,
                        aadhaar_path=p_aad,
                        dl_path=p_dl,
                        ocr_engine=ocr_engine,
                        extraction_method=extraction_method,
                        apply_preprocessing=apply_preproc,
                    )
                    st.session_state["unseen_result"] = unseen_res

    unseen_res: TraineeRecordResult | None = st.session_state.get("unseen_result")
    if unseen_res is not None:
        st.markdown(f"### Result Status: **{unseen_res.check_status}**")
        st.info(f"**Reason:** {unseen_res.reason}")
        st.dataframe(pd.DataFrame([unseen_res.to_excel_row()]), use_container_width=True, hide_index=True)

        with st.expander("Field-Level Traceability, Confidence & Cross-Document Details", expanded=True):
            trace_rows = []
            for fname in EXCEL_COLUMNS[1:11]:
                tr = unseen_res.field_sources.get(fname)
                trace_rows.append(
                    {
                        "Field": fname,
                        "Extracted Value": unseen_res.to_excel_row().get(fname, ""),
                        "Field Status": unseen_res.field_statuses.get(fname, ""),
                        "Source Doc": tr.source_doc if tr else "",
                        "OCR Confidence": tr.confidence if tr else 0.0,
                        "Method": tr.method if tr else "",
                        "Cross-Doc Values": json.dumps(unseen_res.cross_doc_values.get(fname, {})),
                        "Field Reason": unseen_res.field_reasons.get(fname, ""),
                    }
                )
            st.dataframe(pd.DataFrame(trace_rows), use_container_width=True, hide_index=True)

        with st.expander("Raw OCR Text & Preprocessing Quality Metrics"):
            for dtype, ocr_doc in unseen_res.ocr_results.items():
                st.markdown(f"**{dtype.upper()}** — avg_conf={ocr_doc.avg_confidence:.3f}, quality={ocr_doc.quality_metrics}")
                st.text(ocr_doc.raw_text)

# ---------------- TAB 3: HUMAN REVIEW & CORRECTION ----------------
with tabs[2]:
    st.subheader("Human-in-the-Loop Inspection & Correction")
    if not results:
        st.info("Run the batch pipeline first to inspect and correct flagged records.")
    else:
        flagged = [r for r in results if r.check_status != "Verified"]
        if not flagged:
            st.success("No flagged records require manual review.")
        else:
            options = {f"Sr {r.sr_no} ({r.record_id}) — {r.name or 'Unnamed'} [{r.check_status}]": r for r in flagged}
            sel_label = st.selectbox("Select Flagged Record", list(options.keys()))
            rec = options[sel_label]

            st.warning(f"**Flagged Reason:** {rec.reason}")
            img_cols = st.columns(3)
            for col, dtype, label in zip(img_cols, ("form", "aadhaar", "dl"), ("Application Form", "Aadhaar Card", "Driving Licence")):
                ocr_doc = rec.ocr_results.get(dtype)
                with col:
                    st.caption(label)
                    if ocr_doc and Path(ocr_doc.file_path).exists():
                        st.image(ocr_doc.file_path, use_container_width=True)

            st.markdown("#### Field Traceability & Correction")
            with st.form(f"correct_{rec.record_id}"):
                c_left, c_right = st.columns(2)
                new_loc = c_left.text_input("Location", value=rec.location)
                new_name = c_right.text_input("Name", value=rec.name)
                new_dob = c_left.text_input("Date of Birth (DD-MM-YYYY)", value=rec.date_of_birth)
                new_phone = c_right.text_input("Phone Number", value=rec.phone_number)
                new_dl = c_left.text_input("Licence Number", value=rec.licence_number)
                new_exp = c_right.text_input("Licence Expiry Date (DD-MM-YYYY)", value=rec.licence_expiry_date)
                new_status = st.selectbox(
                    "Updated Status",
                    options=["Verified", "Needs review", "Failed"],
                    index=["Verified", "Needs review", "Failed"].index(rec.check_status),
                )
                new_reason = st.text_input("Updated Reason", value=rec.reason)
                if st.form_submit_button("Apply Human Review Correction"):
                    rec.location = new_loc.strip()
                    rec.name = new_name.strip()
                    rec.date_of_birth = new_dob.strip()
                    rec.phone_number = new_phone.strip()
                    rec.licence_number = new_dl.strip()
                    rec.licence_expiry_date = new_exp.strip()
                    rec.check_status = new_status
                    rec.reason = new_reason.strip()
                    st.success(f"Updated {rec.record_id} in session.")
                    st.rerun()

# ---------------- TAB 4: MANAGER INSIGHTS ----------------
with tabs[3]:
    st.subheader("Training Centre Manager Insights")
    if not results:
        st.info("Run the batch pipeline first to generate manager analytics.")
    else:
        ins = build_manager_summary(results)
        centre_df: pd.DataFrame = ins["centre_table"]  # type: ignore[assignment]
        exp90_df: pd.DataFrame = ins["expiring_90_df"]  # type: ignore[assignment]
        flagged_fields_df: pd.DataFrame = ins["flagged_fields_df"]  # type: ignore[assignment]

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**Driving Licences Expiring <= 90 Days & Expired by Centre**")
            if not centre_df.empty:
                st.bar_chart(centre_df.set_index("Location")[["Expiring <= 90d", "Expired"]])
        with col_b:
            st.markdown("**Most Frequently Flagged Fields**")
            if not flagged_fields_df.empty:
                st.bar_chart(flagged_fields_df.set_index("Field")["Flag Count"])

        st.markdown("**Centre-Wise Summary Table**")
        st.dataframe(centre_df, use_container_width=True, hide_index=True)

        st.markdown("**Trainees with Licences Expiring Within Next 90 Days**")
        if exp90_df.empty:
            st.write("None found.")
        else:
            st.dataframe(exp90_df, use_container_width=True, hide_index=True)

# ---------------- TAB 5: EVALUATION & BENCHMARKS ----------------
with tabs[4]:
    st.subheader("Ground-Truth Evaluation & Technology Benchmarks")
    if results:
        eval_summary = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Overall Field Accuracy", f"{eval_summary.overall_field_accuracy:.2f}%")
        m2.metric("False Acceptances", len(eval_summary.false_acceptances))
        m3.metric("Correctly Flagged", len(eval_summary.correctly_flagged_reviews))
        m4.metric("Missing Extractions", len(eval_summary.missing_extractions))

        st.markdown("**Field-Wise Accuracy vs Answer Sheet**")
        st.dataframe(pd.DataFrame(eval_summary.field_metrics), use_container_width=True, hide_index=True)

        if eval_summary.biggest_mistakes:
            st.markdown("**Top Mistakes Observed**")
            for mk in eval_summary.biggest_mistakes:
                st.markdown(
                    f"- **Form #{mk.sr_no} ({mk.record_id}) – {mk.field_name}** "
                    f"[{mk.issue_category}]: Expected `{mk.expected_value}`, got `{mk.extracted_value}`. "
                    f"*Fix:* {mk.recommended_fix}"
                )

    bench_md_path = EXPERIMENTS_DIR / "benchmark_summary.md"
    if bench_md_path.exists():
        st.markdown("---")
        st.markdown(bench_md_path.read_text(encoding="utf-8"))
    else:
        st.info("Run `python -m src.experiments.benchmark_ocr_and_extraction` to populate benchmark results.")

# ---------------- TAB 6: NATURAL LANGUAGE QUERY (BONUS) ----------------
with tabs[5]:
    st.subheader("Ask Questions About Processed Records (Safe Pandas Querying)")
    if not results:
        st.info("Run the batch pipeline first to query the processed records.")
    else:
        presets = [
            "Which trainees have licences expiring within the next 90 days?",
            "How many trainees belong to each training centre?",
            "Which records require manual verification?",
            "Which trainees have expired licences?",
        ]
        p_cols = st.columns(2)
        for idx, pq in enumerate(presets):
            if p_cols[idx % 2].button(pq, use_container_width=True):
                st.session_state["nl_q_input"] = pq

        q_text = st.text_input(
            "Ask a question in plain English",
            value=st.session_state.get("nl_q_input", presets[0]),
        )
        ans_text, ans_df = answer_natural_language_query(q_text, results)
        st.markdown(ans_text)
        if not ans_df.empty:
            st.dataframe(ans_df, use_container_width=True, hide_index=True)
