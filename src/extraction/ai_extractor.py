"""Approach 2: AI/Contextual Layout-Aware Structured JSON Extractor + Optional Masked LLM."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import requests
from rapidfuzz import fuzz

from src.config import setup_logging
from src.models import DocumentExtraction, FieldTrace, OCRDocumentResult, OCRLine
from src.utils.privacy import mask_text_pii

logger = setup_logging("ai_extractor")

# Semantic prototype labels for fuzzy intent matching
FIELD_PROTOTYPES: Dict[str, List[str]] = {
    "sr_no": ["sr no", "serial number", "s no"],
    "location": ["training centre location", "centre", "issue centre", "location"],
    "name": ["applicant full name", "full name", "candidate name", "name"],
    "aadhaar_number": ["aadhaar number", "aadhaar no", "uidai number", "aadhar"],
    "date_of_birth": ["date of birth", "dob", "birth date"],
    "gender": ["gender", "sex"],
    "phone_number": ["phone number", "mobile number", "contact number", "phone", "mobile"],
    "assessment_date": ["assessment date", "test date", "exam date"],
    "licence_number": ["driving licence number", "dl no", "licence number", "license number"],
    "licence_type": ["licence type", "class of vehicle", "cov", "vehicle class"],
    "licence_expiry_date": ["licence expiry date", "valid till", "validity", "expiry date"],
}

ALL_PROTOTYPES = [p for plist in FIELD_PROTOTYPES.values() for p in plist]


def _box_bounds(bbox: List[List[float]]) -> Tuple[float, float, float, float, float, float]:
    """Return (x1, y1, x2, y2, cx, cy) for an OCR line bounding box."""
    if not bbox:
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    xs = [pt[0] for pt in bbox]
    ys = [pt[1] for pt in bbox]
    x1, x2 = min(xs), max(xs)
    y1, y2 = min(ys), max(ys)
    return x1, y1, x2, y2, (x1 + x2) / 2.0, (y1 + y2) / 2.0


def _match_field_intent(text: str) -> Tuple[Optional[str], float]:
    """Match a noisy OCR label string to one of our semantic field keys via RapidFuzz."""
    cleaned = re.sub(r"[^a-zA-Z\s]", " ", text).lower().strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or len(cleaned) < 2:
        return None, 0.0

    best_field: Optional[str] = None
    best_score = 0.0
    for field_key, protos in FIELD_PROTOTYPES.items():
        for proto in protos:
            score = fuzz.ratio(cleaned, proto)
            if score > best_score:
                best_score = score
                best_field = field_key
    if best_score >= 70.0:
        return best_field, best_score / 100.0
    return None, 0.0


def _is_any_label(text: str) -> bool:
    field_key, score = _match_field_intent(text)
    if field_key and score >= 0.78:
        return True
    low = text.lower()
    return any(tok in low for tok in ("synthetic", "declaration", "record ref", "db skills"))


def _split_inline_label_value(text: str) -> Tuple[str, str]:
    """Split 'Aadhaar No: 9012 3456 0101' or 'Name: Aarav Deshmukh' into (label, value)."""
    if ":" in text:
        left, right = text.split(":", 1)
        return left.strip(), right.strip()
    # Handle OCR missing colon (e.g., 'AadhaarNo 9012 3456 0101')
    m = re.match(
        r"^(Aadhaar\s*No\.?|DL\s*No\.?|DOB|Name|Gender|Centre|Valid\s*Till|Licence\s*Type)\s+(.+)$",
        text.strip(),
        flags=re.IGNORECASE,
    )
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return text.strip(), ""


def _fix_spaced_ocr_name(name: str) -> str:
    """Insert space in merged OCR names like 'AaravDeshmukh' or 'Suresh KYadav'."""
    if not name:
        return name
    fixed = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    fixed = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", fixed)
    return re.sub(r"\s+", " ", fixed).strip()


def extract_with_contextual_layout(ocr_doc: OCRDocumentResult) -> DocumentExtraction:
    """Extract structured JSON using 2D bounding-box geometry + fuzzy label semantics."""
    t0 = time.perf_counter()
    lines = ocr_doc.lines
    fields: Dict[str, FieldTrace] = {}
    raw_json: Dict[str, Any] = {}

    if not lines:
        return DocumentExtraction(
            doc_type=ocr_doc.doc_type,
            fields=fields,
            raw_json=raw_json,
            processing_time_sec=round(time.perf_counter() - t0, 5),
        )

    line_boxes = [(line, _box_bounds(line.bbox)) for line in lines]

    for idx, (label_line, lbox) in enumerate(line_boxes):
        lx1, ly1, lx2, ly2, lcx, lcy = lbox
        label_part, inline_val = _split_inline_label_value(label_line.text)

        matched_field, intent_score = _match_field_intent(label_part)
        if not matched_field:
            continue

        # Case A: Inline value present on the same line (e.g. 'AadhaarNo: 9012 3456 0101')
        if inline_val and not _is_any_label(inline_val):
            cleaned_val = _fix_spaced_ocr_name(inline_val) if matched_field == "name" else inline_val
            if matched_field not in fields or label_line.confidence > fields[matched_field].confidence:
                fields[matched_field] = FieldTrace(
                    value=cleaned_val,
                    source_doc=ocr_doc.doc_type,
                    confidence=round(label_line.confidence, 4),
                    method="ai_contextual_layout",
                    raw_snippet=label_line.text,
                )
                raw_json[matched_field] = cleaned_val
            continue

        # Case B: Find spatial neighbour on the SAME horizontal row to the RIGHT of label
        best_candidate: Optional[OCRLine] = None
        best_dist = 1e9
        row_tolerance = max(28.0, (ly2 - ly1) * 1.1)

        for cand_idx, (cand_line, cbox) in enumerate(line_boxes):
            if cand_idx == idx:
                continue
            cx1, cy1, cx2, cy2, ccx, ccy = cbox
            if abs(ccy - lcy) <= row_tolerance and cx1 > lx1 + 40:
                if _is_any_label(cand_line.text):
                    continue
                dist = cx1 - lx2
                if dist < best_dist:
                    best_dist = dist
                    best_candidate = cand_line

        if best_candidate is not None:
            val_text = best_candidate.text.strip()
            if matched_field == "name":
                val_text = _fix_spaced_ocr_name(val_text)
            fields[matched_field] = FieldTrace(
                value=val_text,
                source_doc=ocr_doc.doc_type,
                confidence=round(best_candidate.confidence, 4),
                method="ai_contextual_layout",
                raw_snippet=f"{label_line.text} | {val_text}",
            )
            raw_json[matched_field] = val_text

    elapsed = round(time.perf_counter() - t0, 5)
    return DocumentExtraction(
        doc_type=ocr_doc.doc_type,
        fields=fields,
        raw_json=raw_json,
        processing_time_sec=elapsed,
    )


def extract_with_masked_llm_if_configured(
    ocr_doc: OCRDocumentResult,
    api_key: Optional[str] = None,
    base_url: str = "https://api.openai.com/v1/chat/completions",
    model: str = "gpt-4o-mini",
) -> Optional[DocumentExtraction]:
    """Optional online LLM structured JSON extractor with mandatory PII masking before transmission."""
    key = api_key or os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return None

    t0 = time.perf_counter()
    # Strictly mask Aadhaar and Phone before transmitting any text externally
    safe_text = mask_text_pii(ocr_doc.raw_text)
    prompt = (
        "Extract the following JSON keys from this Indian driver training document text. "
        "Return ONLY valid JSON with empty string for missing values; never invent values.\n"
        "Keys: sr_no, location, name, aadhaar_number, date_of_birth, gender, "
        "phone_number, assessment_date, licence_number, licence_type, licence_expiry_date.\n\n"
        f"Document ({ocr_doc.doc_type}):\n{safe_text}"
    )

    try:
        resp = requests.post(
            base_url,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "response_format": {"type": "json_object"},
            },
            timeout=15,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        fields: Dict[str, FieldTrace] = {}
        for k, v in parsed.items():
            if v:
                fields[k] = FieldTrace(
                    value=str(v).strip(),
                    source_doc=ocr_doc.doc_type,
                    confidence=round(ocr_doc.avg_confidence, 4),
                    method="ai_masked_llm",
                    raw_snippet=str(v).strip(),
                )
        return DocumentExtraction(
            doc_type=ocr_doc.doc_type,
            fields=fields,
            raw_json=parsed,
            processing_time_sec=round(time.perf_counter() - t0, 5),
        )
    except Exception as exc:
        logger.warning("Masked LLM fallback skipped due to error: %s", exc)
        return None
