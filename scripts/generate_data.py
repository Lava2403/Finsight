"""Generate the deterministic 10,000-user FinSight income tax filing dataset.

Outputs:
  - data/finsight_tax_funnel_10000.csv  (full 10,000-row CSV for Excel/SQL/BI)
  - data/dataset.js                     (compact JS bundle for zero-CORS browser loading)
  - excel/FinSight_Tax_Funnel_Analysis.xlsx (multi-sheet workbook with live formulas & charts, if openpyxl is installed)
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import random
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
EXCEL_DIR = os.path.join(ROOT, "excel")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(EXCEL_DIR, exist_ok=True)

RNG = random.Random(20260731)

TOTAL_USERS = 10000
STAGE_TARGETS = {
    "visited": 10000,
    "created_account": 7500,
    "entered_income": 5400,
    "uploaded_docs": 2800,
    "reviewed_return": 2100,
    "completed_filing": 1800,
}

# Categorical lookup tables (compact indices used in dataset.js)
CHANNELS = [
    "Organic Search",
    "Paid Search",
    "Employer Partner",
    "Referral",
    "Social / Content",
]
CHANNEL_WEIGHTS = [0.30, 0.24, 0.16, 0.14, 0.16]

SEGMENTS = [
    "Salaried (Form 16)",
    "Salaried + Investments",
    "Investor / Capital Gains",
    "Freelancer / Consultant",
    "Business Owner",
]
SEGMENT_WEIGHTS = [0.31, 0.27, 0.18, 0.14, 0.10]

DEVICES = ["Desktop", "Mobile Web", "Mobile App"]
DEVICE_WEIGHTS = [0.43, 0.34, 0.23]

EXPERIENCES = ["First-Time Filer", "Returning Filer"]

REGION_TIERS = ["Tier 1 Metro", "Tier 2 City", "Tier 3 & Other"]
REGION_WEIGHTS = [0.51, 0.31, 0.18]

PLAN_TIERS = ["Self-File (Free)", "Self-File Plus", "CA Assisted"]

DROP_REASONS = {
    "Account Creation": [
        ("OTP / verification delay", 0.30),
        ("Comparison shopping / browsing", 0.34),
        ("Forced signup before seeing estimate", 0.24),
        ("PAN / Aadhaar mismatch error", 0.12),
    ],
    "Income Details": [
        ("Unsure which ITR form applies", 0.33),
        ("Too many manual income fields", 0.28),
        ("Needed salary slip / bank statement", 0.23),
        ("Abandoned mid-form", 0.16),
    ],
    "Document Upload": [
        ("Unclear which documents are required", 0.39),
        ("Documents not handy / return later", 0.26),
        ("PDF password / format error", 0.16),
        ("Privacy / data sharing hesitation", 0.11),
        ("Mobile file picker / timeout", 0.08),
    ],
    "Return Review": [
        ("Unexpected tax payable amount", 0.41),
        ("Wanted CA double-check before filing", 0.29),
        ("Confused by deductions summary", 0.19),
        ("AIS / 26AS mismatch warning", 0.11),
    ],
    "Final Filing": [
        ("Payment gateway / plan price friction", 0.38),
        ("E-verification OTP failed", 0.31),
        ("Waiting for family / CA approval", 0.20),
        ("Decided to file after July rush", 0.11),
    ],
}

# Propensity multipliers so slice-and-dice reveals clear, authentic product insights
SEG_MULT = {
    "Salaried (Form 16)":       {"acct": 1.12, "inc": 1.16, "upl": 1.48, "rev": 1.10, "fil": 1.06},
    "Salaried + Investments":   {"acct": 1.04, "inc": 1.05, "upl": 0.99, "rev": 1.02, "fil": 1.02},
    "Investor / Capital Gains": {"acct": 0.96, "inc": 0.92, "upl": 0.72, "rev": 0.92, "fil": 0.94},
    "Freelancer / Consultant":  {"acct": 0.91, "inc": 0.87, "upl": 0.66, "rev": 0.90, "fil": 0.92},
    "Business Owner":           {"acct": 0.88, "inc": 0.82, "upl": 0.75, "rev": 0.88, "fil": 0.91},
}

CH_MULT = {
    "Employer Partner": {"acct": 1.24, "inc": 1.14, "upl": 1.22, "rev": 1.06, "fil": 1.05},
    "Referral":         {"acct": 1.15, "inc": 1.08, "upl": 1.14, "rev": 1.04, "fil": 1.03},
    "Organic Search":   {"acct": 1.00, "inc": 1.02, "upl": 1.02, "rev": 1.00, "fil": 1.00},
    "Paid Search":      {"acct": 0.90, "inc": 0.95, "upl": 0.91, "rev": 0.97, "fil": 0.98},
    "Social / Content": {"acct": 0.72, "inc": 0.82, "upl": 0.78, "rev": 0.94, "fil": 0.95},
}

DEV_MULT = {
    "Desktop":    {"acct": 1.06, "inc": 1.08, "upl": 1.32, "rev": 1.05, "fil": 1.04},
    "Mobile App": {"acct": 1.03, "inc": 0.98, "upl": 1.07, "rev": 1.00, "fil": 1.00},
    "Mobile Web": {"acct": 0.89, "inc": 0.90, "upl": 0.68, "rev": 0.93, "fil": 0.94},
}

EXP_MULT = {
    "Returning Filer":  {"acct": 1.12, "inc": 1.10, "upl": 1.38, "rev": 1.06, "fil": 1.05},
    "First-Time Filer": {"acct": 0.90, "inc": 0.92, "upl": 0.74, "rev": 0.94, "fil": 0.95},
}


def weighted_choice(options, weights):
    return RNG.choices(options, weights=weights, k=1)[0]


def pick_date():
    # Indian ITR filing season ramp: Apr–Jul 2026
    month = weighted_choice([4, 5, 6, 7], [0.11, 0.17, 0.28, 0.44])
    if month == 4:
        day = RNG.randint(1, 30)
    elif month == 5:
        day = RNG.randint(1, 31)
    elif month == 6:
        day = RNG.randint(1, 30)
    else:
        # Extra clustering near July 31 deadline
        day = RNG.randint(15, 31) if RNG.random() < 0.62 else RNG.randint(1, 14)
    return dt.date(2026, month, day)


def pick_plan(segment, region):
    if segment == "Salaried (Form 16)":
        return weighted_choice(PLAN_TIERS, [0.58, 0.31, 0.11])
    if segment == "Salaried + Investments":
        return weighted_choice(PLAN_TIERS, [0.34, 0.46, 0.20])
    if segment == "Investor / Capital Gains":
        return weighted_choice(PLAN_TIERS, [0.18, 0.49, 0.33])
    if segment == "Freelancer / Consultant":
        return weighted_choice(PLAN_TIERS, [0.12, 0.34, 0.54])
    return weighted_choice(PLAN_TIERS, [0.06, 0.22, 0.72])


def calc_revenue(plan, segment):
    if plan == "Self-File (Free)":
        return 0
    if plan == "Self-File Plus":
        if segment in ("Investor / Capital Gains", "Freelancer / Consultant", "Business Owner"):
            return 999
        return 499
    # CA Assisted
    base = {
        "Salaried (Form 16)": 1499,
        "Salaried + Investments": 1999,
        "Investor / Capital Gains": 2499,
        "Freelancer / Consultant": 2999,
        "Business Owner": 3999,
    }[segment]
    return base


def pick_reason(stage_name, device, experience, segment):
    items = DROP_REASONS[stage_name]
    labels = [x[0] for x in items]
    weights = [x[1] for x in items]
    if stage_name == "Document Upload":
        # Amplify specific causes realistically by segment/device/experience
        if experience == "First-Time Filer":
            weights[0] *= 1.35  # unclear required docs
        if device == "Mobile Web":
            weights[4] *= 2.8   # mobile file picker friction
            weights[2] *= 1.25  # pdf errors
        if segment in ("Freelancer / Consultant", "Investor / Capital Gains", "Business Owner"):
            weights[0] *= 1.25
    return weighted_choice(labels, weights)


def select_exact_top(users_subset, target_count, score_fn):
    """Select exact target_count users via Gumbel-top-k weighted sampling on propensity score."""
    scored = []
    for u in users_subset:
        p = max(0.01, min(0.99, score_fn(u)))
        # Logistic noise yields smooth probabilistic selection matching exact target count
        noise = RNG.gammavariate(1.0, 1.0)
        key = math.log(p) - math.log(noise)
        scored.append((key, u))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {x[1]["idx"] for x in scored[:target_count]}


def main():
    users = []
    for i in range(TOTAL_USERS):
        channel = weighted_choice(CHANNELS, CHANNEL_WEIGHTS)
        segment = weighted_choice(SEGMENTS, SEGMENT_WEIGHTS)
        device = weighted_choice(DEVICES, DEVICE_WEIGHTS)
        if channel == "Employer Partner":
            # Employer partners skew desktop + returning slightly
            if RNG.random() < 0.35:
                device = "Desktop"
        first_time_prob = 0.62 if segment in ("Salaried (Form 16)", "Freelancer / Consultant") else 0.49
        if channel == "Social / Content":
            first_time_prob = 0.72
        elif channel == "Employer Partner":
            first_time_prob = 0.40
        experience = "First-Time Filer" if RNG.random() < first_time_prob else "Returning Filer"
        region = weighted_choice(REGION_TIERS, REGION_WEIGHTS)
        plan = pick_plan(segment, region)
        visit_date = pick_date()

        users.append({
            "idx": i,
            "user_id": f"FS-{100001 + i}",
            "visit_date": visit_date.isoformat(),
            "month": visit_date.strftime("%Y-%m"),
            "acquisition_channel": channel,
            "taxpayer_segment": segment,
            "filing_experience": experience,
            "device": device,
            "region_tier": region,
            "plan_tier": plan,
            "visited": 1,
            "created_account": 0,
            "entered_income": 0,
            "uploaded_docs": 0,
            "reviewed_return": 0,
            "completed_filing": 0,
            "drop_off_stage": "Completed",
            "drop_off_reason": "None",
            "session_duration_mins": 0.0,
            "time_to_upload_mins": None,
            "support_ticket_opened": 0,
            "docs_required_count": 0,
            "revenue_inr": 0,
        })

    def score_for(stage_key, u):
        base = {
            "acct": 0.75,
            "inc": 0.72,
            "upl": 0.52,
            "rev": 0.75,
            "fil": 0.86,
        }[stage_key]
        m = (
            SEG_MULT[u["taxpayer_segment"]][stage_key]
            * CH_MULT[u["acquisition_channel"]][stage_key]
            * DEV_MULT[u["device"]][stage_key]
            * EXP_MULT[u["filing_experience"]][stage_key]
        )
        # Subtle July urgency boost for account creation and final completion
        if u["month"] == "2026-07" and stage_key in ("acct", "fil"):
            m *= 1.07
        return base * m

    # Assign exact funnel cohorts sequentially
    acct_ids = select_exact_top(users, STAGE_TARGETS["created_account"], lambda u: score_for("acct", u))
    for u in users:
        if u["idx"] in acct_ids:
            u["created_account"] = 1

    inc_pool = [u for u in users if u["created_account"] == 1]
    inc_ids = select_exact_top(inc_pool, STAGE_TARGETS["entered_income"], lambda u: score_for("inc", u))
    for u in inc_pool:
        if u["idx"] in inc_ids:
            u["entered_income"] = 1

    upl_pool = [u for u in users if u["entered_income"] == 1]
    upl_ids = select_exact_top(upl_pool, STAGE_TARGETS["uploaded_docs"], lambda u: score_for("upl", u))
    for u in upl_pool:
        if u["idx"] in upl_ids:
            u["uploaded_docs"] = 1

    rev_pool = [u for u in users if u["uploaded_docs"] == 1]
    rev_ids = select_exact_top(rev_pool, STAGE_TARGETS["reviewed_return"], lambda u: score_for("rev", u))
    for u in rev_pool:
        if u["idx"] in rev_ids:
            u["reviewed_return"] = 1

    fil_pool = [u for u in users if u["reviewed_return"] == 1]
    fil_ids = select_exact_top(fil_pool, STAGE_TARGETS["completed_filing"], lambda u: score_for("fil", u))
    for u in fil_pool:
        if u["idx"] in fil_ids:
            u["completed_filing"] = 1

    docs_base = {
        "Salaried (Form 16)": 2,
        "Salaried + Investments": 5,
        "Investor / Capital Gains": 6,
        "Freelancer / Consultant": 7,
        "Business Owner": 8,
    }

    # Populate secondary analytical fields
    for u in users:
        u["docs_required_count"] = max(1, docs_base[u["taxpayer_segment"]] + RNG.choice([-1, 0, 0, 1]))
        if not u["created_account"]:
            u["drop_off_stage"] = "Account Creation"
            u["drop_off_reason"] = pick_reason("Account Creation", u["device"], u["filing_experience"], u["taxpayer_segment"])
            u["session_duration_mins"] = round(max(0.6, RNG.gauss(2.4, 1.1)), 1)
            u["support_ticket_opened"] = 1 if RNG.random() < 0.015 else 0
        elif not u["entered_income"]:
            u["drop_off_stage"] = "Income Details"
            u["drop_off_reason"] = pick_reason("Income Details", u["device"], u["filing_experience"], u["taxpayer_segment"])
            u["session_duration_mins"] = round(max(2.0, RNG.gauss(7.1, 2.5)), 1)
            u["support_ticket_opened"] = 1 if RNG.random() < 0.055 else 0
        elif not u["uploaded_docs"]:
            u["drop_off_stage"] = "Document Upload"
            u["drop_off_reason"] = pick_reason("Document Upload", u["device"], u["filing_experience"], u["taxpayer_segment"])
            u["session_duration_mins"] = round(max(4.0, RNG.gauss(14.8, 5.2)), 1)
            # High CX friction spike at Document Upload!
            ticket_p = 0.21 if u["filing_experience"] == "First-Time Filer" else 0.14
            u["support_ticket_opened"] = 1 if RNG.random() < ticket_p else 0
        elif not u["reviewed_return"]:
            u["drop_off_stage"] = "Return Review"
            u["drop_off_reason"] = pick_reason("Return Review", u["device"], u["filing_experience"], u["taxpayer_segment"])
            u["time_to_upload_mins"] = round(max(1.8, RNG.gauss(12.2 + u["docs_required_count"] * 1.1, 4.5)), 1)
            u["session_duration_mins"] = round(u["time_to_upload_mins"] + max(3.0, RNG.gauss(8.5, 2.8)), 1)
            u["support_ticket_opened"] = 1 if RNG.random() < 0.07 else 0
        elif not u["completed_filing"]:
            u["drop_off_stage"] = "Final Filing"
            u["drop_off_reason"] = pick_reason("Final Filing", u["device"], u["filing_experience"], u["taxpayer_segment"])
            u["time_to_upload_mins"] = round(max(1.8, RNG.gauss(10.8 + u["docs_required_count"] * 1.0, 4.0)), 1)
            u["session_duration_mins"] = round(u["time_to_upload_mins"] + max(4.0, RNG.gauss(10.5, 3.0)), 1)
            u["support_ticket_opened"] = 1 if RNG.random() < 0.06 else 0
        else:
            u["drop_off_stage"] = "Completed"
            u["drop_off_reason"] = "None"
            u["time_to_upload_mins"] = round(max(1.2, RNG.gauss(8.4 + u["docs_required_count"] * 0.9, 3.2)), 1)
            u["session_duration_mins"] = round(u["time_to_upload_mins"] + max(4.0, RNG.gauss(9.8, 2.9)), 1)
            u["support_ticket_opened"] = 1 if RNG.random() < 0.032 else 0
            u["revenue_inr"] = calc_revenue(u["plan_tier"], u["taxpayer_segment"])

    # Sort nicely by visit_date ascending, then user_id
    users.sort(key=lambda x: (x["visit_date"], x["user_id"]))

    # Verify exact funnel counts
    totals = {k: sum(u[k] for u in users) for k in STAGE_TARGETS}
    assert totals == STAGE_TARGETS, f"Funnel mismatch: {totals}"

    # Write CSV
    fieldnames = [
        "user_id",
        "visit_date",
        "month",
        "acquisition_channel",
        "taxpayer_segment",
        "filing_experience",
        "device",
        "region_tier",
        "plan_tier",
        "docs_required_count",
        "visited",
        "created_account",
        "entered_income",
        "uploaded_docs",
        "reviewed_return",
        "completed_filing",
        "drop_off_stage",
        "drop_off_reason",
        "time_to_upload_mins",
        "session_duration_mins",
        "support_ticket_opened",
        "revenue_inr",
    ]
    csv_path = os.path.join(DATA_DIR, "finsight_tax_funnel_10000.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for u in users:
            row = {k: ("" if u[k] is None else u[k]) for k in fieldnames}
            writer.writerow(row)

    # Compact dictionary-encoded JS bundle (tiny payload, instant in-browser analytics, works over file://)
    stages = ["Account Creation", "Income Details", "Document Upload", "Return Review", "Final Filing", "Completed"]
    all_reasons = ["None"]
    for st, items in DROP_REASONS.items():
        for lbl, _ in items:
            if lbl not in all_reasons:
                all_reasons.append(lbl)
    months = ["2026-04", "2026-05", "2026-06", "2026-07"]

    # Calculate max funnel stage reached (0=visited only, 1=acct, 2=income, 3=uploaded, 4=reviewed, 5=completed)
    rows_compact = []
    for u in users:
        max_stage = (
            u["created_account"]
            + u["entered_income"]
            + u["uploaded_docs"]
            + u["reviewed_return"]
            + u["completed_filing"]
        )
        rows_compact.append([
            u["user_id"],
            u["visit_date"],
            months.index(u["month"]),
            CHANNELS.index(u["acquisition_channel"]),
            SEGMENTS.index(u["taxpayer_segment"]),
            EXPERIENCES.index(u["filing_experience"]),
            DEVICES.index(u["device"]),
            REGION_TIERS.index(u["region_tier"]),
            PLAN_TIERS.index(u["plan_tier"]),
            u["docs_required_count"],
            max_stage,
            stages.index(u["drop_off_stage"]),
            all_reasons.index(u["drop_off_reason"]),
            -1 if u["time_to_upload_mins"] is None else round(u["time_to_upload_mins"], 1),
            round(u["session_duration_mins"], 1),
            u["support_ticket_opened"],
            u["revenue_inr"],
        ])

    bundle = {
        "meta": {
            "name": "FinSight Income Tax Filing Funnel (Simulated)",
            "season": "AY 2026-27 (Apr–Jul 2026)",
            "totalUsers": TOTAL_USERS,
            "generatedAt": "2026-12-30",
        },
        "dims": {
            "months": months,
            "channels": CHANNELS,
            "segments": SEGMENTS,
            "experiences": EXPERIENCES,
            "devices": DEVICES,
            "regions": REGION_TIERS,
            "plans": PLAN_TIERS,
            "dropStages": stages,
            "dropReasons": all_reasons,
        },
        # Column map: 0:id,1:date,2:mo,3:ch,4:seg,5:exp,6:dev,7:reg,8:plan,9:docsReq,10:maxStage,11:dropStage,12:reason,13:uploadMins,14:sessionMins,15:ticket,16:rev
        "rows": rows_compact,
    }

    js_path = os.path.join(DATA_DIR, "dataset.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write("window.FINSIGHT_DATA = ")
        json.dump(bundle, f, separators=(",", ":"))
        f.write(";\n")

    # Print summary diagnostics
    print(f"Wrote {csv_path} ({len(users)} rows)")
    print(f"Wrote {js_path} ({os.path.getsize(js_path) / 1024:.1f} KB)")
    print("\n--- Funnel Totals ---")
    prev = TOTAL_USERS
    for k, v in totals.items():
        drop = prev - v
        drop_pct = (drop / prev * 100) if prev else 0
        print(f"  {k:18s}: {v:5d} | step conv {v/prev*100:5.1f}% | drop {drop:4d} ({drop_pct:4.1f}%)")
        prev = v

    print("\n--- Upload Drop-Off by Segment ---")
    for seg in SEGMENTS:
        inc = sum(1 for u in users if u["taxpayer_segment"] == seg and u["entered_income"] == 1)
        upl = sum(1 for u in users if u["taxpayer_segment"] == seg and u["uploaded_docs"] == 1)
        fil = sum(1 for u in users if u["taxpayer_segment"] == seg and u["completed_filing"] == 1)
        tot = sum(1 for u in users if u["taxpayer_segment"] == seg)
        print(f"  {seg:25s}: N={tot:4d} | UploadDrop={(1-upl/inc)*100:4.1f}% | OverallCR={fil/tot*100:4.1f}%")

    print("\n--- Upload Drop-Off by Device ---")
    for dev in DEVICES:
        inc = sum(1 for u in users if u["device"] == dev and u["entered_income"] == 1)
        upl = sum(1 for u in users if u["device"] == dev and u["uploaded_docs"] == 1)
        fil = sum(1 for u in users if u["device"] == dev and u["completed_filing"] == 1)
        tot = sum(1 for u in users if u["device"] == dev)
        print(f"  {dev:12s}: N={tot:4d} | UploadDrop={(1-upl/inc)*100:4.1f}% | OverallCR={fil/tot*100:4.1f}%")

    print("\n--- Upload Drop-Off by Experience ---")
    for exp in EXPERIENCES:
        inc = sum(1 for u in users if u["filing_experience"] == exp and u["entered_income"] == 1)
        upl = sum(1 for u in users if u["filing_experience"] == exp and u["uploaded_docs"] == 1)
        fil = sum(1 for u in users if u["filing_experience"] == exp and u["completed_filing"] == 1)
        tot = sum(1 for u in users if u["filing_experience"] == exp)
        print(f"  {exp:18s}: N={tot:4d} | UploadDrop={(1-upl/inc)*100:4.1f}% | OverallCR={fil/tot*100:4.1f}%")

    total_rev = sum(u["revenue_inr"] for u in users)
    arpu_completed = total_rev / 1800
    print(f"\nTotal Revenue: INR {total_rev:,.0f} (Rs {total_rev/1e5:.2f} Lakhs) | Avg Rev/Completed Filing: INR {arpu_completed:,.0f}")

    # Build real Excel workbook if openpyxl is available
    try:
        build_excel(users, fieldnames)
    except ImportError:
        print("openpyxl not available; skipped .xlsx generation.")


def build_excel(users, fieldnames):
    import openpyxl
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()

    NAVY = "0F172A"
    BLUE = "1D4ED8"
    LIGHT_BG = "F1F5F9"
    WHITE = "FFFFFF"
    BORDER_CLR = "CBD5E1"
    RED_BG = "FEF2F2"
    RED_TXT = "B91C1C"
    GREEN_BG = "ECFDF5"
    GREEN_TXT = "047857"

    thin = Side(border_style="thin", color=BORDER_CLR)
    cell_border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_font = Font(name="Calibri", size=11, bold=True, color=WHITE)
    hdr_fill = PatternFill("solid", fgColor=NAVY)
    sub_fill = PatternFill("solid", fgColor=BLUE)
    zebra_fill = PatternFill("solid", fgColor=LIGHT_BG)
    title_font = Font(name="Calibri", size=16, bold=True, color=NAVY)
    sec_font = Font(name="Calibri", size=12, bold=True, color=BLUE)
    bold_font = Font(name="Calibri", size=10, bold=True, color=NAVY)
    reg_font = Font(name="Calibri", size=10, color=NAVY)

    # Sheet 1: Executive Summary
    ws = wb.active
    ws.title = "Executive_Summary"
    ws.views.sheetView[0].showGridLines = False

    ws["B2"] = "FinSight — Income Tax Filing Conversion Funnel Analysis"
    ws["B2"].font = title_font
    ws["B3"] = "Simulated 10,000-User Dataset | AY 2026-27 (Apr–Jul 2026) | All metrics driven by live Excel formulas referencing Raw_Data"
    ws["B3"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    # KPI Cards Row
    kpis = [
        ("B", "Visited Platform", "=SUM(Raw_Data!K2:K10001)", "#,##0"),
        ("C", "Completed Filing", "=SUM(Raw_Data!P2:P10001)", "#,##0"),
        ("D", "Overall Conversion", "=C6/B6", "0.0%"),
        ("E", "Upload Drop-Off %", "=1-(SUM(Raw_Data!N2:N10001)/SUM(Raw_Data!M2:M10001))", "0.0%"),
        ("F", "Total Revenue (INR)", "=SUM(Raw_Data!V2:V10001)", "₹#,##0"),
        ("G", "Avg Rev / Filing", "=F6/C6", "₹#,##0"),
    ]
    for col, lbl, formula, fmt in kpis:
        c_lbl = ws[f"{col}5"]
        c_val = ws[f"{col}6"]
        c_lbl.value = lbl
        c_lbl.font = Font(name="Calibri", size=9, bold=True, color="475569")
        c_lbl.fill = PatternFill("solid", fgColor=LIGHT_BG)
        c_lbl.alignment = Alignment(horizontal="center")
        c_lbl.border = cell_border
        c_val.value = formula
        c_val.number_format = fmt
        c_val.font = Font(name="Calibri", size=14, bold=True, color=RED_TXT if col == "E" else (GREEN_TXT if col == "D" else NAVY))
        c_val.fill = PatternFill("solid", fgColor=RED_BG if col == "E" else (GREEN_BG if col == "D" else WHITE))
        c_val.alignment = Alignment(horizontal="center")
        c_val.border = cell_border

    ws["B8"] = "Stage-by-Stage Conversion Funnel"
    ws["B8"].font = sec_font
    funnel_headers = ["Stage", "Users", "% of Visited", "Step Conv %", "Users Dropped", "Stage Drop-Off %", "Support Ticket %"]
    for j, h in enumerate(funnel_headers, start=2):
        cell = ws.cell(row=9, column=j, value=h)
        cell.font = hdr_font
        cell.fill = hdr_fill
        cell.alignment = Alignment(horizontal="center" if j > 2 else "left")
        cell.border = cell_border

    stage_defs = [
        ("1. Visited Platform", "K", "Account Creation"),
        ("2. Created Account", "L", "Account Creation"),
        ("3. Entered Income Details", "M", "Income Details"),
        ("4. Uploaded Documents", "N", "Document Upload"),
        ("5. Reviewed Tax Return", "O", "Return Review"),
        ("6. Completed Filing", "P", "Final Filing"),
    ]
    for i, (label, col_let, drop_key) in enumerate(stage_defs, start=10):
        ws.cell(row=i, column=2, value=label).font = bold_font if i == 13 else reg_font
        c_users = ws.cell(row=i, column=3, value=f"=SUM(Raw_Data!{col_let}2:{col_let}10001)")
        c_users.number_format = "#,##0"
        c_pct = ws.cell(row=i, column=4, value=f"=C{i}/$C$10")
        c_pct.number_format = "0.0%"
        if i == 10:
            ws.cell(row=i, column=5, value=1).number_format = "0.0%"
            ws.cell(row=i, column=6, value=0).number_format = "#,##0"
            ws.cell(row=i, column=7, value=0).number_format = "0.0%"
            ws.cell(row=i, column=8, value="=SUM(Raw_Data!U2:U10001)/C10").number_format = "0.0%"
        else:
            ws.cell(row=i, column=5, value=f"=C{i}/C{i-1}").number_format = "0.0%"
            ws.cell(row=i, column=6, value=f"=C{i-1}-C{i}").number_format = "#,##0"
            ws.cell(row=i, column=7, value=f"=1-(C{i}/C{i-1})").number_format = "0.0%"
            ws.cell(row=i, column=8, value=f'=IFERROR(COUNTIFS(Raw_Data!Q2:Q10001,"{drop_key}",Raw_Data!U2:U10001,1)/F{i},0)').number_format = "0.0%"
        for col in range(2, 9):
            cc = ws.cell(row=i, column=col)
            cc.border = cell_border
            if i == 13:
                cc.fill = PatternFill("solid", fgColor=RED_BG)
                cc.font = Font(name="Calibri", size=10, bold=True, color=RED_TXT)
            elif i % 2 == 1:
                cc.fill = zebra_fill

    # Native Funnel Bar Chart
    chart1 = BarChart()
    chart1.type = "bar"
    chart1.title = "Tax Filing Funnel (Users Reaching Each Stage)"
    chart1.y_axis.title = None
    chart1.x_axis.title = "Users"
    data_ref = Reference(ws, min_col=3, min_row=9, max_row=15)
    cats_ref = Reference(ws, min_col=2, min_row=10, max_row=15)
    chart1.add_data(data_ref, titles_from_data=True)
    chart1.set_categories(cats_ref)
    chart1.legend = None
    chart1.width = 18
    chart1.height = 9
    chart1.series[0].graphicalProperties.solidFill = BLUE
    ws.add_chart(chart1, "B18")

    # Drop-off % Chart
    chart2 = BarChart()
    chart2.type = "col"
    chart2.title = "Stage-to-Stage Drop-Off %"
    data_ref2 = Reference(ws, min_col=7, min_row=9, max_row=15)
    chart2.add_data(data_ref2, titles_from_data=True)
    chart2.set_categories(cats_ref)
    chart2.legend = None
    chart2.width = 15
    chart2.height = 9
    chart2.series[0].graphicalProperties.solidFill = "DC2626"
    ws.add_chart(chart2, "G18")

    widths = {"A": 3, "B": 28, "C": 16, "D": 15, "E": 15, "F": 16, "G": 18, "H": 17}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w

    # Sheet 2: Pivot_By_Segment
    ws2 = wb.create_sheet("Pivot_By_Segment")
    ws2["A1"] = "Pivot Table Simulation — Funnel Performance by Taxpayer Segment"
    ws2["A1"].font = title_font
    ws2["A2"] = "Dynamic Excel COUNTIFS / SUMIFS cross-tab mirroring Excel Pivot Table aggregations"
    ws2["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    p_headers = ["Taxpayer Segment", "Visited", "Entered Income", "Uploaded Docs", "Upload Drop-Off %", "Completed", "Overall CR %", "Revenue (INR)"]
    for j, h in enumerate(p_headers, start=1):
        c = ws2.cell(row=4, column=j, value=h)
        c.font = hdr_font
        c.fill = hdr_fill
        c.border = cell_border
        c.alignment = Alignment(horizontal="center" if j > 1 else "left")

    for i, seg in enumerate(SEGMENTS, start=5):
        ws2.cell(row=i, column=1, value=seg).font = bold_font
        ws2.cell(row=i, column=2, value=f'=COUNTIF(Raw_Data!E2:E10001,"{seg}")').number_format = "#,##0"
        ws2.cell(row=i, column=3, value=f'=SUMIFS(Raw_Data!M2:M10001,Raw_Data!E2:E10001,"{seg}")').number_format = "#,##0"
        ws2.cell(row=i, column=4, value=f'=SUMIFS(Raw_Data!N2:N10001,Raw_Data!E2:E10001,"{seg}")').number_format = "#,##0"
        ws2.cell(row=i, column=5, value=f"=1-(D{i}/C{i})").number_format = "0.0%"
        ws2.cell(row=i, column=6, value=f'=SUMIFS(Raw_Data!P2:P10001,Raw_Data!E2:E10001,"{seg}")').number_format = "#,##0"
        ws2.cell(row=i, column=7, value=f"=F{i}/B{i}").number_format = "0.0%"
        ws2.cell(row=i, column=8, value=f'=SUMIFS(Raw_Data!V2:V10001,Raw_Data!E2:E10001,"{seg}")').number_format = "₹#,##0"
        for col in range(1, 9):
            cc = ws2.cell(row=i, column=col)
            cc.border = cell_border
            if i % 2 == 0:
                cc.fill = zebra_fill

    tr = 5 + len(SEGMENTS)
    ws2.cell(row=tr, column=1, value="Grand Total").font = bold_font
    for col, formula, fmt in [
        (2, f"=SUM(B5:B{tr-1})", "#,##0"),
        (3, f"=SUM(C5:C{tr-1})", "#,##0"),
        (4, f"=SUM(D5:D{tr-1})", "#,##0"),
        (5, f"=1-(D{tr}/C{tr})", "0.0%"),
        (6, f"=SUM(F5:F{tr-1})", "#,##0"),
        (7, f"=F{tr}/B{tr}", "0.0%"),
        (8, f"=SUM(H5:H{tr-1})", "₹#,##0"),
    ]:
        cc = ws2.cell(row=tr, column=col, value=formula)
        cc.number_format = fmt
        cc.font = bold_font
    for col in range(1, 9):
        cc = ws2.cell(row=tr, column=col)
        cc.fill = PatternFill("solid", fgColor="DBEAFE")
        cc.border = cell_border

    # Add Device pivot below
    ws2["A13"] = "Pivot Table — Document Upload Friction by Device & Experience"
    ws2["A13"].font = sec_font
    d_headers = ["Device", "First-Time Users", "First-Time Upload Drop %", "Returning Users", "Returning Upload Drop %", "Total Completed", "Overall CR %"]
    for j, h in enumerate(d_headers, start=1):
        c = ws2.cell(row=14, column=j, value=h)
        c.font = hdr_font
        c.fill = sub_fill
        c.border = cell_border
    for i, dev in enumerate(DEVICES, start=15):
        ws2.cell(row=i, column=1, value=dev).font = bold_font
        ws2.cell(row=i, column=2, value=f'=COUNTIFS(Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"First-Time Filer")').number_format = "#,##0"
        ws2.cell(row=i, column=3, value=f'=1-(SUMIFS(Raw_Data!N2:N10001,Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"First-Time Filer")/SUMIFS(Raw_Data!M2:M10001,Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"First-Time Filer"))').number_format = "0.0%"
        ws2.cell(row=i, column=4, value=f'=COUNTIFS(Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"Returning Filer")').number_format = "#,##0"
        ws2.cell(row=i, column=5, value=f'=1-(SUMIFS(Raw_Data!N2:N10001,Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"Returning Filer")/SUMIFS(Raw_Data!M2:M10001,Raw_Data!G2:G10001,"{dev}",Raw_Data!F2:F10001,"Returning Filer"))').number_format = "0.0%"
        ws2.cell(row=i, column=6, value=f'=SUMIFS(Raw_Data!P2:P10001,Raw_Data!G2:G10001,"{dev}")').number_format = "#,##0"
        ws2.cell(row=i, column=7, value=f'=F{i}/COUNTIF(Raw_Data!G2:G10001,"{dev}")').number_format = "0.0%"
        for col in range(1, 8):
            ws2.cell(row=i, column=col).border = cell_border

    for idx, w in enumerate([28, 16, 20, 16, 22, 16, 16, 18], start=1):
        ws2.column_dimensions[get_column_letter(idx)].width = w

    # Sheet 3: Channel Pivot
    ws3 = wb.create_sheet("Pivot_By_Channel")
    ws3["A1"] = "Acquisition Channel Quality & Revenue Contribution"
    ws3["A1"].font = title_font
    c_headers = ["Channel", "Visited", "Created Acct", "Acct CR %", "Uploaded Docs", "Upload Drop-Off %", "Completed", "Overall CR %", "Revenue (INR)"]
    for j, h in enumerate(c_headers, start=1):
        c = ws3.cell(row=3, column=j, value=h)
        c.font = hdr_font
        c.fill = hdr_fill
        c.border = cell_border
    for i, ch in enumerate(CHANNELS, start=4):
        ws3.cell(row=i, column=1, value=ch).font = bold_font
        ws3.cell(row=i, column=2, value=f'=COUNTIF(Raw_Data!D2:D10001,"{ch}")').number_format = "#,##0"
        ws3.cell(row=i, column=3, value=f'=SUMIFS(Raw_Data!L2:L10001,Raw_Data!D2:D10001,"{ch}")').number_format = "#,##0"
        ws3.cell(row=i, column=4, value=f"=C{i}/B{i}").number_format = "0.0%"
        ws3.cell(row=i, column=5, value=f'=SUMIFS(Raw_Data!N2:N10001,Raw_Data!D2:D10001,"{ch}")').number_format = "#,##0"
        ws3.cell(row=i, column=6, value=f'=1-(E{i}/SUMIFS(Raw_Data!M2:M10001,Raw_Data!D2:D10001,"{ch}"))').number_format = "0.0%"
        ws3.cell(row=i, column=7, value=f'=SUMIFS(Raw_Data!P2:P10001,Raw_Data!D2:D10001,"{ch}")').number_format = "#,##0"
        ws3.cell(row=i, column=8, value=f"=G{i}/B{i}").number_format = "0.0%"
        ws3.cell(row=i, column=9, value=f'=SUMIFS(Raw_Data!V2:V10001,Raw_Data!D2:D10001,"{ch}")').number_format = "₹#,##0"
        for col in range(1, 10):
            ws3.cell(row=i, column=col).border = cell_border
    for idx, w in enumerate([22, 12, 14, 12, 15, 18, 13, 14, 16], start=1):
        ws3.column_dimensions[get_column_letter(idx)].width = w

    # Sheet 4: Drop-Off Reasons
    ws4 = wb.create_sheet("Drop_Off_Reasons")
    ws4["A1"] = "Document Upload Drop-Off Root Causes (N = 2,600 Dropped Users)"
    ws4["A1"].font = title_font
    r_headers = ["Drop-Off Reason", "Users Dropped", "% of Upload Drops", "Support Tickets", "Ticket Rate %"]
    for j, h in enumerate(r_headers, start=1):
        c = ws4.cell(row=3, column=j, value=h)
        c.font = hdr_font
        c.fill = hdr_fill
        c.border = cell_border
    upload_reasons = [x[0] for x in DROP_REASONS["Document Upload"]]
    for i, rsn in enumerate(upload_reasons, start=4):
        ws4.cell(row=i, column=1, value=rsn).font = bold_font if i == 4 else reg_font
        ws4.cell(row=i, column=2, value=f'=COUNTIFS(Raw_Data!Q2:Q10001,"Document Upload",Raw_Data!R2:R10001,"{rsn}")').number_format = "#,##0"
        ws4.cell(row=i, column=3, value=f'=B{i}/COUNTIF(Raw_Data!Q2:Q10001,"Document Upload")').number_format = "0.0%"
        ws4.cell(row=i, column=4, value=f'=COUNTIFS(Raw_Data!Q2:Q10001,"Document Upload",Raw_Data!R2:R10001,"{rsn}",Raw_Data!U2:U10001,1)').number_format = "#,##0"
        ws4.cell(row=i, column=5, value=f"=IFERROR(D{i}/B{i},0)").number_format = "0.0%"
        for col in range(1, 6):
            cc = ws4.cell(row=i, column=col)
            cc.border = cell_border
            if i == 4:
                cc.fill = PatternFill("solid", fgColor=RED_BG)
    for idx, w in enumerate([40, 16, 18, 16, 15], start=1):
        ws4.column_dimensions[get_column_letter(idx)].width = w

    # Sheet 5: A/B Test Sizing Model
    ws5 = wb.create_sheet("AB_Test_Model")
    ws5["A1"] = "A/B Test Experiment Sizing — Personalized Document Checklist"
    ws5["A1"].font = title_font
    ws5["A3"] = "Parameter"
    ws5["B3"] = "Input / Value"
    ws5["C3"] = "Notes"
    for col in range(1, 4):
        c = ws5.cell(row=3, column=col)
        c.font = hdr_font
        c.fill = hdr_fill
        c.border = cell_border
    ab_rows = [
        ("Baseline Upload Conversion (p0)", "=SUM(Raw_Data!N2:N10001)/SUM(Raw_Data!M2:M10001)", "0.0%", "Current stage conversion (2,800 / 5,400)"),
        ("Minimum Detectable Effect (abs pp)", 0.05, "+0.0%", "Conservative +5 pp lift (51.9% -> 56.9%)"),
        ("Target Variant Conversion (p1)", "=B4+B5", "0.0%", "Treatment arm expected CR"),
        ("Significance Level (alpha, 2-tailed)", 0.05, "0.00", "Z_(1-a/2) = 1.96"),
        ("Statistical Power (1 - beta)", 0.80, "0%", "Z_(1-b) = 0.842"),
        ("Sample Size per Arm (users)", "=ROUNDUP(((1.96*SQRT(2*((B4+B6)/2)*(1-(B4+B6)/2))+0.8416*SQRT(B4*(1-B4)+B6*(1-B6)))^2)/((B6-B4)^2),0)", "#,##0", "Exact two-proportion z-test formula"),
        ("Total Experiment Sample (50/50 split)", "=B9*2", "#,##0", "Users reaching Income Details step"),
        ("Assumed Daily Eligible Users", 250, "#,##0", "Peak filing season run-rate"),
        ("Estimated Test Duration (days)", "=ROUNDUP(B10/B11,0)", "0", "Recommended min 14 days for weekday cycle"),
        ("Annualized Incremental Filings (at 100%)", "=ROUNDUP(5400*B5*(2100/2800)*(1800/2100),0)", "#,##0", "Scaled to 10k-user cohort baseline"),
        ("Projected Revenue Lift per 10k Users (INR)", "=B13*Executive_Summary!G6", "₹#,##0", "Assuming constant ARPU & downstream CR"),
    ]
    for i, (lbl, val, fmt, note) in enumerate(ab_rows, start=4):
        ws5.cell(row=i, column=1, value=lbl).font = bold_font if i in (9, 13, 14) else reg_font
        c_val = ws5.cell(row=i, column=2, value=val)
        c_val.number_format = fmt
        c_val.font = Font(name="Calibri", size=10, bold=True, color=BLUE if i in (5, 7, 8, 11) else NAVY)
        ws5.cell(row=i, column=3, value=note).font = Font(name="Calibri", size=9, italic=True, color="475569")
        for col in range(1, 4):
            ws5.cell(row=i, column=col).border = cell_border
    ws5.column_dimensions["A"].width = 40
    ws5.column_dimensions["B"].width = 18
    ws5.column_dimensions["C"].width = 46

    # Sheet 6: Raw Data (10,000 rows)
    ws6 = wb.create_sheet("Raw_Data")
    ws6.append(fieldnames)
    for col in range(1, len(fieldnames) + 1):
        c = ws6.cell(row=1, column=col)
        c.font = hdr_font
        c.fill = hdr_fill
    for u in users:
        ws6.append(["" if u[k] is None else u[k] for k in fieldnames])
    ws6.auto_filter.ref = f"A1:V{len(users)+1}"
    ws6.freeze_panes = "B2"

    xlsx_path = os.path.join(EXCEL_DIR, "FinSight_Tax_Funnel_Analysis.xlsx")
    wb.save(xlsx_path)
    print(f"Wrote {xlsx_path} ({os.path.getsize(xlsx_path) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
