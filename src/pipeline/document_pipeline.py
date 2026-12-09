"""End-to-end modular document processing pipeline for single or batch trainee records."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from src.config import SYNTHETIC_DOCS_DIR, setup_logging
from src.extraction.ai_extractor import extract_with_contextual_layout
from src.extraction.hybrid_extractor import extract_hybrid
from src.extraction.rule_extractor import extract_with_rules
from src.models import DocumentExtraction, OCRDocumentResult, TraineeRecordResult
from src.ocr.ocr_engine import run_ocr
from src.utils.privacy import sanitize_record_for_log
from src.validation.cross_verifier import verify_and_validate_record

logger = setup_logging("document_pipeline")

ExtractorFn = Callable[[OCRDocumentResult], DocumentExtraction]


def _get_extractor(method: str) -> ExtractorFn:
    if method == "rule":
        return extract_with_rules
    if method == "ai":
        return extract_with_contextual_layout
    if method == "hybrid":
        return extract_hybrid
    raise ValueError(f"Unknown extraction method: {method}")


def process_single_trainee(
    sr_no: int,
    record_id: str,
    form_path: Optional[str | Path] = None,
    aadhaar_path: Optional[str | Path] = None,
    dl_path: Optional[str | Path] = None,
    ocr_engine: str = "rapidocr",
    extraction_method: str = "hybrid",
    apply_preprocessing: bool = True,
    today: Optional[date] = None,
) -> TraineeRecordResult:
    """Process one trainee's 3 documents through preprocessing, OCR, extraction, and verification."""
    extractor = _get_extractor(extraction_method)
    doc_paths = {"form": form_path, "aadhaar": aadhaar_path, "dl": dl_path}

    ocr_results: Dict[str, OCRDocumentResult] = {}
    extractions: Dict[str, DocumentExtraction] = {}

    for doc_type, path in doc_paths.items():
        if not path:
            continue
        ocr_res = run_ocr(
            path,
            doc_type=doc_type,
            engine_name=ocr_engine,
            apply_preprocessing=apply_preprocessing,
        )
        ocr_results[doc_type] = ocr_res
        extractions[doc_type] = extractor(ocr_res)

    result = verify_and_validate_record(
        sr_no=sr_no,
        record_id=record_id,
        ocr_results=ocr_results,
        extractions=extractions,
        today=today,
    )
    logger.info(
        "Processed %s -> status=%s | %s",
        record_id,
        result.check_status,
        sanitize_record_for_log(result.to_excel_row()),
    )
    return result


def discover_record_folders(base_dir: Path = SYNTHETIC_DOCS_DIR) -> List[Tuple[int, str, Path, Path, Path]]:
    """Discover REC-XX folders in numeric order without reading any ground-truth files."""
    if not base_dir.exists():
        return []
    folders = sorted(
        [p for p in base_dir.iterdir() if p.is_dir() and re.match(r"REC-\d+", p.name)],
        key=lambda p: int(re.search(r"\d+", p.name).group()),
    )
    discovered = []
    for idx, folder in enumerate(folders, start=1):
        form_p = _find_doc(folder, "application_form")
        aadhaar_p = _find_doc(folder, "aadhaar_card")
        dl_p = _find_doc(folder, "driving_licence")
        discovered.append((idx, folder.name, form_p, aadhaar_p, dl_p))
    return discovered


def _find_doc(folder: Path, stem: str) -> Optional[Path]:
    for ext in (".png", ".jpg", ".jpeg", ".pdf"):
        candidate = folder / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


def process_batch(
    base_dir: Path = SYNTHETIC_DOCS_DIR,
    ocr_engine: str = "rapidocr",
    extraction_method: str = "hybrid",
    apply_preprocessing: bool = True,
    today: Optional[date] = None,
) -> List[TraineeRecordResult]:
    """Process all discovered trainee folders in batch mode."""
    records = discover_record_folders(base_dir)
    results: List[TraineeRecordResult] = []
    for sr_no, rec_id, form_p, aadhaar_p, dl_p in records:
        res = process_single_trainee(
            sr_no=sr_no,
            record_id=rec_id,
            form_path=form_p,
            aadhaar_path=aadhaar_p,
            dl_path=dl_p,
            ocr_engine=ocr_engine,
            extraction_method=extraction_method,
            apply_preprocessing=apply_preprocessing,
            today=today,
        )
        results.append(res)
    return results
