"""Field-level validation rules for the 12 required DB Skills assessment fields."""

from __future__ import annotations

import re
from datetime import date
from typing import Dict, Tuple

from src.config import (
    LICENCE_EXPIRY_WARNING_DAYS,
    OCR_CONFIDENCE_THRESHOLD,
    VALID_GENDERS,
    VALID_LICENCE_CLASSES,
    get_today,
)
from src.utils.date_utils import format_date_ddmmyyyy, parse_date_ddmmyyyy
from src.utils.privacy import mask_aadhaar

# Indian Driving Licence format:
# 2-letter State code + 2-digit RTO code + 4-digit issue year (19xx/20xx) + 7 digits (total 15 chars),
# allowing optional spaces or hyphens in raw text.
INDIAN_DL_REGEX = re.compile(r"^[A-Z]{2}\d{2}(19|20)\d{2}\d{7}$")


def normalize_dl_number(raw: str | None) -> str:
    """Normalize hyphens/spaces in DL numbers while preserving uppercase letters and digits."""
    if not raw:
        return ""
    return re.sub(r"[\s\-/]+", "", str(raw).strip().upper())


def normalize_gender(raw: str | None) -> str:
    """Normalize common case variations of Male/Female/Other without guessing."""
    if not raw:
        return ""
    cleaned = str(raw).strip().capitalize()
    if cleaned in {"M", "Male"}:
        return "Male"
    if cleaned in {"F", "Female"}:
        return "Female"
    if cleaned in {"O", "Other"}:
        return "Other"
    return str(raw).strip()


