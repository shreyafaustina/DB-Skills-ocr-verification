"""Privacy utilities to mask Aadhaar numbers and phone numbers across logs and APIs."""

from __future__ import annotations

import re
from typing import Any, Dict


def mask_aadhaar(value: str | None) -> str:
    """Mask a 12-digit Aadhaar number as XXXX-XXXX-1234, preserving only last 4 digits."""
    if not value:
        return ""
    digits = re.sub(r"\D", "", str(value))
    if len(digits) == 12:
        return f"XXXX-XXXX-{digits[-4:]}"
    if len(digits) >= 4:
        return f"XXXX-XXXX-{digits[-4:]}"
    return "XXXX-XXXX-XXXX"


def mask_phone(value: str | None) -> str:
    """Mask a 10-digit phone number as XXXXXX7890 for logs and external transmissions."""
    if not value:
        return ""
    digits = re.sub(r"\D", "", str(value))
    if len(digits) >= 4:
        return f"{'X' * max(0, len(digits) - 4)}{digits[-4:]}"
    return "XXXXXXXXXX"


def mask_text_pii(text: str) -> str:
    """Redact Aadhaar-like 12-digit sequences and Indian 10-digit mobile numbers in free text."""
    if not text:
        return ""
    # Mask 12-digit Aadhaar patterns (with or without spaces/hyphens)
    masked = re.sub(
        r"\b(\d{4})[-\s]?(\d{4})[-\s]?(\d{4})\b",
        r"XXXX-XXXX-\3",
        text,
    )
    # Mask 10-digit mobile numbers starting with 6-9
    masked = re.sub(
        r"\b([6-9]\d{5})(\d{4})\b",
        r"XXXXXX\2",
        masked,
    )
    return masked


def sanitize_record_for_log(record: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow copy of a record with Aadhaar and phone masked for safe logging."""
    safe = dict(record)
    if "aadhaar_number" in safe:
        safe["aadhaar_number"] = mask_aadhaar(safe.get("aadhaar_number"))
    if "Aadhaar Number" in safe:
        safe["Aadhaar Number"] = mask_aadhaar(safe.get("Aadhaar Number"))
    if "phone_number" in safe:
        safe["phone_number"] = mask_phone(safe.get("phone_number"))
    if "Phone Number" in safe:
        safe["Phone Number"] = mask_phone(safe.get("Phone Number"))
    return safe
