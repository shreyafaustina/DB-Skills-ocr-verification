"""Manager insights computations and matplotlib visual charts."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import LICENCE_EXPIRY_WARNING_DAYS, OUTPUT_DIR, get_today
from src.models import TraineeRecordResult
from src.utils.date_utils import parse_date_ddmmyyyy


def build_manager_summary(
    results: List[TraineeRecordResult],
    today: Optional[date] = None,
) -> Dict[str, object]:
    """Compute manager-ready operational tables from processed TraineeRecordResult items."""
    ref_today = today or get_today()
    centre_rows: List[Dict[str, object]] = []
    expiring_90_rows: List[Dict[str, object]] = []
    flagged_field_counts: Dict[str, int] = {}

    for r in results:
        centre = r.location.strip() if r.location.strip() else "Missing / Unknown"
        exp_dt = parse_date_ddmmyyyy(r.licence_expiry_date)
        assess_dt = parse_date_ddmmyyyy(r.assessment_date)
        ref_dt = max(assess_dt, ref_today) if assess_dt else ref_today

        is_expired = False
        is_exp_90 = False
        days_left = None
        if exp_dt:
            if (assess_dt and exp_dt <= assess_dt) or exp_dt <= ref_today:
                is_expired = True
            else:
                days_left = (exp_dt - ref_dt).days
                if 0 < days_left <= LICENCE_EXPIRY_WARNING_DAYS:
                    is_exp_90 = True
                    expiring_90_rows.append(
                        {
                            "Sr No": r.sr_no,
                            "Record ID": r.record_id,
                            "Name": r.name,
                            "Location": centre,
                            "Licence Number": r.licence_number,
                            "Licence Type": r.licence_type,
                            "Expiry Date": r.licence_expiry_date,
                            "Days Remaining": days_left,
                        }
                    )

        centre_rows.append(
            {
                "Location": centre,
                "Status": r.check_status,
                "Expiring_90": int(is_exp_90),
                "Expired": int(is_expired),
            }
        )

        for fname, fstatus in r.field_statuses.items():
            if fstatus != "Verified":
                flagged_field_counts[fname] = flagged_field_counts.get(fname, 0) + 1

    df_c = pd.DataFrame(centre_rows)
    if df_c.empty:
        centre_table = pd.DataFrame(
            columns=["Location", "Total", "Verified", "Needs review", "Failed", "Expiring <= 90d", "Expired"]
        )
    else:
        centre_table = (
            df_c.groupby("Location", as_index=False)
            .agg(
                Total=("Status", "count"),
                Verified=("Status", lambda s: int((s == "Verified").sum())),
                **{
                    "Needs review": ("Status", lambda s: int((s == "Needs review").sum())),
                    "Failed": ("Status", lambda s: int((s == "Failed").sum())),
                    "Expiring <= 90d": ("Expiring_90", "sum"),
                    "Expired": ("Expired", "sum"),
                },
            )
            .sort_values("Total", ascending=False)
        )

    flagged_fields_df = pd.DataFrame(
        [{"Field": k, "Flag Count": v} for k, v in sorted(flagged_field_counts.items(), key=lambda x: -x[1])]
    )
    expiring_df = pd.DataFrame(expiring_90_rows)

    return {
        "total": len(results),
        "verified": sum(1 for r in results if r.check_status == "Verified"),
        "needs_review": sum(1 for r in results if r.check_status == "Needs review"),
        "failed": sum(1 for r in results if r.check_status == "Failed"),
        "centre_table": centre_table,
        "expiring_90_df": expiring_df,
        "flagged_fields_df": flagged_fields_df,
    }


def save_manager_charts(
    results: List[TraineeRecordResult],
    out_dir: Path = OUTPUT_DIR,
    today: Optional[date] = None,
) -> Path:
    """Save a crisp 2-panel manager dashboard PNG for reports and documentation."""
    insights = build_manager_summary(results, today=today)
    centre_df: pd.DataFrame = insights["centre_table"]  # type: ignore[assignment]
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_path = out_dir / "manager_insights_chart.png"

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # Left: Verification status distribution
    labels = ["Verified", "Needs review", "Failed"]
    counts = [insights["verified"], insights["needs_review"], insights["failed"]]
    colors = ["#16a34a", "#d97706", "#dc2626"]
    bars = axes[0].bar(labels, counts, color=colors, width=0.55)
    axes[0].set_title("Trainee Verification Status Breakdown", fontsize=12, fontweight="bold")
    axes[0].set_ylabel("Number of Trainees")
    axes[0].set_ylim(0, max(counts + [1]) + 3)
    for bar, val in zip(bars, counts):
        axes[0].text(bar.get_x() + bar.get_width() / 2, val + 0.3, str(val), ha="center", fontweight="bold")

    # Right: Licences expiring within 90 days + expired by training centre
    if not centre_df.empty:
        x = range(len(centre_df))
        axes[1].bar(x, centre_df["Expiring <= 90d"], width=0.45, label="Expiring <= 90 days", color="#f59e0b")
        axes[1].bar(
            x,
            centre_df["Expired"],
            width=0.45,
            bottom=centre_df["Expiring <= 90d"],
            label="Already Expired",
            color="#dc2626",
        )
        axes[1].set_xticks(list(x))
        axes[1].set_xticklabels(centre_df["Location"], rotation=30, ha="right")
        axes[1].set_title("Expiring (<=90d) & Expired Licences by Centre", fontsize=12, fontweight="bold")
        axes[1].set_ylabel("Number of Licences")
        max_exp = int((centre_df["Expiring <= 90d"] + centre_df["Expired"]).max()) if len(centre_df) else 1
        axes[1].set_ylim(0, max(2, max_exp + 1))
        axes[1].yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        axes[1].legend()

    plt.tight_layout()
    fig.savefig(chart_path, dpi=160)
    plt.close(fig)
    return chart_path
