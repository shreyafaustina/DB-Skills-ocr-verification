"""Consistent DD-MM-YYYY date parsing and formatting helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

SUPPORTED_DATE_FORMATS = (
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%d.%m.%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d-%m-%y",
    "%d/%m/%y",
)


def parse_date_ddmmyyyy(raw: str | date | datetime | None) -> Optional[date]:
    """Parse common date strings and return a datetime.date object, or None if invalid."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.date()
    if isinstance(raw, date):
        return raw

    text = str(raw).strip()
    if not text:
        return None

    # Normalize common OCR separators and whitespace
    cleaned = re.sub(r"\s+", "", text)
    for fmt in SUPPORTED_DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def format_date_ddmmyyyy(value: str | date | datetime | None) -> str:
    """Format a valid date into DD-MM-YYYY; return original string if unparseable."""
    if value is None:
        return ""
    parsed = parse_date_ddmmyyyy(value)
    if parsed is not None:
        return parsed.strftime("%d-%m-%Y")
    return str(value).strip()
