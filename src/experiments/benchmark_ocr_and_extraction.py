"""Experiments comparing OCR engines (Tesseract vs RapidOCR) and extraction methods."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from src.config import EXPERIMENTS_DIR, GROUND_TRUTH_PATH, SYNTHETIC_DOCS_DIR
from src.evaluation.evaluator import EVALUATED_FIELDS, evaluate_against_ground_truth, load_ground_truth_df
from src.ocr.ocr_engine import run_ocr
from src.pipeline.document_pipeline import discover_record_folders, process_batch


def run_ocr_engine_comparison() -> Dict[str, Any]:
    """Compare RapidOCR (PaddleOCR ONNX) vs Tesseract OCR across all 60 documents."""
    records = discover_record_folders(SYNTHETIC_DOCS_DIR)
    gt_df = load_ground_truth_df(GROUND_TRUTH_PATH)
    cond_by_sr = {int(float(r["Sr No"])): r["Test Condition"] for _, r in gt_df.iterrows()}

    engines = ["rapidocr", "tesseract"]
    summary: Dict[str, Any] = {"engines": {}}

    for engine in engines:
        t_start = time.perf_counter()
        results = process_batch(
            base_dir=SYNTHETIC_DOCS_DIR,
            ocr_engine=engine,
            extraction_method="hybrid",
            apply_preprocessing=True,
        )
        total_time = round(time.perf_counter() - t_start, 2)
        eval_res = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)

        # Subset breakdowns on Application Forms: Clean, Blurry (REC-09), Tilted (REC-10), Handwritten (REC-11, REC-12)
        confs_all = []
        subset_stats: Dict[str, Dict[str, Any]] = {}
        for rec in results:
            cond = cond_by_sr.get(rec.sr_no, "")
            form_ocr = rec.ocr_results.get("form")
            if form_ocr:
                confs_all.append(form_ocr.avg_confidence)
            if rec.sr_no in {1, 9, 10, 11, 12}:
                correct_fields = 0
                gt_row = gt_df[gt_df["Sr No"].astype(int) == rec.sr_no].iloc[0]
                row_dict = rec.to_excel_row()
                for f in EVALUATED_FIELDS:
                    if str(row_dict.get(f, "")).strip().lower() == str(gt_row.get(f, "")).strip().lower():
                        correct_fields += 1
                subset_stats[rec.record_id] = {
                    "condition": cond,
                    "form_avg_conf": form_ocr.avg_confidence if form_ocr else 0.0,
                    "form_chars_extracted": len(form_ocr.raw_text) if form_ocr else 0,
                    "fields_matching_gt": f"{correct_fields}/{len(EVALUATED_FIELDS)}",
                    "check_status": rec.check_status,
                }

        summary["engines"][engine] = {
            "total_time_sec": total_time,
            "avg_time_per_record_sec": round(total_time / len(results), 2) if results else 0.0,
            "overall_field_accuracy_pct": eval_res.overall_field_accuracy,
            "false_acceptances": len(eval_res.false_acceptances),
            "correctly_flagged": len(eval_res.correctly_flagged_reviews),
            "field_metrics": eval_res.field_metrics,
            "avg_form_confidence": round(sum(confs_all) / len(confs_all), 4) if confs_all else 0.0,
            "key_cases": subset_stats,
        }

    return summary


def run_extraction_comparison() -> Dict[str, Any]:
    """Compare Rule-Based vs AI/Contextual Layout vs Hybrid extraction using RapidOCR."""
    methods = ["rule", "ai", "hybrid"]
    summary: Dict[str, Any] = {"methods": {}}

    # Pre-run RapidOCR once per document so extraction timing is isolated and fair
    from src.extraction.ai_extractor import extract_with_contextual_layout
    from src.extraction.hybrid_extractor import extract_hybrid
    from src.extraction.rule_extractor import extract_with_rules
    from src.validation.cross_verifier import verify_and_validate_record

    records = discover_record_folders(SYNTHETIC_DOCS_DIR)
    cached_ocr = []
    for sr_no, rec_id, form_p, aadhaar_p, dl_p in records:
        ocr_map = {}
        for dtype, p in (("form", form_p), ("aadhaar", aadhaar_p), ("dl", dl_p)):
            if p:
                ocr_map[dtype] = run_ocr(p, dtype, engine_name="rapidocr", apply_preprocessing=True)
        cached_ocr.append((sr_no, rec_id, ocr_map))

    fn_map = {
        "rule": extract_with_rules,
        "ai": extract_with_contextual_layout,
        "hybrid": extract_hybrid,
    }

    for method in methods:
        ext_fn = fn_map[method]
        t0 = time.perf_counter()
        results = []
        for sr_no, rec_id, ocr_map in cached_ocr:
            exts = {dtype: ext_fn(ocr_doc) for dtype, ocr_doc in ocr_map.items()}
            results.append(verify_and_validate_record(sr_no, rec_id, ocr_map, exts))
        elapsed = round(time.perf_counter() - t0, 4)

        eval_res = evaluate_against_ground_truth(results, GROUND_TRUTH_PATH)
        summary["methods"][method] = {
            "extraction_and_validation_time_sec": elapsed,
            "overall_field_accuracy_pct": eval_res.overall_field_accuracy,
            "missing_extractions": len(eval_res.missing_extractions),
            "incorrect_extractions": len(eval_res.incorrect_extractions),
            "false_acceptances": len(eval_res.false_acceptances),
            "field_metrics": eval_res.field_metrics,
        }

    return summary


def run_all_benchmarks() -> Dict[str, Any]:
    """Run both OCR and Extraction benchmarks and save JSON + Markdown summaries."""
    ocr_cmp = run_ocr_engine_comparison()
    ext_cmp = run_extraction_comparison()
    combined = {"ocr_comparison": ocr_cmp, "extraction_comparison": ext_cmp}

    (EXPERIMENTS_DIR / "benchmark_results.json").write_text(
        json.dumps(combined, indent=2),
        encoding="utf-8",
    )

    md_lines = [
        "# OCR & Information Extraction Benchmark Results (Measured)",
        "",
        "## 1. OCR Engine Comparison (All 20 Records / 60 Documents)",
        "",
        "| Metric | RapidOCR (PaddleOCR ONNX) | Tesseract OCR v5.5 |",
        "|---|---:|---:|",
    ]
    r_eng = ocr_cmp["engines"]["rapidocr"]
    t_eng = ocr_cmp["engines"]["tesseract"]
    md_lines.extend(
        [
            f"| Overall Field Accuracy (%) | {r_eng['overall_field_accuracy_pct']:.2f}% | {t_eng['overall_field_accuracy_pct']:.2f}% |",
            f"| Total Time (60 docs) | {r_eng['total_time_sec']} s | {t_eng['total_time_sec']} s |",
            f"| Avg Time / Trainee (3 docs) | {r_eng['avg_time_per_record_sec']} s | {t_eng['avg_time_per_record_sec']} s |",
            f"| False Acceptances | {r_eng['false_acceptances']} | {t_eng['false_acceptances']} |",
            f"| Correctly Flagged Reviews/Fails | {r_eng['correctly_flagged']} | {t_eng['correctly_flagged']} |",
            "| Cost / Offline / Privacy | Free / 100% Offline / Local | Free / 100% Offline / Local |",
            "",
            "## 2. Information Extraction Comparison (Using RapidOCR)",
            "",
            "| Metric | Rule-Based (Regex) | AI/Contextual Layout (JSON) | Hybrid (Layout + Rule) |",
            "|---|---:|---:|---:|",
        ]
    )
    m_rule = ext_cmp["methods"]["rule"]
    m_ai = ext_cmp["methods"]["ai"]
    m_hyb = ext_cmp["methods"]["hybrid"]
    md_lines.extend(
        [
            f"| Overall Field Accuracy (%) | {m_rule['overall_field_accuracy_pct']:.2f}% | {m_ai['overall_field_accuracy_pct']:.2f}% | {m_hyb['overall_field_accuracy_pct']:.2f}% |",
            f"| Extraction + Validation Time (20 records) | {m_rule['extraction_and_validation_time_sec']} s | {m_ai['extraction_and_validation_time_sec']} s | {m_hyb['extraction_and_validation_time_sec']} s |",
            f"| Missing Extractions | {m_rule['missing_extractions']} | {m_ai['missing_extractions']} | {m_hyb['missing_extractions']} |",
            f"| Incorrect Extractions | {m_rule['incorrect_extractions']} | {m_ai['incorrect_extractions']} | {m_hyb['incorrect_extractions']} |",
            f"| False Acceptances | {m_rule['false_acceptances']} | {m_ai['false_acceptances']} | {m_hyb['false_acceptances']} |",
            "",
        ]
    )
    (EXPERIMENTS_DIR / "benchmark_summary.md").write_text("\n".join(md_lines), encoding="utf-8")
    return combined


if __name__ == "__main__":
    res = run_all_benchmarks()
    print((EXPERIMENTS_DIR / "benchmark_summary.md").read_text(encoding="utf-8"))
