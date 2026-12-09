"""Hybrid Information Extractor combining Rule-Based and Contextual Layout-Aware JSON extractors."""

from __future__ import annotations

import time
from typing import Dict

from src.extraction.ai_extractor import extract_with_contextual_layout
from src.extraction.rule_extractor import extract_with_rules
from src.models import DocumentExtraction, FieldTrace, OCRDocumentResult


def extract_hybrid(ocr_doc: OCRDocumentResult) -> DocumentExtraction:
    """Fuse contextual layout extraction (primary) with deterministic regex fallback."""
    t0 = time.perf_counter()
    ai_res = extract_with_contextual_layout(ocr_doc)
    rule_res = extract_with_rules(ocr_doc)

    merged_fields: Dict[str, FieldTrace] = {}
    merged_json: Dict[str, str] = {}

    all_keys = set(ai_res.fields.keys()) | set(rule_res.fields.keys())
    for key in all_keys:
        ai_trace = ai_res.fields.get(key)
        rule_trace = rule_res.fields.get(key)

        if ai_trace and ai_trace.value:
            # Prefer 2D layout-aware extraction because it prevents blank-row bleed
            chosen = FieldTrace(
                value=ai_trace.value,
                source_doc=ai_trace.source_doc,
                confidence=ai_trace.confidence,
                method="hybrid(layout+rule)" if (rule_trace and rule_trace.value == ai_trace.value) else "hybrid(layout)",
                raw_snippet=ai_trace.raw_snippet,
            )
            merged_fields[key] = chosen
            merged_json[key] = chosen.value
        elif rule_trace and rule_trace.value:
            chosen = FieldTrace(
                value=rule_trace.value,
                source_doc=rule_trace.source_doc,
                confidence=rule_trace.confidence,
                method="hybrid(rule_fallback)",
                raw_snippet=rule_trace.raw_snippet,
            )
            merged_fields[key] = chosen
            merged_json[key] = chosen.value

    return DocumentExtraction(
        doc_type=ocr_doc.doc_type,
        fields=merged_fields,
        raw_json=merged_json,
        processing_time_sec=round(time.perf_counter() - t0, 5),
    )
