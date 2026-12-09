"""Cross-document verification and confidence-based status aggregation."""

from __future__ import annotations

import re
from datetime import date
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz

from src.config import NAME_SIMILARITY_THRESHOLD, OCR_CONFIDENCE_THRESHOLD, get_today
from src.models import DocumentExtraction, FieldTrace, OCRDocumentResult, TraineeRecordResult
from src.utils.date_utils import parse_date_ddmmyyyy
from src.utils.privacy import mask_aadhaar
from src.validation.field_validator import (
    normalize_dl_number,
    normalize_gender,
    validate_aadhaar,
    validate_assessment_date,
    validate_dob,
    validate_gender,
    validate_licence_expiry,
    validate_licence_number,
    validate_licence_type,
    validate_location,
    validate_name,
    validate_phone,
)

# Closed-set categorical tokens (e.g. 'HMV', 'LMV', 'Male') where PaddleOCR CTC
# averages ~0.64-0.74 on clean print; corroborated matches >= 0.62 are reliable.
CATEGORICAL_CORROBORATED_CONF_FLOOR = 0.62


def _names_match(n1: str, n2: str) -> bool:
    """Check whether two extracted names match, tolerating only OCR space drops."""
    s1 = re.sub(r"\s+", " ", n1.strip().lower())
    s2 = re.sub(r"\s+", " ", n2.strip().lower())
    if s1 == s2:
        return True
    if s1.replace(" ", "") == s2.replace(" ", ""):
        return True
    # Any actual character difference (e.g. 'Kumar' vs 'K' or 'Yadav' vs 'Verma') should be flagged
    ratio = fuzz.token_sort_ratio(s1, s2)
    return ratio >= 98.0


def _pick_primary_trace(
    field_key: str,
    extractions: Dict[str, DocumentExtraction],
    prefer_order: Tuple[str, ...] = ("form", "aadhaar", "dl"),
) -> FieldTrace:
    """Pick the primary FieldTrace following source priority without inventing values."""
    for doc_type in prefer_order:
        ext = extractions.get(doc_type)
        if ext and field_key in ext.fields and ext.fields[field_key].value:
            return ext.fields[field_key]
    return FieldTrace()


def _collect_cross_values(
    field_key: str,
    extractions: Dict[str, DocumentExtraction],
) -> Dict[str, str]:
    vals: Dict[str, str] = {}
    for doc_type in ("form", "aadhaar", "dl"):
        ext = extractions.get(doc_type)
        if ext and field_key in ext.fields and ext.fields[field_key].value:
            vals[doc_type] = ext.fields[field_key].value
    return vals