def validate_aadhaar(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate 12-digit Aadhaar and return (status, masked_value, reason)."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing Aadhaar number"
    digits = re.sub(r"\D", "", str(raw))
    masked = mask_aadhaar(digits)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", masked, f"Low OCR confidence ({confidence:.2f}) on Aadhaar number"
    if len(digits) != 12:
        return "Failed", masked, f"Invalid Aadhaar number length ({len(digits)} digits; expected 12)"
    if digits[0] in {"0", "1"}:
        return "Failed", masked, "Invalid Aadhaar number (cannot start with 0 or 1)"
    return "Verified", masked, ""


def validate_phone(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate 10-digit Indian mobile number starting with 6, 7, 8, or 9."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing phone number"
    digits = re.sub(r"\D", "", str(raw))
    # Handle optional +91 or 0 prefix cleanly
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", digits or str(raw).strip(), f"Low OCR confidence ({confidence:.2f}) on phone number"
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        return (
            "Failed",
            digits or str(raw).strip(),
            "Invalid phone number: must be 10 digits starting with 6, 7, 8, or 9",
        )
    return "Verified", digits, ""


def validate_gender(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate Gender is Male, Female, or Other."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing gender"
    norm = normalize_gender(raw)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", norm, f"Low OCR confidence ({confidence:.2f}) on gender"
    if norm not in VALID_GENDERS:
        return "Failed", norm, f"Invalid gender '{norm}': expected Male, Female, or Other"
    return "Verified", norm, ""


def validate_dob(raw: str | None, confidence: float, today: date | None = None) -> Tuple[str, str, str]:
    """Validate Date of Birth in DD-MM-YYYY and plausible driver age (>= 18)."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing date of birth"
    ref_today = today or get_today()
    parsed = parse_date_ddmmyyyy(raw)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        formatted = format_date_ddmmyyyy(raw)
        return "Needs review", formatted, f"Low OCR confidence ({confidence:.2f}) on date of birth"
    if parsed is None:
        return "Failed", str(raw).strip(), f"Invalid date of birth format '{raw}' (expected DD-MM-YYYY)"
    if parsed >= ref_today:
        return "Failed", parsed.strftime("%d-%m-%Y"), "Date of birth cannot be today or in the future"
    age_years = (ref_today - parsed).days / 365.25
    if age_years < 18 or age_years > 90:
        return "Failed", parsed.strftime("%d-%m-%Y"), f"Implausible trainee age ({int(age_years)} years)"
    return "Verified", parsed.strftime("%d-%m-%Y"), ""


def validate_assessment_date(raw: str | None, confidence: float, today: date | None = None) -> Tuple[str, str, str]:
    """Validate Assessment Date (DD-MM-YYYY) and ensure it is not in the future."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing assessment date"
    ref_today = today or get_today()
    parsed = parse_date_ddmmyyyy(raw)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", format_date_ddmmyyyy(raw), f"Low OCR confidence ({confidence:.2f}) on assessment date"
    if parsed is None:
        return "Failed", str(raw).strip(), f"Invalid assessment date '{raw}' (expected DD-MM-YYYY)"
    if parsed > ref_today:
        return (
            "Failed",
            parsed.strftime("%d-%m-%Y"),
            f"Assessment date {parsed.strftime('%d-%m-%Y')} cannot be in the future",
        )
    return "Verified", parsed.strftime("%d-%m-%Y"), ""


def validate_licence_number(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate Indian driving licence format."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing driving licence number"
    norm = normalize_dl_number(raw)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", norm, f"Low OCR confidence ({confidence:.2f}) on licence number"
    if not INDIAN_DL_REGEX.fullmatch(norm):
        return (
            "Failed",
            norm,
            f"Invalid Indian driving licence number format '{norm}'",
        )
    return "Verified", norm, ""


def validate_licence_type(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate against official Indian driving licence classes."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing licence type"
    norm = str(raw).strip().upper().replace(" ", "")
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", norm, f"Low OCR confidence ({confidence:.2f}) on licence type"
    # Support comma/slash separated multi-class endorsements like "MCWG, LMV"
    tokens = [tok.strip() for tok in re.split(r"[,/&]+", norm) if tok.strip()]
    invalid = [tok for tok in tokens if tok not in VALID_LICENCE_CLASSES]
    if invalid or not tokens:
        return "Failed", norm, f"Invalid licence class '{norm}'"
    return "Verified", ", ".join(tokens), ""


def validate_licence_expiry(
    raw_expiry: str | None,
    raw_assessment: str | None,
    confidence: float,
    today: date | None = None,
) -> Tuple[str, str, str]:
    """Validate licence expiry > assessment date and flag expired or <=90 days remaining."""
    if not raw_expiry or not str(raw_expiry).strip():
        return "Needs review", "", "Missing licence expiry date"
    ref_today = today or get_today()
    expiry = parse_date_ddmmyyyy(raw_expiry)
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", format_date_ddmmyyyy(raw_expiry), f"Low OCR confidence ({confidence:.2f}) on licence expiry date"
    if expiry is None:
        return "Failed", str(raw_expiry).strip(), f"Invalid licence expiry date '{raw_expiry}' (expected DD-MM-YYYY)"

    formatted = expiry.strftime("%d-%m-%Y")
    assessment = parse_date_ddmmyyyy(raw_assessment)
    reference_dt = assessment if assessment else ref_today

    if assessment and expiry <= assessment:
        return "Failed", formatted, f"Driving licence expired on {formatted} (not after assessment date {assessment.strftime('%d-%m-%Y')})"
    if expiry <= ref_today:
        return "Failed", formatted, f"Driving licence expired on {formatted}"

    days_to_expiry = (expiry - reference_dt).days
    if days_to_expiry <= LICENCE_EXPIRY_WARNING_DAYS:
        return (
            "Needs review",
            formatted,
            f"Driving licence expires within {LICENCE_EXPIRY_WARNING_DAYS} days ({formatted}; {days_to_expiry} days remaining)",
        )
    return "Verified", formatted, ""


def validate_location(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate training centre location is present and clear."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing required field: Location"
    val = str(raw).strip()
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", val, f"Low OCR confidence ({confidence:.2f}) on Location"
    if len(val) < 2:
        return "Failed", val, f"Invalid Location '{val}'"
    return "Verified", val, ""


def validate_name(raw: str | None, confidence: float) -> Tuple[str, str, str]:
    """Validate applicant name is present, alphabetic, and clearly extracted."""
    if not raw or not str(raw).strip():
        return "Needs review", "", "Missing applicant name"
    val = re.sub(r"\s+", " ", str(raw).strip())
    if confidence < OCR_CONFIDENCE_THRESHOLD:
        return "Needs review", val, f"Low OCR confidence ({confidence:.2f}) on Name"
    if not re.fullmatch(r"[A-Za-z.\s']{2,80}", val):
        return "Needs review", val, f"Uncertain characters in extracted Name '{val}'"
    return "Verified", val, ""
