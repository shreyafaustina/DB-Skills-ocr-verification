"""Optional Bonus: Safe deterministic Natural Language Query engine over processed records."""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.config import LICENCE_EXPIRY_WARNING_DAYS, TRAINING_CENTRES, get_today
from src.models import TraineeRecordResult
from src.utils.date_utils import parse_date_ddmmyyyy


def answer_natural_language_query(
    question: str,
    results: List[TraineeRecordResult],
    today: Optional[date] = None,
) -> Tuple[str, pd.DataFrame]:
    """Answer plain-English questions deterministically using Pandas queries (never hallucinates)."""
    q = (question or "").strip().lower()
    ref_today = today or get_today()

    if not results:
        return "No processed trainee records are loaded yet.", pd.DataFrame()

    rows: List[Dict[str, object]] = []
    for r in results:
        row = r.to_excel_row()
        exp_dt = parse_date_ddmmyyyy(r.licence_expiry_date)
        assess_dt = parse_date_ddmmyyyy(r.assessment_date)
        ref_dt = max(assess_dt, ref_today) if assess_dt else ref_today
        days_to_expiry = (exp_dt - ref_dt).days if exp_dt else None
        row["_days_to_expiry"] = days_to_expiry
        row["_is_expired"] = bool(exp_dt and ((assess_dt and exp_dt <= assess_dt) or exp_dt <= ref_today))
        rows.append(row)

    df = pd.DataFrame(rows)

    # Intent 1: Expiring within 90 days
    if "90" in q or "expir" in q and ("soon" in q or "within" in q):
        sub = df[(df["_days_to_expiry"].notna()) & (df["_days_to_expiry"] > 0) & (df["_days_to_expiry"] <= LICENCE_EXPIRY_WARNING_DAYS)]
        cols = ["Sr No", "Name", "Location", "Licence Number", "Licence Expiry Date", "Check Status"]
        return (
            f"Found **{len(sub)}** trainee(s) whose driving licence expires within {LICENCE_EXPIRY_WARNING_DAYS} days.",
            sub[cols].reset_index(drop=True),
        )

    # Intent 2: Already expired licences
    if "expired" in q:
        sub = df[df["_is_expired"]]
        cols = ["Sr No", "Name", "Location", "Licence Number", "Licence Expiry Date", "Reason"]
        return (
            f"Found **{len(sub)}** trainee(s) with an already expired driving licence.",
            sub[cols].reset_index(drop=True),
        )

    # Intent 3: Count by training centre / location
    if ("how many" in q or "count" in q or "belong" in q or "each" in q) and ("centre" in q or "center" in q or "location" in q):
        summary = (
            df.assign(Location=df["Location"].replace("", "Missing / Unknown"))
            .groupby("Location", as_index=False)
            .agg(Trainee_Count=("Sr No", "count"))
            .sort_values("Trainee_Count", ascending=False)
            .reset_index(drop=True)
        )
        return "Trainee distribution grouped by training centre:", summary

    # Intent 4: Manual verification / Needs review
    if "review" in q or "manual" in q or "flag" in q or "uncertain" in q:
        sub = df[df["Check Status"] == "Needs review"]
        cols = ["Sr No", "Name", "Location", "Check Status", "Reason"]
        return (
            f"Found **{len(sub)}** record(s) marked **Needs review** for manual verification.",
            sub[cols].reset_index(drop=True),
        )

    # Intent 5: Failed records
    if "fail" in q or "invalid" in q or "error" in q:
        sub = df[df["Check Status"] == "Failed"]
        cols = ["Sr No", "Name", "Location", "Check Status", "Reason"]
        return (
            f"Found **{len(sub)}** record(s) with **Failed** validation status.",
            sub[cols].reset_index(drop=True),
        )

    # Intent 6: Verified records
    if "verified" in q or "passed" in q or "clean" in q:
        sub = df[df["Check Status"] == "Verified"]
        cols = ["Sr No", "Name", "Location", "Licence Number", "Licence Type", "Check Status"]
        return (
            f"Found **{len(sub)}** **Verified** trainee record(s).",
            sub[cols].reset_index(drop=True),
        )

    # Intent 7: Filter by specific centre name mentioned in question
    for centre in TRAINING_CENTRES:
        if centre.lower() in q:
            sub = df[df["Location"].str.lower() == centre.lower()]
            cols = ["Sr No", "Name", "Location", "Licence Number", "Licence Type", "Check Status", "Reason"]
            return (
                f"Found **{len(sub)}** trainee(s) at **{centre}** training centre.",
                sub[cols].reset_index(drop=True),
            )

    return (
        "Supported queries include: licences expiring within 90 days, expired licences, "
        "trainees per training centre, records requiring manual verification, failed records, "
        "verified records, or filtering by a training centre name (e.g., Pune, Nagpur, Jaipur).",
        df[["Sr No", "Location", "Name", "Check Status", "Reason"]].reset_index(drop=True),
    )
