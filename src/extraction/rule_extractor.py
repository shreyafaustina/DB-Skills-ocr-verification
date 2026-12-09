"""Approach 1: Deterministic Rule-Based Regex & Keyword Information Extractor."""

from __future__ import annotations

import re
import time
from typing import Dict, List, Optional, Tuple

from src.models import DocumentExtraction, FieldTrace, OCRDocumentResult, OCRLine

# Known field labels so a blank value never accidentally captures the next row's label
KNOWN_LABEL_PREFIXES = (
    "sr no",
    "training centre location",
    "centre",
    "issue centre",
    "applicant full name",
    "name",
    "aadhaar number",
    "aadhaar no",
    "date of birth",
    "dob",
    "gender",
    "phone number",
    "mobile",
    "assessment date",
    "driving licence number",
    "dl no",
    "licence type",
    "licence expiry date",
    "valid till",
    "declaration",
    "record ref",
    "synthetic",
)


def _looks_like_label(text: str) -> bool:
    low = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
    return any(low.startswith(prefix) for prefix in KNOWN_LABEL_PREFIXES)


def _find_line_confidence(snippet: str, lines: List[OCRLine], default_conf: float) -> float:
    if not snippet:
        return default_conf
    target = snippet.strip().lower()
    for line in lines:
        if target in line.text.lower() or line.text.lower() in target:
            return line.confidence
    return default_conf



def _extract_label_value_from_lines(
    lines: List[OCRLine],
    label_patterns: List[str],
    default_conf: float,
) -> Tuple[str, float, str]:
    """Extract values from inline or next-line OCR text, ignoring table separators."""

    def clean_value(text: str) -> str:
        return re.sub(r"^[\s|│¦]+|[\s|│¦]+$", "", text).strip()

    for idx, line in enumerate(lines):
        text = line.text.strip()

        for pat in label_patterns:
            m = re.match(
                rf"^(?:{pat})\s*[:\-]?\s*(.*)$",
                text,
                flags=re.IGNORECASE,
            )

            if not m:
                continue

            inline_val = clean_value(m.group(1))

            if inline_val and not _looks_like_label(inline_val):
                return inline_val, line.confidence, text

            # Search following lines for the actual value.
            for next_idx in range(idx + 1, len(lines)):
                next_line = lines[next_idx]
                next_val = clean_value(next_line.text)

                # Ignore empty lines and separator-only lines.
                if not next_val:
                    continue

                # Do not accidentally capture the next field's label.
                if _looks_like_label(next_val):
                    break

                return (
                    next_val,
                    next_line.confidence,
                    f"{text} -> {next_line.text}",
                )

            return "", default_conf, text

    return "", 0.0, ""



def extract_with_rules(ocr_doc: OCRDocumentResult) -> DocumentExtraction:
    """Extract structured fields using strict regexes and sequential keyword rules."""
    t0 = time.perf_counter()
    lines = ocr_doc.lines
    raw_text = ocr_doc.raw_text or ""
    default_conf = ocr_doc.avg_confidence

    field_patterns: Dict[str, List[str]] = {
        "sr_no": [r"Sr\.?\s*No\.?"],
        "location": [r"Training\s*Centre\s*Location", r"Issue\s*Centre", r"Centre", r"Location"],
        "name": [r"Applicant\s*Full\s*Name", r"Full\s*Name", r"Name"],
        "aadhaar_number": [r"Aadhaar\s*Number", r"Aadhaar\s*No\.?"],
        "date_of_birth": [r"Date\s*of\s*Birth", r"DOB"],
        "gender": [r"Gender", r"Sex"],
        "phone_number": [r"Phone\s*Number", r"Mobile\s*Number", r"Mobile"],
        "assessment_date": [r"Assessment\s*Date"],
        "licence_number": [r"Driving\s*Licence\s*Number", r"DL\s*No\.?", r"Licence\s*No\.?"],
        "licence_type": [r"Licence\s*Type", r"Class\s*of\s*Vehicle", r"COV"],
        "licence_expiry_date": [r"Licence\s*Expiry\s*Date", r"Valid\s*Till", r"Expiry\s*Date"],
    }

    fields: Dict[str, FieldTrace] = {}
    raw_json: Dict[str, str] = {}

    for field_key, patterns in field_patterns.items():
        val, conf, snippet = _extract_label_value_from_lines(lines, patterns, default_conf)

        # Regex fallbacks on full raw text when line-based label match misses
        if not val and field_key == "aadhaar_number":
            m = re.search(r"Aadhaar\s*(?:No|Number)?\s*[:\-]?\s*(\d{4}\s*\d{4}\s*\d{4})", raw_text, re.IGNORECASE)
            if m:
                val = m.group(1).strip()
                conf = _find_line_confidence(val, lines, default_conf)
                snippet = m.group(0)
        elif not val and field_key == "phone_number":
            m = re.search(r"(?:Phone|Mobile)\s*(?:No|Number)?\s*[:\-]?\s*(\d{8,12})", raw_text, re.IGNORECASE)
            if m:
                val = m.group(1).strip()
                conf = _find_line_confidence(val, lines, default_conf)
                snippet = m.group(0)
        elif not val and field_key == "licence_number":
            m = re.search(r"\b([A-Z]{2}[-\s]?\d{2}[-\s]?(?:19|20)\d{2}[-\s]?\d{7})\b", raw_text)
            if m:
                val = m.group(1).strip()
                conf = _find_line_confidence(val, lines, default_conf)
                snippet = m.group(0)

        # Clean trailing colon/artifacts
        val = val.strip(" :\t")
        if val:
            fields[field_key] = FieldTrace(
                value=val,
                source_doc=ocr_doc.doc_type,
                confidence=round(float(conf), 4),
                method="rule_based",
                raw_snippet=snippet,
            )
            raw_json[field_key] = val

    elapsed = round(time.perf_counter() - t0, 5)
    return DocumentExtraction(
        doc_type=ocr_doc.doc_type,
        fields=fields,
        raw_json=raw_json,
        processing_time_sec=elapsed,
    )
