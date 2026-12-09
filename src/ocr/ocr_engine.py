"""Unified OCR wrapper for RapidOCR (PaddleOCR ONNX) and Tesseract OCR."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
import pytesseract
from rapidocr_onnxruntime import RapidOCR

from src.config import TESSERACT_CMD_CANDIDATES, setup_logging
from src.models import OCRDocumentResult, OCRLine
from src.preprocessing.image_processor import load_document_images, preprocess_image

logger = setup_logging("ocr_engine")

_RAPID_OCR_SINGLETON: Optional[RapidOCR] = None


def _configure_tesseract() -> None:
    """Point pytesseract to the installed Tesseract binary if available."""
    for candidate in TESSERACT_CMD_CANDIDATES:
        if candidate and Path(candidate).exists():
            pytesseract.pytesseract.tesseract_cmd = candidate
            return


def get_rapid_ocr() -> RapidOCR:
    """Lazily initialize and cache the RapidOCR ONNX runtime."""
    global _RAPID_OCR_SINGLETON
    if _RAPID_OCR_SINGLETON is None:
        _RAPID_OCR_SINGLETON = RapidOCR()
    return _RAPID_OCR_SINGLETON


def _run_rapidocr_on_image(img_bgr: np.ndarray) -> List[OCRLine]:
    engine = get_rapid_ocr()
    raw_res, _ = engine(img_bgr)
    lines: List[OCRLine] = []
    if not raw_res:
        return lines

    for item in raw_res:
        bbox, text, conf = item
        text_clean = str(text).strip()
        if not text_clean:
            continue
        lines.append(
            OCRLine(
                text=text_clean,
                confidence=round(float(conf), 4),
                bbox=[[float(pt[0]), float(pt[1])] for pt in bbox],
            )
        )
    return lines



def _run_tesseract_on_image(img_gray_or_bgr: np.ndarray) -> List[OCRLine]:
    _configure_tesseract()
    data = pytesseract.image_to_data(
        img_gray_or_bgr,
        output_type=pytesseract.Output.DICT,
        config="--psm 3",
    )

    # Group recognized words into text lines by (block_num, par_num, line_num)
    grouped: Dict[tuple, Dict[str, list]] = {}
    n = len(data["text"])

    for i in range(n):
        word = str(data["text"][i]).strip()
        conf_raw = float(data["conf"][i])

        if not word or conf_raw < 0:
            continue

        # Remove table separator characters recognised as OCR words.
        word = word.strip("|│¦")

        # Ignore tokens that contain only separators.
        if not word:
            continue

        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        bucket = grouped.setdefault(key, {"words": [], "confs": [], "boxes": []})

        bucket["words"].append(word)
        bucket["confs"].append(conf_raw / 100.0)

        x, y, w, h = (
            data["left"][i],
            data["top"][i],
            data["width"][i],
            data["height"][i],
        )
        bucket["boxes"].append((x, y, x + w, y + h))

    lines: List[OCRLine] = []

    for bucket in grouped.values():
        if not bucket["words"]:
            continue

        x1 = min(b[0] for b in bucket["boxes"])
        y1 = min(b[1] for b in bucket["boxes"])
        x2 = max(b[2] for b in bucket["boxes"])
        y2 = max(b[3] for b in bucket["boxes"])

        bbox = [
            [float(x1), float(y1)],
            [float(x2), float(y1)],
            [float(x2), float(y2)],
            [float(x1), float(y2)],
        ]

        avg_conf = sum(bucket["confs"]) / len(bucket["confs"])

        lines.append(
            OCRLine(
                text=" ".join(bucket["words"]),
                confidence=round(avg_conf, 4),
                bbox=bbox,
            )
        )

    return lines



def run_ocr(
    file_path: str | Path,
    doc_type: str,
    engine_name: str = "rapidocr",
    apply_preprocessing: bool = True,
) -> OCRDocumentResult:
    """Run preprocessing and OCR on an image or PDF file, failing gracefully on errors."""
    t0 = time.perf_counter()
    path_str = str(file_path)
    try:
        pages = load_document_images(file_path)
        all_lines: List[OCRLine] = []
        merged_quality: Dict[str, object] = {"page_count": len(pages)}

        for page_idx, page_bgr in enumerate(pages):
            if apply_preprocessing:
                prep = preprocess_image(page_bgr)
                if page_idx == 0:
                    merged_quality.update(prep.quality_metrics)
                target_img = prep.enhanced_bgr if engine_name == "rapidocr" else prep.grayscale
            else:
                target_img = page_bgr

            if engine_name == "rapidocr":
                page_lines = _run_rapidocr_on_image(target_img)
            elif engine_name == "tesseract":
                page_lines = _run_tesseract_on_image(target_img)
            else:
                raise ValueError(f"Unsupported OCR engine: {engine_name}")
            all_lines.extend(page_lines)

        raw_text = "\n".join(line.text for line in all_lines)
        confs = [line.confidence for line in all_lines]
        avg_conf = round(sum(confs) / len(confs), 4) if confs else 0.0
        min_conf = round(min(confs), 4) if confs else 0.0
        elapsed = round(time.perf_counter() - t0, 4)

        return OCRDocumentResult(
            doc_type=doc_type,
            file_path=path_str,
            engine=engine_name,
            raw_text=raw_text,
            lines=all_lines,
            avg_confidence=avg_conf,
            min_confidence=min_conf,
            processing_time_sec=elapsed,
            quality_metrics=merged_quality,
            error=None,
        )
    except Exception as exc:
        elapsed = round(time.perf_counter() - t0, 4)
        logger.error("OCR failed for %s (%s): %s", doc_type, path_str, exc)
        return OCRDocumentResult(
            doc_type=doc_type,
            file_path=path_str,
            engine=engine_name,
            raw_text="",
            lines=[],
            avg_confidence=0.0,
            min_confidence=0.0,
            processing_time_sec=elapsed,
            quality_metrics={},
            error=str(exc),
        )