def verify_and_validate_record(
    sr_no: int,
    record_id: str,
    ocr_results: Dict[str, OCRDocumentResult],
    extractions: Dict[str, DocumentExtraction],
    today: Optional[date] = None,
) -> TraineeRecordResult:
    """Run field validation + cross-document verification and determine final status."""
    ref_today = today or get_today()
    result = TraineeRecordResult(sr_no=sr_no, record_id=record_id, ocr_results=ocr_results)

    reasons_review: List[str] = []
    reasons_failed: List[str] = []

    # Check document-level OCR failures or blurriness
    for doc_type in ("form", "aadhaar", "dl"):
        ocr_doc = ocr_results.get(doc_type)
        if not ocr_doc:
            reasons_review.append(f"Missing {doc_type} document")
            continue
        if ocr_doc.error:
            reasons_review.append(f"OCR error on {doc_type}: {ocr_doc.error}")
            continue
        if ocr_doc.quality_metrics.get("is_blurry"):
            bvar = ocr_doc.quality_metrics.get("blur_variance", 0.0)
            reasons_review.append(f"{doc_type.capitalize()} image is blurry (sharpness={bvar})")

    # 1. Location (Application Form is authoritative; missing on Form must be flagged)
    form_ext = extractions.get("form")
    aadhaar_ext = extractions.get("aadhaar")
    dl_ext = extractions.get("dl")

    loc_trace = form_ext.fields.get("location", FieldTrace()) if form_ext else FieldTrace()
    if not loc_trace.value:
        # Preserve cross-doc values for inspection, do NOT silently fill Form gap as Verified
        cross_locs = _collect_cross_values("location", extractions)
        result.cross_doc_values["Location"] = cross_locs
        status_loc = "Needs review"
        val_loc = ""
        reason_loc = "Missing Location on Application Form"
        if cross_locs:
            reason_loc += f" (supporting docs show: {', '.join(f'{k}={v}' for k, v in cross_locs.items())})"
    else:
        status_loc, val_loc, reason_loc = validate_location(loc_trace.value, loc_trace.confidence)
        cross_locs = _collect_cross_values("location", extractions)
        result.cross_doc_values["Location"] = cross_locs
        # Check if Form Location spelling differs from Aadhaar/DL (e.g. handwritten 'Luknow' vs 'Lucknow')
        for other_doc in ("aadhaar", "dl"):
            if other_doc in cross_locs and fuzz.ratio(val_loc.lower(), cross_locs[other_doc].lower()) < 95:
                status_loc = "Needs review"
                reason_loc = (
                    f"Location spelling mismatch: form='{val_loc}' vs {other_doc}='{cross_locs[other_doc]}'"
                )
                break
    result.location = val_loc
    result.field_statuses["Location"] = status_loc
    result.field_reasons["Location"] = reason_loc
    result.field_sources["Location"] = loc_trace

    # 2. Name (Compare across Form, Aadhaar, DL)
    name_trace = _pick_primary_trace("name", extractions)
    cross_names = _collect_cross_values("name", extractions)
    result.cross_doc_values["Name"] = cross_names
    status_name, val_name, reason_name = validate_name(name_trace.value, name_trace.confidence)
    if len(cross_names) >= 2:
        docs = list(cross_names.keys())
        mismatches = []
        base_name = cross_names[docs[0]]
        for other_doc in docs[1:]:
            if not _names_match(base_name, cross_names[other_doc]):
                mismatches.append(f"{other_doc}='{cross_names[other_doc]}'")
        if mismatches:
            status_name = "Needs review"
            reason_name = (
                f"Name spelling mismatch across documents: {docs[0]}='{base_name}', "
                + ", ".join(mismatches)
            )
    result.name = val_name
    result.field_statuses["Name"] = status_name
    result.field_reasons["Name"] = reason_name
    result.field_sources["Name"] = name_trace

    # 3. Aadhaar Number (Validate 12 digits, mask, cross-check Form vs Aadhaar)
    aadhaar_trace = _pick_primary_trace("aadhaar_number", extractions, ("form", "aadhaar"))
    cross_aadhaar = _collect_cross_values("aadhaar_number", extractions)
    result.cross_doc_values["Aadhaar Number"] = {k: mask_aadhaar(v) for k, v in cross_aadhaar.items()}
    status_aad, val_aad_masked, reason_aad = validate_aadhaar(aadhaar_trace.value, aadhaar_trace.confidence)
    if "form" in cross_aadhaar and "aadhaar" in cross_aadhaar:
        d1 = re.sub(r"\D", "", cross_aadhaar["form"])
        d2 = re.sub(r"\D", "", cross_aadhaar["aadhaar"])
        if d1 and d2 and d1 != d2:
            status_aad = "Needs review"
            reason_aad = f"Aadhaar mismatch between Form ({mask_aadhaar(d1)}) and Aadhaar card ({mask_aadhaar(d2)})"
    result.aadhaar_number_masked = val_aad_masked
    result.aadhaar_number_raw = ""  # Intentionally never retained in result object
    result.field_statuses["Aadhaar Number"] = status_aad
    result.field_reasons["Aadhaar Number"] = reason_aad
    result.field_sources["Aadhaar Number"] = aadhaar_trace

    # 4. Date of Birth (Validate & cross-check across Form, Aadhaar, DL)
    dob_trace = _pick_primary_trace("date_of_birth", extractions)
    cross_dobs = _collect_cross_values("date_of_birth", extractions)
    result.cross_doc_values["Date of Birth"] = cross_dobs
    status_dob, val_dob, reason_dob = validate_dob(dob_trace.value, dob_trace.confidence, today=ref_today)
    # Cross-doc check: if Form DOB is invalid/garbled while Aadhaar DOB is valid, treat as Needs review (OCR/handwriting error)
    if len(cross_dobs) >= 2:
        parsed_dobs = {k: parse_date_ddmmyyyy(v) for k, v in cross_dobs.items()}
        valid_dates = {k: d for k, d in parsed_dobs.items() if d is not None}
        if "form" in parsed_dobs and parsed_dobs["form"] is None and "aadhaar" in valid_dates:
            status_dob = "Needs review"
            reason_dob = (
                f"Unreadable/uncertain DOB on Form ('{cross_dobs['form']}') vs Aadhaar ('{cross_dobs['aadhaar']}')"
            )
        elif len(set(valid_dates.values())) > 1:
            status_dob = "Needs review"
            details = ", ".join(f"{k}='{v}'" for k, v in cross_dobs.items())
            reason_dob = f"Date of birth mismatch across documents ({details})"
    result.date_of_birth = val_dob
    result.field_statuses["Date of Birth"] = status_dob
    result.field_reasons["Date of Birth"] = reason_dob
    result.field_sources["Date of Birth"] = dob_trace

    # 5. Gender (Validate & corroborate across Form & Aadhaar)
    gender_trace = _pick_primary_trace("gender", extractions)
    cross_genders = _collect_cross_values("gender", extractions)
    result.cross_doc_values["Gender"] = cross_genders
    eff_gender_conf = gender_trace.confidence
    if (
        "form" in cross_genders
        and "aadhaar" in cross_genders
        and normalize_gender(cross_genders["form"]) == normalize_gender(cross_genders["aadhaar"])
        and eff_gender_conf >= CATEGORICAL_CORROBORATED_CONF_FLOOR
    ):
        eff_gender_conf = max(eff_gender_conf, OCR_CONFIDENCE_THRESHOLD)
    status_gender, val_gender, reason_gender = validate_gender(gender_trace.value, eff_gender_conf)
    if "form" in cross_genders and "aadhaar" in cross_genders:
        if normalize_gender(cross_genders["form"]) != normalize_gender(cross_genders["aadhaar"]):
            status_gender = "Needs review"
            reason_gender = f"Gender mismatch: form='{cross_genders['form']}' vs aadhaar='{cross_genders['aadhaar']}'"
    result.gender = val_gender
    result.field_statuses["Gender"] = status_gender
    result.field_reasons["Gender"] = reason_gender
    result.field_sources["Gender"] = gender_trace

    # 6. Phone Number (Application Form only)
    phone_trace = form_ext.fields.get("phone_number", FieldTrace()) if form_ext else FieldTrace()
    status_phone, val_phone, reason_phone = validate_phone(phone_trace.value, phone_trace.confidence)
    result.phone_number = val_phone
    result.field_statuses["Phone Number"] = status_phone
    result.field_reasons["Phone Number"] = reason_phone
    result.field_sources["Phone Number"] = phone_trace

    # 7. Assessment Date (Application Form only; cannot be in the future)
    assess_trace = form_ext.fields.get("assessment_date", FieldTrace()) if form_ext else FieldTrace()
    status_assess, val_assess, reason_assess = validate_assessment_date(
        assess_trace.value, assess_trace.confidence, today=ref_today
    )
    result.assessment_date = val_assess
    result.field_statuses["Assessment Date"] = status_assess
    result.field_reasons["Assessment Date"] = reason_assess
    result.field_sources["Assessment Date"] = assess_trace

    # 8. Licence Number (Form vs DL)
    lic_no_trace = _pick_primary_trace("licence_number", extractions, ("form", "dl"))
    cross_lic_no = _collect_cross_values("licence_number", extractions)
    result.cross_doc_values["Licence Number"] = cross_lic_no
    status_lic_no, val_lic_no, reason_lic_no = validate_licence_number(lic_no_trace.value, lic_no_trace.confidence)
    if "form" in cross_lic_no and "dl" in cross_lic_no:
        if normalize_dl_number(cross_lic_no["form"]) != normalize_dl_number(cross_lic_no["dl"]):
            status_lic_no = "Needs review"
            reason_lic_no = (
                f"Licence number mismatch: form='{cross_lic_no['form']}' vs dl='{cross_lic_no['dl']}'"
            )
    result.licence_number = val_lic_no
    result.field_statuses["Licence Number"] = status_lic_no
    result.field_reasons["Licence Number"] = reason_lic_no
    result.field_sources["Licence Number"] = lic_no_trace

    # 9. Licence Type (Form vs DL; corroborated closed-set category)
    lic_type_trace = _pick_primary_trace("licence_type", extractions, ("form", "dl"))
    cross_lic_type = _collect_cross_values("licence_type", extractions)
    result.cross_doc_values["Licence Type"] = cross_lic_type
    eff_type_conf = lic_type_trace.confidence
    if (
        "form" in cross_lic_type
        and "dl" in cross_lic_type
        and cross_lic_type["form"].strip().upper() == cross_lic_type["dl"].strip().upper()
        and eff_type_conf >= CATEGORICAL_CORROBORATED_CONF_FLOOR
    ):
        eff_type_conf = max(eff_type_conf, OCR_CONFIDENCE_THRESHOLD)
    status_lic_type, val_lic_type, reason_lic_type = validate_licence_type(lic_type_trace.value, eff_type_conf)
    if "form" in cross_lic_type and "dl" in cross_lic_type:
        if cross_lic_type["form"].strip().upper() != cross_lic_type["dl"].strip().upper():
            status_lic_type = "Needs review"
            reason_lic_type = (
                f"Licence type mismatch: form='{cross_lic_type['form']}' vs dl='{cross_lic_type['dl']}'"
            )
    result.licence_type = val_lic_type
    result.field_statuses["Licence Type"] = status_lic_type
    result.field_reasons["Licence Type"] = reason_lic_type
    result.field_sources["Licence Type"] = lic_type_trace

    # 10. Licence Expiry Date (Form vs DL; > Assessment Date; flag expired or <= 90 days)
    lic_exp_trace = _pick_primary_trace("licence_expiry_date", extractions, ("form", "dl"))
    cross_lic_exp = _collect_cross_values("licence_expiry_date", extractions)
    result.cross_doc_values["Licence Expiry Date"] = cross_lic_exp
    status_lic_exp, val_lic_exp, reason_lic_exp = validate_licence_expiry(
        lic_exp_trace.value, val_assess, lic_exp_trace.confidence, today=ref_today
    )
    if "form" in cross_lic_exp and "dl" in cross_lic_exp:
        d_f = parse_date_ddmmyyyy(cross_lic_exp["form"])
        d_d = parse_date_ddmmyyyy(cross_lic_exp["dl"])
        if d_f and d_d and d_f != d_d:
            status_lic_exp = "Needs review"
            reason_lic_exp = (
                f"Licence expiry date mismatch: form='{cross_lic_exp['form']}' vs dl='{cross_lic_exp['dl']}'"
            )
    result.licence_expiry_date = val_lic_exp
    result.field_statuses["Licence Expiry Date"] = status_lic_exp
    result.field_reasons["Licence Expiry Date"] = reason_lic_exp
    result.field_sources["Licence Expiry Date"] = lic_exp_trace

    # Aggregate field statuses into overall Check Status & plain-language Reason
    for field_name, f_status in result.field_statuses.items():
        f_reason = result.field_reasons.get(field_name, "")
        if f_status == "Failed":
            result.failed_fields.append(field_name)
            if f_reason:
                reasons_failed.append(f_reason)
        elif f_status == "Needs review":
            result.needs_review_fields.append(field_name)
            if f_reason:
                reasons_review.append(f_reason)

    if reasons_failed:
        result.check_status = "Failed"
        combined = reasons_failed + reasons_review
        result.reason = "; ".join(dict.fromkeys(combined))
    elif reasons_review:
        result.check_status = "Needs review"
        result.reason = "; ".join(dict.fromkeys(reasons_review))
    else:
        result.check_status = "Verified"
        deskewed = any(
            ocr_results[d].quality_metrics.get("deskew_applied")
            for d in ocr_results
        )
        if deskewed:
            result.reason = "All validations and cross-document checks passed (after deskewing)"
        else:
            result.reason = "All validations and cross-document checks passed"

    return result
