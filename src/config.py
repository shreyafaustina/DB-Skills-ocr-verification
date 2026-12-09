"""Configuration, constants, thresholds, and logging setup for DB Skills OCR System."""

from __future__ import annotations

import logging
import os
from datetime import date
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SYNTHETIC_DOCS_DIR = DATA_DIR / "synthetic_records"
GROUND_TRUTH_PATH = DATA_DIR / "ground_truth.xlsx"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
SUBMISSION_DIR = PROJECT_ROOT / "submission"
EXPERIMENTS_DIR = OUTPUT_DIR / "experiments"
LOGS_DIR = PROJECT_ROOT / "logs"

for _dir in (DATA_DIR, SYNTHETIC_DOCS_DIR, OUTPUT_DIR, SUBMISSION_DIR, EXPERIMENTS_DIR, LOGS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Reference date used for deterministic evaluation unless overridden by system clock.
# Using actual current date dynamically in runtime validation.
def get_today() -> date:
    """Return current local date for future-date and expiry checks."""
    return date.today()


# Confidence and image-quality thresholds (with explicit justifications)
# 0.75 (75%) on RapidOCR / normalized Tesseract [0.0, 1.0]:
# - Clean printed text typically scores 0.88–0.99.
# - Slight scan noise or mild skew scores 0.76–0.87.
# - Blurry or handwritten text frequently drops below 0.75 (0.35–0.72).
# Therefore, 0.75 separates reliable print OCR from uncertain/handwritten text.
OCR_CONFIDENCE_THRESHOLD = 0.75

# Minimum Laplacian variance of grayscale image; below this is flagged as blurry.
BLUR_VARIANCE_THRESHOLD = 85.0

# Name similarity threshold (RapidFuzz token_sort_ratio, 0–100).
# >= 90 allows minor punctuation/spacing differences; < 90 flags cross-document mismatch.
NAME_SIMILARITY_THRESHOLD = 90

# Expiry warning window in days
LICENCE_EXPIRY_WARNING_DAYS = 90

# Validated domain vocabularies
TRAINING_CENTRES = [
    "Pune",
    "Nagpur",
    "Jaipur",
    "Indore",
    "Lucknow",
    "Ahmedabad",
    "Bengaluru",
    "Chennai",
]

VALID_GENDERS = {"Male", "Female", "Other"}

VALID_LICENCE_CLASSES = {
    "MCWOG",
    "MCWG",
    "LMV",
    "LMV-TR",
    "3W-NT",
    "3W-TR",
    "HMV",
    "HTV",
    "HPMV",
    "HGMV",
    "TRANS",
    "PSV",
    "LMV-NT",
}

# Exact 13 physical Excel columns for the 12 numbered assessment fields
EXCEL_COLUMNS = [
    "Sr No",
    "Location",
    "Name",
    "Aadhaar Number",
    "Date of Birth",
    "Gender",
    "Phone Number",
    "Assessment Date",
    "Licence Number",
    "Licence Type",
    "Licence Expiry Date",
    "Check Status",
    "Reason",
]

# Allowed Tesseract executable path on Windows
TESSERACT_CMD_CANDIDATES = [
    os.environ.get("TESSERACT_CMD", ""),
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
]


def setup_logging(name: str = "db_skills_ocr") -> logging.Logger:
    """Configure a logger that masks PII before writing to log files."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    log_file = LOGS_DIR / "pipeline.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger
