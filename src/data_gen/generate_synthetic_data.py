"""Generate 20 fictional trainee records (60 synthetic documents) and ground-truth Excel."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src.config import EXCEL_COLUMNS, GROUND_TRUTH_PATH, SYNTHETIC_DOCS_DIR
from src.utils.privacy import mask_aadhaar

FONTS_DIR = Path("C:/Windows/Fonts")


def _load_font(candidates: List[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in candidates:
        path = FONTS_DIR / name
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


@dataclass
class SyntheticTraineeSpec:
    sr_no: int
    record_id: str
    condition: str
    location: str
    name_form: str
    name_aadhaar: str
    name_dl: str
    aadhaar_raw: str
    dob_form: str
    dob_aadhaar: str
    dob_dl: str
    gender: str
    phone: str
    assessment_date: str
    licence_number_form: str
    licence_number_dl: str
    licence_type: str
    licence_expiry_date: str
    expected_status: str
    expected_reason: str
    blur_form: bool = False
    tilt_form_deg: float = 0.0
    tilt_aadhaar_deg: float = 0.0
    handwritten_form: bool = False
    handwritten_font: str = "segoesc.ttf"
    add_noise: bool = False
    missing_form_field: str = ""


def build_20_fictional_records() -> List[SyntheticTraineeSpec]:
    """Create 20 completely fictional trainee specifications covering clean + edge cases."""
    records: List[SyntheticTraineeSpec] = [
        # 1-7: Clean printed records
        SyntheticTraineeSpec(
            sr_no=1, record_id="REC-01", condition="Clean",
            location="Pune",
            name_form="Aarav Deshmukh", name_aadhaar="Aarav Deshmukh", name_dl="Aarav Deshmukh",
            aadhaar_raw="901234560101", dob_form="14-05-1992", dob_aadhaar="14-05-1992", dob_dl="14-05-1992",
            gender="Male", phone="9820110101", assessment_date="10-11-2026",
            licence_number_form="MH1220180045101", licence_number_dl="MH1220180045101",
            licence_type="HMV", licence_expiry_date="18-09-2030",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=2, record_id="REC-02", condition="Clean",
            location="Nagpur",
            name_form="Priya Kulkarni", name_aadhaar="Priya Kulkarni", name_dl="Priya Kulkarni",
            aadhaar_raw="901234560102", dob_form="22-08-1995", dob_aadhaar="22-08-1995", dob_dl="22-08-1995",
            gender="Female", phone="9820110102", assessment_date="11-11-2026",
            licence_number_form="MH3120190023402", licence_number_dl="MH3120190023402",
            licence_type="LMV-TR", licence_expiry_date="15-06-2029",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=3, record_id="REC-03", condition="Clean",
            location="Jaipur",
            name_form="Vikram Rathore", name_aadhaar="Vikram Rathore", name_dl="Vikram Rathore",
            aadhaar_raw="901234560103", dob_form="03-11-1988", dob_aadhaar="03-11-1988", dob_dl="03-11-1988",
            gender="Male", phone="9820110103", assessment_date="12-11-2026",
            licence_number_form="RJ1420160089103", licence_number_dl="RJ1420160089103",
            licence_type="TRANS", licence_expiry_date="30-11-2028",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=4, record_id="REC-04", condition="Clean",
            location="Indore",
            name_form="Sneha Chouhan", name_aadhaar="Sneha Chouhan", name_dl="Sneha Chouhan",
            aadhaar_raw="901234560104", dob_form="19-02-1994", dob_aadhaar="19-02-1994", dob_dl="19-02-1994",
            gender="Female", phone="8765110104", assessment_date="14-11-2026",
            licence_number_form="MP0920200011204", licence_number_dl="MP0920200011204",
            licence_type="LMV", licence_expiry_date="10-04-2031",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=5, record_id="REC-05", condition="Clean",
            location="Lucknow",
            name_form="Arjun Tiwari", name_aadhaar="Arjun Tiwari", name_dl="Arjun Tiwari",
            aadhaar_raw="901234560105", dob_form="07-07-1990", dob_aadhaar="07-07-1990", dob_dl="07-07-1990",
            gender="Male", phone="7890110105", assessment_date="15-11-2026",
            licence_number_form="UP3220170055605", licence_number_dl="UP3220170055605",
            licence_type="HTV", licence_expiry_date="22-08-2028",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=6, record_id="REC-06", condition="Clean",
            location="Ahmedabad",
            name_form="Kavita Patel", name_aadhaar="Kavita Patel", name_dl="Kavita Patel",
            aadhaar_raw="901234560106", dob_form="29-09-1991", dob_aadhaar="29-09-1991", dob_dl="29-09-1991",
            gender="Female", phone="9901110106", assessment_date="16-11-2026",
            licence_number_form="GJ0120180077106", licence_number_dl="GJ0120180077106",
            licence_type="HPMV", licence_expiry_date="01-12-2029",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        SyntheticTraineeSpec(
            sr_no=7, record_id="REC-07", condition="Clean",
            location="Bengaluru",
            name_form="Manish Gowda", name_aadhaar="Manish Gowda", name_dl="Manish Gowda",
            aadhaar_raw="901234560107", dob_form="11-01-1987", dob_aadhaar="11-01-1987", dob_dl="11-01-1987",
            gender="Male", phone="9741110107", assessment_date="17-11-2026",
            licence_number_form="KA0120150034107", licence_number_dl="KA0120150034107",
            licence_type="HGMV", licence_expiry_date="09-07-2028",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed",
        ),
        # 8: Clean documents, DL expiring within 90 days (Nagpur)
        SyntheticTraineeSpec(
            sr_no=8, record_id="REC-08", condition="Expiring within 90 days",
            location="Nagpur",
            name_form="Deepak Shinde", name_aadhaar="Deepak Shinde", name_dl="Deepak Shinde",
            aadhaar_raw="901234560108", dob_form="15-03-1989", dob_aadhaar="15-03-1989", dob_dl="15-03-1989",
            gender="Male", phone="9822110108", assessment_date="18-11-2026",
            licence_number_form="MH3120170091208", licence_number_dl="MH3120170091208",
            licence_type="HMV", licence_expiry_date="20-01-2027",
            expected_status="Needs review", expected_reason="Licence expires within 90 days (20-01-2027)",
        ),
        # 9: Mandatory Case 1 - Blurry document
        SyntheticTraineeSpec(
            sr_no=9, record_id="REC-09", condition="Blurry document",
            location="Chennai",
            name_form="Karthik Subramanian", name_aadhaar="Karthik Subramanian", name_dl="Karthik Subramanian",
            aadhaar_raw="901234560109", dob_form="04-06-1993", dob_aadhaar="04-06-1993", dob_dl="04-06-1993",
            gender="Male", phone="9840110109", assessment_date="19-11-2026",
            licence_number_form="TN0120190041109", licence_number_dl="TN0120190041109",
            licence_type="TRANS", licence_expiry_date="15-10-2029",
            expected_status="Needs review", expected_reason="Blurry application form / low OCR confidence requires human verification",
            blur_form=True,
        ),
        # 10: Mandatory Case 2 - Tilted document (should be rescued by deskew)
        SyntheticTraineeSpec(
            sr_no=10, record_id="REC-10", condition="Tilted document",
            location="Pune",
            name_form="Rohan Joshi", name_aadhaar="Rohan Joshi", name_dl="Rohan Joshi",
            aadhaar_raw="901234560110", dob_form="25-12-1991", dob_aadhaar="25-12-1991", dob_dl="25-12-1991",
            gender="Male", phone="9823110110", assessment_date="20-11-2026",
            licence_number_form="MH1420180066110", licence_number_dl="MH1420180066110",
            licence_type="HMV", licence_expiry_date="12-08-2030",
            expected_status="Verified", expected_reason="All validations and cross-document checks passed after deskewing",
            tilt_form_deg=12.5, tilt_aadhaar_deg=-8.0,
        ),
        # 11: Mandatory Case 3 - Handwritten document
        SyntheticTraineeSpec(
            sr_no=11, record_id="REC-11", condition="Handwritten document",
            location="Lucknow",
            name_form="Neha Verma", name_aadhaar="Neha Verma", name_dl="Neha Verma",
            aadhaar_raw="901234560111", dob_form="16-04-1996", dob_aadhaar="16-04-1996", dob_dl="16-04-1996",
            gender="Female", phone="9415110111", assessment_date="21-11-2026",
            licence_number_form="UP3220210018111", licence_number_dl="UP3220210018111",
            licence_type="LMV", licence_expiry_date="28-02-2031",
            expected_status="Needs review", expected_reason="Handwritten form entries have uncertain OCR confidence",
            handwritten_form=True, handwritten_font="segoesc.ttf",
        ),
        # 12: Second Handwritten document (different handwriting style)
        SyntheticTraineeSpec(
            sr_no=12, record_id="REC-12", condition="Handwritten cursive form",
            location="Indore",
            name_form="Sanjay Solanki", name_aadhaar="Sanjay Solanki", name_dl="Sanjay Solanki",
            aadhaar_raw="901234560112", dob_form="08-10-1986", dob_aadhaar="08-10-1986", dob_dl="08-10-1986",
            gender="Male", phone="9826110112", assessment_date="22-11-2026",
            licence_number_form="MP0920170039112", licence_number_dl="MP0920170039112",
            licence_type="TRANS", licence_expiry_date="14-05-2029",
            expected_status="Needs review", expected_reason="Handwritten form entries have uncertain OCR confidence",
            handwritten_form=True, handwritten_font="BRADHITC.TTF",
        ),
        # 13: Mandatory Case 4 - Name mismatch across documents
        SyntheticTraineeSpec(
            sr_no=13, record_id="REC-13", condition="Name mismatch",
            location="Jaipur",
            name_form="Suresh Kumar Yadav", name_aadhaar="Suresh K Yadav", name_dl="Suresh Kumar Verma",
            aadhaar_raw="901234560113", dob_form="10-08-1990", dob_aadhaar="10-08-1990", dob_dl="10-08-1990",
            gender="Male", phone="9414110113", assessment_date="23-11-2026",
            licence_number_form="RJ1420180072113", licence_number_dl="RJ1420180072113",
            licence_type="HMV", licence_expiry_date="05-09-2029",
            expected_status="Needs review", expected_reason="Name spelling mismatch across Form, Aadhaar, and Driving Licence",
        ),
        # 14: Expired Licence (Failed)
        SyntheticTraineeSpec(
            sr_no=14, record_id="REC-14", condition="Expired licence",
            location="Ahmedabad",
            name_form="Harish Parmar", name_aadhaar="Harish Parmar", name_dl="Harish Parmar",
            aadhaar_raw="901234560114", dob_form="02-02-1985", dob_aadhaar="02-02-1985", dob_dl="02-02-1985",
            gender="Male", phone="9898110114", assessment_date="24-11-2026",
            licence_number_form="GJ0120140022114", licence_number_dl="GJ0120140022114",
            licence_type="HTV", licence_expiry_date="15-08-2025",
            expected_status="Failed", expected_reason="Driving licence expired on 15-08-2025 before assessment date",
        ),
        # 15: Licence expiring within 90 days (Pune)
        SyntheticTraineeSpec(
            sr_no=15, record_id="REC-15", condition="Expiring within 90 days",
            location="Pune",
            name_form="Meera Bhosale", name_aadhaar="Meera Bhosale", name_dl="Meera Bhosale",
            aadhaar_raw="901234560115", dob_form="27-07-1993", dob_aadhaar="27-07-1993", dob_dl="27-07-1993",
            gender="Female", phone="9820110115", assessment_date="25-11-2026",
            licence_number_form="MH1220180054115", licence_number_dl="MH1220180054115",
            licence_type="PSV", licence_expiry_date="10-01-2027",
            expected_status="Needs review", expected_reason="Licence expires within 90 days (10-01-2027)",
        ),
        # 16: Invalid Phone Number (Failed)
        SyntheticTraineeSpec(
            sr_no=16, record_id="REC-16", condition="Invalid phone number",
            location="Bengaluru",
            name_form="Ramesh Shetty", name_aadhaar="Ramesh Shetty", name_dl="Ramesh Shetty",
            aadhaar_raw="901234560116", dob_form="13-09-1990", dob_aadhaar="13-09-1990", dob_dl="13-09-1990",
            gender="Male", phone="5432110116", assessment_date="26-11-2026",
            licence_number_form="KA0120190083116", licence_number_dl="KA0120190083116",
            licence_type="HMV", licence_expiry_date="19-11-2029",
            expected_status="Failed", expected_reason="Invalid phone number: must be 10 digits starting with 6, 7, 8, or 9",
        ),
        # 17: Missing Location field on Form (Needs review)
        SyntheticTraineeSpec(
            sr_no=17, record_id="REC-17", condition="Missing location field",
            location="Chennai",
            name_form="Ananya Natarajan", name_aadhaar="Ananya Natarajan", name_dl="Ananya Natarajan",
            aadhaar_raw="901234560117", dob_form="21-05-1995", dob_aadhaar="21-05-1995", dob_dl="21-05-1995",
            gender="Female", phone="9841110117", assessment_date="27-11-2026",
            licence_number_form="TN0120200049117", licence_number_dl="TN0120200049117",
            licence_type="LMV-TR", licence_expiry_date="20-07-2030",
            expected_status="Needs review", expected_reason="Missing required field: Location",
            missing_form_field="location",
        ),
        # 18: Date of Birth mismatch between Form and Aadhaar (Needs review)
        SyntheticTraineeSpec(
            sr_no=18, record_id="REC-18", condition="DOB mismatch",
            location="Jaipur",
            name_form="Gaurav Meena", name_aadhaar="Gaurav Meena", name_dl="Gaurav Meena",
            aadhaar_raw="901234560118", dob_form="14-05-1989", dob_aadhaar="14-05-1991", dob_dl="14-05-1989",
            gender="Male", phone="9413110118", assessment_date="28-11-2026",
            licence_number_form="RJ1420170062118", licence_number_dl="RJ1420170062118",
            licence_type="TRANS", licence_expiry_date="18-01-2027",
            expected_status="Needs review", expected_reason="Date of birth mismatch between Application Form and Aadhaar; Licence expires within 90 days",
        ),
        # 19: Invalid Driving Licence format (Failed)
        SyntheticTraineeSpec(
            sr_no=19, record_id="REC-19", condition="Invalid DL format",
            location="Nagpur",
            name_form="Kiran Meshram", name_aadhaar="Kiran Meshram", name_dl="Kiran Meshram",
            aadhaar_raw="901234560119", dob_form="06-11-1992", dob_aadhaar="06-11-1992", dob_dl="06-11-1992",
            gender="Other", phone="9823110119", assessment_date="29-11-2026",
            licence_number_form="DL99XYZ123", licence_number_dl="DL99XYZ123",
            licence_type="HMV", licence_expiry_date="15-03-2030",
            expected_status="Failed", expected_reason="Invalid Indian driving licence number format",
        ),
        # 20: Future assessment date + noisy scan (Failed)
        SyntheticTraineeSpec(
            sr_no=20, record_id="REC-20", condition="Future assessment date + scan noise",
            location="Lucknow",
            name_form="Vivek Mishra", name_aadhaar="Vivek Mishra", name_dl="Vivek Mishra",
            aadhaar_raw="901234560120", dob_form="18-01-1990", dob_aadhaar="18-01-1990", dob_dl="18-01-1990",
            gender="Male", phone="9450110120", assessment_date="25-01-2027",
            licence_number_form="UP3220180071120", licence_number_dl="UP3220180071120",
            licence_type="HMV", licence_expiry_date="30-10-2029",
            expected_status="Failed", expected_reason="Assessment date 25-01-2027 cannot be in the future",
            add_noise=True,
        ),
    ]
    return records


def _apply_tilt(img: Image.Image, angle_deg: float) -> Image.Image:
    """Rotate image on a neutral scanner background without clipping corners."""
    if abs(angle_deg) < 0.1:
        return img
    return img.rotate(angle_deg, expand=True, fillcolor=(238, 240, 244), resample=Image.Resampling.BICUBIC)


def _apply_noise(img: Image.Image, seed: int) -> Image.Image:
    """Add realistic light scanner speckle noise."""
    rng = np.random.default_rng(seed)
    arr = np.array(img, dtype=np.int16)
    noise = rng.normal(0, 10, arr.shape).astype(np.int16)
    noisy = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(noisy)


def _render_application_form(spec: SyntheticTraineeSpec, out_path: Path) -> None:
    """Render a realistic DB Skills Driver Training Application Form PNG."""
    width, height = 1100, 1450
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(["arialbd.ttf", "calibrib.ttf"], 30)
    sub_font = _load_font(["arial.ttf", "calibri.ttf"], 20)
    label_font = _load_font(["arialbd.ttf", "calibrib.ttf"], 23)
    if spec.handwritten_form:
        val_font = _load_font([spec.handwritten_font, "segoesc.ttf", "Inkfree.ttf"], 27)
        val_color = (22, 48, 125)
    else:
        val_font = _load_font(["arial.ttf", "calibri.ttf"], 24)
        val_color = (15, 23, 42)
    stamp_font = _load_font(["arialbd.ttf"], 16)

    # Header banner
    draw.rectangle([40, 35, width - 40, 155], fill=(24, 58, 105))
    draw.text((70, 58), "DB SKILLS - DRIVER TRAINING & ASSESSMENT APPLICATION", fill=(255, 255, 255), font=title_font)
    draw.text((70, 106), "SYNTHETIC TEST DOCUMENT - FOR INTERNSHIP ASSESSMENT ONLY", fill=(253, 224, 71), font=sub_font)

    # Outer border
    draw.rectangle([40, 170, width - 40, height - 60], outline=(100, 116, 139), width=2)

    aadhaar_spaced = f"{spec.aadhaar_raw[:4]} {spec.aadhaar_raw[4:8]} {spec.aadhaar_raw[8:]}"
    loc_val = "" if spec.missing_form_field == "location" else spec.location

    rows: List[Tuple[str, str]] = [
        ("Sr No", str(spec.sr_no)),
        ("Training Centre Location", loc_val),
        ("Applicant Full Name", spec.name_form),
        ("Aadhaar Number", aadhaar_spaced),
        ("Date of Birth", spec.dob_form),
        ("Gender", spec.gender),
        ("Phone Number", spec.phone),
        ("Assessment Date", spec.assessment_date),
        ("Driving Licence Number", spec.licence_number_form),
        ("Licence Type", spec.licence_type),
        ("Licence Expiry Date", spec.licence_expiry_date),
    ]

    rng = random.Random(spec.sr_no + 100)
    y = 210
    row_h = 92
    for label, value in rows:
        # Label box
        draw.rectangle([70, y, 450, y + 66], fill=(241, 245, 249), outline=(148, 163, 184), width=2)
        draw.text((88, y + 18), f"{label} :", fill=(30, 41, 59), font=label_font)

        # Value box
        draw.rectangle([450, y, width - 70, y + 66], fill=(255, 255, 255), outline=(148, 163, 184), width=2)
        if value:
            jitter_x = rng.randint(-3, 5) if spec.handwritten_form else 0
            jitter_y = rng.randint(-3, 4) if spec.handwritten_form else 0
            draw.text((472 + jitter_x, y + 16 + jitter_y), value, fill=val_color, font=val_font)
        y += row_h

    # Footer declaration
    draw.line([70, 1255, width - 70, 1255], fill=(148, 163, 184), width=2)
    draw.text(
        (70, 1278),
        "Declaration: Synthetic fictional trainee record generated for automated OCR verification testing.",
        fill=(71, 85, 105),
        font=stamp_font,
    )
    draw.text((70, 1320), f"Record Ref: {spec.record_id}", fill=(71, 85, 105), font=stamp_font)

    if spec.blur_form:
        # Realistic camera defocus + slight contrast reduction
        img = img.filter(ImageFilter.GaussianBlur(radius=4.8))
        arr = np.array(img, dtype=np.float32)
        arr = arr * 0.72 + 55.0
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    if spec.add_noise:
        img = _apply_noise(img, seed=spec.sr_no * 17)

    if abs(spec.tilt_form_deg) > 0.1:
        img = _apply_tilt(img, spec.tilt_form_deg)

    img.save(out_path, format="PNG")


def _render_aadhaar_card(spec: SyntheticTraineeSpec, out_path: Path) -> None:
    """Render a clearly synthetic Aadhaar-style sample ID card."""
    width, height = 960, 580
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    header_font = _load_font(["arialbd.ttf"], 25)
    sub_font = _load_font(["arialbd.ttf"], 16)
    label_font = _load_font(["arialbd.ttf"], 23)
    val_font = _load_font(["arial.ttf"], 23)
    num_font = _load_font(["arialbd.ttf"], 34)

    # Tricolor-inspired synthetic card header (clearly marked non-govt test sample)
    draw.rectangle([20, 20, width - 20, height - 20], outline=(71, 85, 105), width=3)
    draw.rectangle([20, 20, width - 20, 62], fill=(234, 88, 12))
    draw.rectangle([20, 62, width - 20, 106], fill=(248, 250, 252))
    draw.rectangle([20, 106, width - 20, 126], fill=(22, 163, 74))

    draw.text((48, 28), "SYNTHETIC SAMPLE IDENTITY CARD - NOT A GOVT DOCUMENT", fill=(255, 255, 255), font=sub_font)
    draw.text((48, 70), "AADHAAR TEST SAMPLE (FICTIONAL DATA)", fill=(15, 23, 42), font=header_font)

    # Synthetic avatar placeholder
    draw.rectangle([50, 160, 230, 380], fill=(226, 232, 240), outline=(100, 116, 139), width=2)
    draw.ellipse([105, 195, 175, 265], fill=(148, 163, 184))
    draw.rectangle([80, 278, 200, 360], fill=(148, 163, 184))

    # Fields
    draw.text((265, 170), "Name:", fill=(51, 65, 85), font=label_font)
    draw.text((415, 170), spec.name_aadhaar, fill=(15, 23, 42), font=val_font)

    draw.text((265, 230), "DOB:", fill=(51, 65, 85), font=label_font)
    draw.text((415, 230), spec.dob_aadhaar, fill=(15, 23, 42), font=val_font)

    draw.text((265, 290), "Gender:", fill=(51, 65, 85), font=label_font)
    draw.text((415, 290), spec.gender, fill=(15, 23, 42), font=val_font)

    draw.text((265, 350), "Centre:", fill=(51, 65, 85), font=label_font)
    draw.text((415, 350), spec.location, fill=(15, 23, 42), font=val_font)

    # Aadhaar Number footer
    draw.line([50, 420, width - 50, 420], fill=(203, 213, 225), width=2)
    aadhaar_spaced = f"{spec.aadhaar_raw[:4]} {spec.aadhaar_raw[4:8]} {spec.aadhaar_raw[8:]}"
    draw.text((250, 448), f"Aadhaar No: {aadhaar_spaced}", fill=(15, 23, 42), font=num_font)
    draw.text((50, 520), "SYNTHETIC TEST DOCUMENT - DB SKILLS", fill=(100, 116, 139), font=sub_font)

    if abs(spec.tilt_aadhaar_deg) > 0.1:
        img = _apply_tilt(img, spec.tilt_aadhaar_deg)

    img.save(out_path, format="PNG")


def _render_driving_licence(spec: SyntheticTraineeSpec, out_path: Path) -> None:
    """Render a clearly synthetic Driving Licence sample card."""
    width, height = 960, 580
    img = Image.new("RGB", (width, height), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)

    header_font = _load_font(["arialbd.ttf"], 25)
    sub_font = _load_font(["arialbd.ttf"], 16)
    label_font = _load_font(["arialbd.ttf"], 23)
    val_font = _load_font(["arial.ttf"], 23)

    draw.rectangle([20, 20, width - 20, height - 20], outline=(30, 64, 175), width=3)
    draw.rectangle([20, 20, width - 20, 105], fill=(30, 64, 175))
    draw.text((45, 30), "SYNTHETIC DRIVING LICENCE SAMPLE (FICTIONAL)", fill=(255, 255, 255), font=header_font)
    draw.text((45, 68), "NOT AN OFFICIAL GOVERNMENT LICENCE - DB SKILLS TEST DATA", fill=(253, 224, 71), font=sub_font)

    fields = [
        ("DL No", spec.licence_number_dl),
        ("Name", spec.name_dl),
        ("DOB", spec.dob_dl),
        ("Licence Type", spec.licence_type),
        ("Valid Till", spec.licence_expiry_date),
        ("Issue Centre", spec.location),
    ]

    y = 140
    for lbl, val in fields:
        draw.text((55, y), f"{lbl}:", fill=(30, 41, 59), font=label_font)
        draw.text((290, y), val, fill=(15, 23, 42), font=val_font)
        y += 62

    draw.text((55, 520), f"Synthetic Sample ID: {spec.record_id}", fill=(100, 116, 139), font=sub_font)
    img.save(out_path, format="PNG")


def write_ground_truth_excel(specs: List[SyntheticTraineeSpec], out_path: Path = GROUND_TRUTH_PATH) -> None:
    """Write the ground-truth answer sheet Excel workbook."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ground Truth"

    headers = EXCEL_COLUMNS + ["Test Condition"]
    ws.append(headers)

    header_fill = PatternFill("solid", fgColor="1E3A8A")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for spec in specs:
        row = [
            spec.sr_no,
            "" if spec.missing_form_field == "location" else spec.location,
            spec.name_form,
            mask_aadhaar(spec.aadhaar_raw),
            spec.dob_form,
            spec.gender,
            spec.phone,
            spec.assessment_date,
            spec.licence_number_form,
            spec.licence_type,
            spec.licence_expiry_date,
            spec.expected_status,
            spec.expected_reason,
            spec.condition,
        ]
        ws.append(row)

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:N{len(specs) + 1}"

    widths = [8, 14, 24, 18, 15, 10, 15, 16, 20, 14, 18, 16, 48, 28]
    for idx, w in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = w

    wb.save(out_path)


def generate_all(output_dir: Path = SYNTHETIC_DOCS_DIR, gt_path: Path = GROUND_TRUTH_PATH) -> List[SyntheticTraineeSpec]:
    """Generate all 20 synthetic records (60 images) and ground truth workbook."""
    specs = build_20_fictional_records()
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for spec in specs:
        rec_dir = output_dir / spec.record_id
        rec_dir.mkdir(parents=True, exist_ok=True)
        form_path = rec_dir / "application_form.png"
        aadhaar_path = rec_dir / "aadhaar_card.png"
        dl_path = rec_dir / "driving_licence.png"

        _render_application_form(spec, form_path)
        _render_aadhaar_card(spec, aadhaar_path)
        _render_driving_licence(spec, dl_path)

        entry = asdict(spec)
        entry["aadhaar_masked"] = mask_aadhaar(spec.aadhaar_raw)
        del entry["aadhaar_raw"]
        manifest.append(entry)

    write_ground_truth_excel(specs, gt_path)
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return specs


if __name__ == "__main__":
    generated = generate_all()
    print(f"Generated {len(generated)} trainee records ({len(generated) * 3} documents) in {SYNTHETIC_DOCS_DIR}")
    print(f"Ground truth written to {GROUND_TRUTH_PATH}")
