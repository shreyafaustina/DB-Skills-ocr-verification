"""Shared data models for OCR output, structured extraction, validation, and reporting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class OCRLine:
    """Single recognized text line with bounding box and confidence [0.0, 1.0]."""

    text: str
    confidence: float
    bbox: List[List[float]] = field(default_factory=list)


@dataclass
class OCRDocumentResult:
    """Result of running an OCR engine on a single document image/PDF page."""

    doc_type: str  # "form", "aadhaar", "dl"
    file_path: str
    engine: str
    raw_text: str
    lines: List[OCRLine] = field(default_factory=list)
    avg_confidence: float = 0.0
    min_confidence: float = 0.0
    processing_time_sec: float = 0.0
    quality_metrics: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class FieldTrace:
    """Extracted value with source document, OCR confidence, and extraction method."""

    value: str = ""
    source_doc: str = ""
    confidence: float = 0.0
    method: str = ""
    raw_snippet: str = ""


@dataclass
class DocumentExtraction:
    """Structured fields extracted from a single document."""

    doc_type: str
    fields: Dict[str, FieldTrace] = field(default_factory=dict)
    raw_json: Dict[str, Any] = field(default_factory=dict)
    processing_time_sec: float = 0.0


@dataclass
class TraineeRecordResult:
    """Final verified & validated output for a single trainee across 3 documents."""

    sr_no: int
    record_id: str
    location: str = ""
    name: str = ""
    aadhaar_number_masked: str = ""
    aadhaar_number_raw: str = ""  # Kept internally only; never exported to Excel/logs
    date_of_birth: str = ""
    gender: str = ""
    phone_number: str = ""
    assessment_date: str = ""
    licence_number: str = ""
    licence_type: str = ""
    licence_expiry_date: str = ""
    check_status: str = "Needs review"
    reason: str = ""
    field_statuses: Dict[str, str] = field(default_factory=dict)
    field_reasons: Dict[str, str] = field(default_factory=dict)
    field_sources: Dict[str, FieldTrace] = field(default_factory=dict)
    cross_doc_values: Dict[str, Dict[str, str]] = field(default_factory=dict)
    ocr_results: Dict[str, OCRDocumentResult] = field(default_factory=dict)
    needs_review_fields: List[str] = field(default_factory=list)
    failed_fields: List[str] = field(default_factory=list)

    def to_excel_row(self) -> Dict[str, Any]:
        """Return exact 13 physical columns in the required assessment order."""
        return {
            "Sr No": self.sr_no,
            "Location": self.location,
            "Name": self.name,
            "Aadhaar Number": self.aadhaar_number_masked,
            "Date of Birth": self.date_of_birth,
            "Gender": self.gender,
            "Phone Number": self.phone_number,
            "Assessment Date": self.assessment_date,
            "Licence Number": self.licence_number,
            "Licence Type": self.licence_type,
            "Licence Expiry Date": self.licence_expiry_date,
            "Check Status": self.check_status,
            "Reason": self.reason,
        }
