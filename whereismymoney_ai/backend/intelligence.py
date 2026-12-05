from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any
import unicodedata

import numpy as np
import pandas as pd

DEFAULT_ESSENTIAL_CATEGORIES = {
    "Bills & Utilities",
    "Health",
    "Medical",
    "Transport",
    "Groceries",
    "Rent",
    "Education",
}

_CADENCE_ANNUAL_MULTIPLIERS = {
    "Weekly": 52,
    "Biweekly": 26,
    "Monthly": 12,
    "Quarterly": 4,
    "Annual": 1,
}

_DECORATIVE_PUNCT = {"#", "-", "–", "—", "·", "•", ":", "/"}


def normalize_category_name(category: Any) -> str:
    """Strip leading/trailing emojis, hashtags, and decorative prefixes while preserving category text."""
    text = str(category or "").strip()
    if not text:
        return "Other"

    def _is_decorative(ch: str) -> bool:
        if ch.isspace() or ch in _DECORATIVE_PUNCT:
            return True
        cat = unicodedata.category(ch)
        return cat[0] in {"S", "C", "M"}

    start = 0
    while start < len(text) and _is_decorative(text[start]):
        start += 1
    end = len(text)
    while end > start and _is_decorative(text[end - 1]):
        end -= 1

    cleaned = " ".join(text[start:end].split())
    return cleaned or "Other"


def _pct_change(prev_val: float, curr_val: float) -> float:
    """Compute percentage change consistently across zero and non-zero baselines."""
    if prev_val > 0:
        return round((curr_val - prev_val) / prev_val * 100.0, 1)
    return 100.0 if curr_val > 0 else 0.0

_SUBSCRIPTION_KEYWORDS = {
    "netflix",
    "spotify",
    "prime",
    "hotstar",
    "youtube",
    "icloud",
    "apple",
    "chatgpt",
    "openai",
    "adobe",
    "canva",
    "gym",
    "membership",
    "subscription",
    "zee5",
    "sonyliv",
    "jiosaavn",
    "kindle",
    "audible",
}

_BILL_KEYWORDS = {
    "electricity",
    "water",
    "internet",
    "wifi",
    "broadband",
    "airtel",
    "jio",
    "bsnl",
    "gas",
    "rent",
    "emi",
    "loan",
    "insurance",
    "maintenance",
    "recharge",
    "postpaid",
    "dth",
    "bescom",
    "tata power",
    "bill",
}

_P2P_KEYWORDS = {
    "upi",
    "paid to",
    "sent to",
    "transfer",
    "p2p",
    "money sent",
    "friend",
}


def _to_df(rows: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).copy()
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0).abs()
    df["direction"] = df["direction"].fillna("expense").astype(str).str.lower()
    df["category"] = df["category"].fillna("Other").apply(normalize_category_name)
    df["merchant"] = df["merchant"].fillna("Unknown").astype(str)
    df["description"] = df["description"].fillna("").astype(str)
    if "reference_number" not in df.columns:
        df["reference_number"] = ""
    else:
        df["reference_number"] = df["reference_number"].fillna("").astype(str)
    return df


def filter_transactions_by_period(
    rows: list[dict[str, Any]],
    period: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Filter transactions relative to the latest statement date or a custom range."""
    if not rows:
        return [], {"period": period, "start_date": None, "end_date": None, "anchor_date": None}

    df = _to_df(rows)
    if df.empty:
        return [], {"period": period, "start_date": None, "end_date": None, "anchor_date": None}

    max_dt = df["date"].max()
    min_dt = df["date"].min()
    p = (period or "all").lower()

    if p == "this_month":
        s_dt = max_dt.replace(day=1)
        e_dt = max_dt
    elif p == "last_month":
        first_this = max_dt.replace(day=1)
        e_dt = first_this - pd.Timedelta(days=1)
        s_dt = e_dt.replace(day=1)
    elif p == "last_3_months":
        first_this = max_dt.replace(day=1)
        s_dt = first_this - pd.DateOffset(months=2)
        e_dt = max_dt
    elif p == "last_6_months":
        first_this = max_dt.replace(day=1)
        s_dt = first_this - pd.DateOffset(months=5)
        e_dt = max_dt
    elif p == "custom" and (start_date or end_date):
        s_dt = pd.to_datetime(start_date, errors="coerce") if start_date else min_dt
        e_dt = pd.to_datetime(end_date, errors="coerce") if end_date else max_dt
        if pd.isna(s_dt):
            s_dt = min_dt
        if pd.isna(e_dt):
            e_dt = max_dt
    else:
        s_dt = min_dt
        e_dt = max_dt

    mask = (df["date"] >= s_dt) & (df["date"] <= e_dt)
    filtered_indices = set(df.loc[mask].index.tolist())
    filtered_rows = [r for idx, r in enumerate(rows) if idx in filtered_indices]

    meta = {
        "period": p,
        "start_date": s_dt.strftime("%Y-%m-%d"),
        "end_date": e_dt.strftime("%Y-%m-%d"),
        "anchor_date": max_dt.strftime("%Y-%m-%d"),
        "dataset_min_date": min_dt.strftime("%Y-%m-%d"),
        "dataset_max_date": max_dt.strftime("%Y-%m-%d"),
    }
    return filtered_rows, meta


def _normalize_merchant_key(merchant: str, description: str) -> str:
    txt = re.sub(r"\b(upi|ref|txn|paid|to|from|payment|order|bill)\b", " ", f"{merchant} {description}".lower())
    txt = re.sub(r"[^a-z ]", " ", txt)
    tokens = [t for t in txt.split() if len(t) > 1]
    if merchant and merchant.strip().lower() != "unknown":
        m_clean = re.sub(r"[^a-z ]", " ", merchant.lower()).strip()
        if m_clean:
            return re.sub(r"\s+", " ", m_clean)
    return " ".join(tokens[:3]) or "unknown"


def _cadence_label(median_days: float, count: int) -> tuple[str, float]:
    if count < 2:
        return "Irregular", 0.0
    if median_days < 2:
        return "Same-Day / Burst", 0.2
    if 5 <= median_days <= 9:
        return "Weekly", 0.9
    if 12 <= median_days <= 17:
        return "Biweekly", 0.85
    if 24 <= median_days <= 36:
        return "Monthly", 0.95
    if 80 <= median_days <= 100:
        return "Quarterly", 0.85
    if 330 <= median_days <= 395:
        return "Annual", 0.85
    return "Irregular", 0.4


def identify_recurring_payments(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Identify recurring payments with cadence, amount consistency, classification, and confidence."""
    if not rows:
        return []
    df = _to_df(rows)
    exp = df[df["direction"] == "expense"].copy()
    if exp.empty:
        return []

    exp["merchant_key"] = [
        _normalize_merchant_key(m, d) for m, d in zip(exp["merchant"], exp["description"])
    ]
    results: list[dict[str, Any]] = []

    for mkey, grp in exp.groupby("merchant_key"):
        if len(grp) < 2 or mkey == "unknown":
            continue
        grp_sorted = grp.sort_values("date")
        dates = grp_sorted["date"].tolist()
        amounts = grp_sorted["amount"].astype(float).tolist()
        avg_amt = float(np.mean(amounts))
        std_amt = float(np.std(amounts))
        amount_cv = (std_amt / avg_amt) if avg_amt > 0 else 1.0
        amount_consistency = max(0.0, min(1.0, 1.0 - amount_cv))

        # Unique payment days for interval calculation so same-day duplicates don't skew cadence artificially
        unique_days = sorted({d.normalize() for d in dates})
        day_diffs = [
            float((unique_days[i + 1] - unique_days[i]).days)
            for i in range(len(unique_days) - 1)
        ]
        median_interval = float(np.median(day_diffs)) if day_diffs else 0.0
        interval_std = float(np.std(day_diffs)) if len(day_diffs) > 1 else 0.0

        cadence, cadence_score = _cadence_label(median_interval, len(unique_days))
        text_blob = " ".join(
            grp_sorted["merchant"].tolist() + grp_sorted["description"].tolist() + grp_sorted["category"].tolist()
        ).lower()

        is_sub_kw = any(kw in text_blob for kw in _SUBSCRIPTION_KEYWORDS)
        is_bill_kw = any(kw in text_blob for kw in _BILL_KEYWORDS)
        is_p2p_kw = any(kw in text_blob for kw in _P2P_KEYWORDS) or "@" in " ".join(grp_sorted["description"].tolist())

        # Classify thoughtfully
        if is_sub_kw and (cadence != "Same-Day / Burst"):
            classification = "Likely Subscription"
        elif is_bill_kw and (cadence != "Same-Day / Burst"):
            classification = "Recurring Bill"
        elif cadence in {"Monthly", "Weekly", "Biweekly", "Quarterly", "Annual"} and amount_consistency >= 0.85 and not is_p2p_kw:
            classification = "Likely Subscription"
        elif is_p2p_kw and not is_sub_kw and not is_bill_kw:
            classification = "Repeated P2P Transfer"
        else:
            classification = "Uncertain Recurring Pattern"

        # Compute confidence score (0..1)
        count_factor = min(1.0, len(unique_days) / 4.0)
        interval_reg = max(0.0, 1.0 - (interval_std / max(median_interval, 1.0))) if len(day_diffs) > 1 else (0.75 if cadence_score >= 0.8 else 0.35)
        kw_bonus = 0.12 if (is_sub_kw or is_bill_kw) else 0.0
        confidence = (
            0.35 * amount_consistency
            + 0.35 * cadence_score
            + 0.20 * count_factor
            + 0.10 * interval_reg
            + kw_bonus
        )
        if cadence == "Same-Day / Burst":
            confidence = min(confidence, 0.35)
        confidence = round(max(0.15, min(0.99, confidence)), 2)

        last_paid = grp_sorted["date"].max()
        next_expected = (
            (last_paid + pd.Timedelta(days=round(median_interval))).strftime("%Y-%m-%d")
            if median_interval >= 5 and cadence != "Irregular"
            else ""
        )
        display_merchant = str(grp_sorted["merchant"].mode().iloc[0])
        reason = (
            f"{len(grp_sorted)} payments averaging ₹{avg_amt:,.2f} "
            f"(amount consistency {amount_consistency * 100:.0f}%, cadence: {cadence}"
            + (f", ~every {median_interval:.0f} days" if median_interval > 0 else "")
            + ")."
        )
        annual_mult = _CADENCE_ANNUAL_MULTIPLIERS.get(cadence, 0)
        annualized_amt = round(avg_amt * annual_mult, 2) if annual_mult else 0.0
        results.append(
            {
                "merchant": display_merchant,
                "classification": classification,
                "cadence": cadence,
                "payments": int(len(grp_sorted)),
                "average_amount": round(avg_amt, 2),
                "annualized_amount": annualized_amt,
                "total_spent": round(float(sum(amounts)), 2),
                "avg_interval_days": round(median_interval, 1),
                "amount_consistency": round(amount_consistency, 2),
                "confidence_score": confidence,
                "last_paid": last_paid.strftime("%Y-%m-%d"),
                "next_expected": next_expected,
                "reason": reason,
            }
        )

    results.sort(key=lambda x: (x["confidence_score"], x["total_spent"]), reverse=True)
    return results


def detect_possible_duplicates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect candidate duplicate expenses with confidence scores. Never labels fraud."""
    if not rows:
        return []
    df = _to_df(rows)
    exp = df[df["direction"] == "expense"].copy()
    if len(exp) < 2:
        return []

    records = exp.reset_index(drop=True).to_dict("records")
    n = len(records)
    visited: set[int] = set()
    groups: list[dict[str, Any]] = []

    for i in range(n):
        if i in visited:
            continue
        ri = records[i]
        group_indices = [i]
        best_conf = 0.0
        basis_set: set[str] = set()

        for j in range(i + 1, n):
            if j in visited:
                continue
            rj = records[j]
            if abs(float(ri["amount"]) - float(rj["amount"])) > 0.01:
                continue

            ref_i = str(ri.get("reference_number") or "").strip()
            ref_j = str(rj.get("reference_number") or "").strip()
            day_diff = abs((ri["date"] - rj["date"]).days)
            desc_sim = SequenceMatcher(
                None,
                str(ri["description"]).lower().strip(),
                str(rj["description"]).lower().strip(),
            ).ratio()
            same_merchant = (
                str(ri["merchant"]).lower().strip() == str(rj["merchant"]).lower().strip()
                and str(ri["merchant"]).lower().strip() != "unknown"
            )

            conf = 0.0
            basis = ""
            if ref_i and ref_j and ref_i == ref_j:
                conf = 0.98
                basis = "Matching reference number and identical amount"
            elif day_diff == 0 and desc_sim >= 0.95 and same_merchant:
                conf = 0.92
                basis = "Same date, identical amount, merchant, and description"
            elif day_diff == 0 and (same_merchant or desc_sim >= 0.72):
                conf = 0.78
                basis = "Same date, identical amount, and similar merchant/description"
            elif day_diff == 1 and same_merchant and desc_sim >= 0.80:
                conf = 0.62
                basis = "Adjacent date (1 day apart), identical amount and merchant"

            if conf > 0:
                group_indices.append(j)
                best_conf = max(best_conf, conf)
                basis_set.add(basis)

        if len(group_indices) > 1:
            for idx in group_indices:
                visited.add(idx)
            sample = records[group_indices[0]]
            refs = sorted({str(records[k].get("reference_number") or "").strip() for k in group_indices if str(records[k].get("reference_number") or "").strip()})
            groups.append(
                {
                    "date": sample["date"].strftime("%Y-%m-%d"),
                    "merchant": str(sample["merchant"]),
                    "description": str(sample["description"]),
                    "amount": round(float(sample["amount"]), 2),
                    "occurrences": len(group_indices),
                    "confidence_score": round(best_conf, 2),
                    "match_basis": "; ".join(sorted(basis_set)),
                    "reference_numbers": refs,
                    "note": "Candidate for manual review; not proof of fraud or bank error.",
                }
            )

    groups.sort(key=lambda g: (g["confidence_score"], g["amount"]), reverse=True)
    return groups


def detect_unusual_transactions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect statistically unusual transactions with clear, explainable reasons."""
    if not rows:
        return []
    df = _to_df(rows)
    exp = df[df["direction"] == "expense"].copy()
    if len(exp) < 4:
        return []

    global_mean = float(exp["amount"].mean())
    global_std = float(exp["amount"].std(ddof=0))
    global_thresh = global_mean + 2.0 * global_std if global_std > 0 else float("inf")

    cat_stats: dict[str, dict[str, float]] = {}
    for cat, cgrp in exp.groupby("category"):
        if len(cgrp) >= 3:
            q1 = float(cgrp["amount"].quantile(0.25))
            q3 = float(cgrp["amount"].quantile(0.75))
            iqr = q3 - q1
            cat_stats[str(cat)] = {
                "median": float(cgrp["amount"].median()),
                "mean": float(cgrp["amount"].mean()),
                "iqr_thresh": q3 + 1.5 * iqr,
            }

    anomalies: list[dict[str, Any]] = []
    for row in exp.itertuples():
        amt = float(row.amount)
        reasons: list[str] = []
        severity = 0.0

        if global_std > 0 and amt > global_thresh:
            z = (amt - global_mean) / global_std
            severity = max(severity, z)
            reasons.append(
                f"₹{amt:,.2f} is {z:.1f} SD above overall mean (₹{global_mean:,.2f}, threshold ₹{global_thresh:,.2f})"
            )

        cs = cat_stats.get(str(row.category))
        if cs and amt > max(cs["iqr_thresh"], cs["median"] * 2.5, 500.0):
            mult = amt / cs["median"] if cs["median"] > 0 else 0.0
            severity = max(severity, mult)
            reasons.append(
                f"{mult:.1f}x higher than typical {row.category} median (₹{cs['median']:,.2f})"
            )

        if reasons:
            anomalies.append(
                {
                    "date": row.date.strftime("%Y-%m-%d"),
                    "merchant": str(row.merchant),
                    "description": str(row.description),
                    "amount": round(amt, 2),
                    "category": str(row.category),
                    "severity_score": round(severity, 2),
                    "reason": "; ".join(reasons) + ".",
                }
            )

    anomalies.sort(key=lambda a: (a["severity_score"], a["amount"]), reverse=True)
    return anomalies


def analyze_monthly_spending(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute monthly income, expense, net cash flow, and savings rate series."""
    if not rows:
        return {"months": [], "average_monthly_expense": 0.0, "average_monthly_income": 0.0}
    df = _to_df(rows)
    df["month"] = df["date"].dt.to_period("M").astype(str)
    all_months = sorted(df["month"].unique().tolist())

    monthly_rows: list[dict[str, Any]] = []
    for m in all_months:
        sub = df[df["month"] == m]
        inc = float(sub.loc[sub["direction"] == "income", "amount"].sum())
        exp = float(sub.loc[sub["direction"] == "expense", "amount"].sum())
        net = inc - exp
        sr = (net / inc * 100.0) if inc > 0 else 0.0
        monthly_rows.append(
            {
                "month": m,
                "income": round(inc, 2),
                "expense": round(exp, 2),
                "net": round(net, 2),
                "savings_rate": round(sr, 1),
                "transaction_count": int(len(sub)),
            }
        )

    avg_exp = float(np.mean([x["expense"] for x in monthly_rows])) if monthly_rows else 0.0
    avg_inc = float(np.mean([x["income"] for x in monthly_rows])) if monthly_rows else 0.0
    return {
        "months": monthly_rows,
        "average_monthly_expense": round(avg_exp, 2),
        "average_monthly_income": round(avg_inc, 2),
    }


def compare_months(
    rows: list[dict[str, Any]], month_a: str | None = None, month_b: str | None = None
) -> dict[str, Any]:
    """Compare spending and category drivers between two months (defaults to latest two)."""
    if not rows:
        return {"comparable": False, "reason": "No transactions available."}
    df = _to_df(rows)
    df["month"] = df["date"].dt.to_period("M").astype(str)
    months = sorted(df["month"].unique().tolist())
    if len(months) < 2:
        only = months[0] if months else None
        return {
            "comparable": False,
            "current_month": only,
            "previous_month": None,
            "reason": "Need transactions across at least 2 distinct months to compare.",
        }

    prev_m = month_a if month_a in months else months[-2]
    curr_m = month_b if month_b in months else months[-1]

    prev_df = df[df["month"] == prev_m]
    curr_df = df[df["month"] == curr_m]

    prev_exp = float(prev_df.loc[prev_df["direction"] == "expense", "amount"].sum())
    curr_exp = float(curr_df.loc[curr_df["direction"] == "expense", "amount"].sum())
    prev_inc = float(prev_df.loc[prev_df["direction"] == "income", "amount"].sum())
    curr_inc = float(curr_df.loc[curr_df["direction"] == "income", "amount"].sum())

    exp_delta = curr_exp - prev_exp
    exp_pct = _pct_change(prev_exp, curr_exp)

    prev_cats = prev_df[prev_df["direction"] == "expense"].groupby("category")["amount"].sum().to_dict()
    curr_cats = curr_df[curr_df["direction"] == "expense"].groupby("category")["amount"].sum().to_dict()
    all_cats = sorted(set(prev_cats.keys()) | set(curr_cats.keys()))

    drivers: list[dict[str, Any]] = []
    for cat in all_cats:
        p_val = float(prev_cats.get(cat, 0.0))
        c_val = float(curr_cats.get(cat, 0.0))
        delta = c_val - p_val
        pct = _pct_change(p_val, c_val)
        drivers.append(
            {
                "category": cat,
                "previous_amount": round(p_val, 2),
                "current_amount": round(c_val, 2),
                "delta": round(delta, 2),
                "delta_pct": pct,
            }
        )

    increases = sorted([d for d in drivers if d["delta"] > 0], key=lambda x: x["delta"], reverse=True)
    decreases = sorted([d for d in drivers if d["delta"] < 0], key=lambda x: x["delta"])

    return {
        "comparable": True,
        "previous_month": prev_m,
        "current_month": curr_m,
        "previous_expense": round(prev_exp, 2),
        "current_expense": round(curr_exp, 2),
        "expense_delta": round(exp_delta, 2),
        "expense_delta_pct": round(exp_pct, 1),
        "previous_income": round(prev_inc, 2),
        "current_income": round(curr_inc, 2),
        "top_increases": increases[:5],
        "top_decreases": decreases[:5],
        "category_deltas": drivers,
    }


def analyze_category_spending(
    rows: list[dict[str, Any]], essential_categories: list[str] | set[str] | None = None
) -> list[dict[str, Any]]:
    """Analyze spending by category with Essential vs Discretionary classification and trends."""
    if not rows:
        return []
    df = _to_df(rows)
    df["month"] = df["date"].dt.to_period("M").astype(str)
    all_months = sorted(df["month"].unique().tolist())
    exp = df[df["direction"] == "expense"].copy()
    if exp.empty:
        return []

    essentials = {
        normalize_category_name(c).lower()
        for c in (essential_categories if essential_categories is not None else DEFAULT_ESSENTIAL_CATEGORIES)
    }
    n_months = max(1, len(all_months))
    total_exp = float(exp["amount"].sum())

    cat_rows: list[dict[str, Any]] = []
    for cat, grp in exp.groupby("category"):
        amt = float(grp["amount"].sum())
        share = (amt / total_exp * 100.0) if total_exp > 0 else 0.0
        kind = "Essential" if normalize_category_name(cat).lower() in essentials else "Discretionary"
        trend_pct = 0.0
        if len(all_months) >= 2:
            prev_v = float(grp.loc[grp["month"] == all_months[-2], "amount"].sum())
            curr_v = float(grp.loc[grp["month"] == all_months[-1], "amount"].sum())
            trend_pct = _pct_change(prev_v, curr_v)
        cat_rows.append(
            {
                "category": str(cat),
                "amount": round(amt, 2),
                "monthly_average": round(amt / n_months, 2),
                "share_pct": round(share, 1),
                "count": int(len(grp)),
                "category_type": kind,
                "mom_change_pct": trend_pct,
            }
        )

    cat_rows.sort(key=lambda x: x["amount"], reverse=True)
    return cat_rows


def calculate_savings_opportunities(
    rows: list[dict[str, Any]],
    savings_goal: float = 2000.0,
    budgets: list[dict[str, Any]] | None = None,
    essential_categories: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Generate explainable savings suggestions grounded in income, trends, category type, and budgets."""
    if not rows:
        return {
            "savings_goal": round(float(savings_goal), 2),
            "calculated_baseline": {},
            "savings_suggestions": [],
            "unallocated_savings_goal": round(float(savings_goal), 2),
        }

    monthly_info = analyze_monthly_spending(rows)
    n_months = max(1, len(monthly_info["months"]))
    avg_inc = monthly_info["average_monthly_income"]
    avg_exp = monthly_info["average_monthly_expense"]
    current_surplus = round(avg_inc - avg_exp, 2)

    cat_rows = analyze_category_spending(rows, essential_categories=essential_categories)
    recurring = identify_recurring_payments(rows)
    likely_subs = [r for r in recurring if r["classification"] == "Likely Subscription"]

    budget_map = {normalize_category_name(b["category"]).lower(): float(b["monthly_limit"]) for b in (budgets or [])}

    # Prioritize Discretionary & rising categories before Essential ones
    def _priority_key(c: dict[str, Any]) -> tuple[int, float, float]:
        is_disc = 1 if c["category_type"] == "Discretionary" else 0
        rising_bonus = max(0.0, c["mom_change_pct"])
        return (is_disc, rising_bonus, c["monthly_average"])

    ranked = sorted(cat_rows, key=_priority_key, reverse=True)
    remaining = float(savings_goal)
    suggestions: list[dict[str, Any]] = []

    for item in ranked:
        if remaining <= 0:
            break
        m_avg = float(item["monthly_average"])
        if m_avg <= 0:
            continue
        is_disc = item["category_type"] == "Discretionary"
        # Conservative cap: up to 20% for rising discretionary, 15% for other discretionary, 8% for essentials
        max_pct = 0.20 if (is_disc and item["mom_change_pct"] > 5) else (0.15 if is_disc else 0.08)
        existing_budget = budget_map.get(item["category"].lower())
        if existing_budget and m_avg <= existing_budget:
            # Category is already within user's existing budget; apply minimal reduction unless needed
            max_pct = min(max_pct, 0.05)

        candidate_cut = round(min(m_avg * max_pct, remaining), 2)
        if candidate_cut > 0:
            suggested_limit = round(max(0.01, m_avg - candidate_cut), 2)
            reason_parts = [
                f"{item['category_type']} spend averaging ₹{m_avg:,.0f}/mo"
            ]
            if item["mom_change_pct"] > 5:
                reason_parts.append(f"up {item['mom_change_pct']:.0f}% MoM")
            if existing_budget:
                reason_parts.append(f"existing budget ₹{existing_budget:,.0f}")
            suggestions.append(
                {
                    "category": item["category"],
                    "category_type": item["category_type"],
                    "current_monthly_avg": round(m_avg, 2),
                    "monthly_reduction_target": candidate_cut,
                    "suggested_monthly_budget": suggested_limit,
                    "priority": "High" if is_disc and item["mom_change_pct"] > 5 else ("Medium" if is_disc else "Low"),
                    "basis": "; ".join(reason_parts) + " (recommendation for review).",
                }
            )
            remaining = round(max(0.0, remaining - candidate_cut), 2)

    sub_potential = round(sum(s["average_amount"] for s in likely_subs), 2)
    return {
        "savings_goal": round(float(savings_goal), 2),
        "calculated_baseline": {
            "months_observed": n_months,
            "avg_monthly_income": round(avg_inc, 2),
            "avg_monthly_expense": round(avg_exp, 2),
            "current_monthly_surplus": current_surplus,
            "subscription_candidates_monthly_total": sub_potential,
        },
        "savings_suggestions": suggestions,
        "subscription_review_candidates": likely_subs[:5],
        "unallocated_savings_goal": round(max(0.0, remaining), 2),
        "note": "Historical averages are calculated from uploaded transactions; reduction targets are estimates for user review.",
    }


def compute_financial_health(
    total_income: float,
    total_expense: float,
    cat_rows: list[dict[str, Any]],
    duplicates: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute a transparent 0-100 financial health score from observed metrics."""
    if total_income <= 0 and total_expense <= 0:
        return {"score": 0, "rating": "No Data", "factors": ["Upload transactions to evaluate health."]}

    net = total_income - total_expense
    savings_rate = (net / total_income * 100.0) if total_income > 0 else -100.0

    # 1. Savings rate (0-45 pts)
    if savings_rate >= 25:
        sr_pts = 45
    elif savings_rate >= 15:
        sr_pts = 35
    elif savings_rate >= 5:
        sr_pts = 24
    elif savings_rate >= 0:
        sr_pts = 14
    else:
        sr_pts = 5

    # 2. Cash flow cushion (0-25 pts)
    cf_pts = 25 if net > 0 else (10 if total_income == 0 else 5)

    # 3. Discretionary balance (0-15 pts)
    disc_amt = sum(c["amount"] for c in cat_rows if c["category_type"] == "Discretionary")
    disc_share = (disc_amt / total_expense * 100.0) if total_expense > 0 else 0.0
    disc_pts = 15 if disc_share <= 45 else (10 if disc_share <= 65 else 5)

    # 4. Anomaly & duplicate cleanliness (0-15 pts)
    penalty = min(12, len(duplicates) * 3 + len(anomalies) * 2)
    clean_pts = 15 - penalty

    score = max(0, min(100, sr_pts + cf_pts + disc_pts + clean_pts))
    rating = "Healthy" if score >= 75 else ("Moderate" if score >= 50 else "Needs Attention")

    factors = [
        f"Savings rate: {savings_rate:.1f}% ({'healthy cushion' if savings_rate >= 15 else 'room to improve'})",
        f"Discretionary spending share: {disc_share:.1f}% of expenses",
        f"Review flags: {len(duplicates)} duplicate candidate(s), {len(anomalies)} unusual expense(s)",
    ]
    return {"score": int(score), "rating": rating, "factors": factors, "savings_rate": round(savings_rate, 1)}


def compute_overview_metrics(
    rows: list[dict[str, Any]],
    *,
    period: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
    essential_categories: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Compute complete overview metrics and chart datasets for the selected date range."""
    filtered, period_meta = filter_transactions_by_period(
        rows, period=period, start_date=start_date, end_date=end_date
    )
    if not filtered:
        return {
            "transaction_count": 0,
            "total_income": 0.0,
            "total_expense": 0.0,
            "net_cash_flow": 0.0,
            "savings_rate": 0.0,
            "monthly_cashflow": [],
            "category_spending": [],
            "top_categories": [],
            "recent_transactions": [],
            "financial_health": compute_financial_health(0, 0, [], [], []),
            "period_meta": period_meta,
        }

    df = _to_df(filtered)
    total_income = round(float(df.loc[df["direction"] == "income", "amount"].sum()), 2)
    total_expense = round(float(df.loc[df["direction"] == "expense", "amount"].sum()), 2)
    net = round(total_income - total_expense, 2)
    savings_rate = round((net / total_income * 100.0), 1) if total_income > 0 else 0.0

    monthly_info = analyze_monthly_spending(filtered)
    cat_rows = analyze_category_spending(filtered, essential_categories=essential_categories)
    duplicates = detect_possible_duplicates(filtered)
    anomalies = detect_unusual_transactions(filtered)
    health = compute_financial_health(total_income, total_expense, cat_rows, duplicates, anomalies)

    recent = sorted(filtered, key=lambda r: (str(r.get("date", "")), int(r.get("id", 0))), reverse=True)[:10]

    return {
        "transaction_count": len(filtered),
        "total_income": total_income,
        "total_expense": total_expense,
        "net_cash_flow": net,
        "savings_rate": savings_rate,
        "monthly_cashflow": monthly_info["months"],
        "category_spending": cat_rows,
        "top_categories": cat_rows[:5],
        "recent_transactions": recent,
        "financial_health": health,
        "period_meta": period_meta,
    }


def investigate(
    rows: list[dict[str, Any]],
    savings_goal: float = 2000.0,
    budgets: list[dict[str, Any]] | None = None,
    essential_categories: list[str] | set[str] | None = None,
) -> dict[str, Any]:
    """Run full deterministic financial analysis (backwards-compatible + enriched)."""
    if not rows:
        raise ValueError("Upload transactions before investigating.")
    df = _to_df(rows)
    exp = df[df["direction"] == "expense"]
    inc = df[df["direction"] == "income"]

    total_exp = round(float(exp["amount"].sum()), 2)
    total_inc = round(float(inc["amount"].sum()), 2)
    net = round(total_inc - total_exp, 2)

    monthly_info = analyze_monthly_spending(rows)
    monthly_spending = [{"month": m["month"], "amount": m["expense"]} for m in monthly_info["months"]]
    month_comparison = compare_months(rows)
    cat_rows = analyze_category_spending(rows, essential_categories=essential_categories)
    recurring = identify_recurring_payments(rows)
    duplicates = detect_possible_duplicates(rows)
    anomalies = detect_unusual_transactions(rows)
    savings = calculate_savings_opportunities(
        rows, savings_goal=savings_goal, budgets=budgets, essential_categories=essential_categories
    )
    health = compute_financial_health(total_inc, total_exp, cat_rows, duplicates, anomalies)

    return {
        "transaction_count": len(df),
        "total_expense": total_exp,
        "total_income": total_inc,
        "net_cash_flow": net,
        "savings_rate": round((net / total_inc * 100.0), 1) if total_inc > 0 else 0.0,
        "monthly_spending": monthly_spending,
        "monthly_cashflow": monthly_info["months"],
        "month_comparison": month_comparison,
        "category_spending": cat_rows,
        "recurring_candidates": recurring,
        "duplicate_candidates": duplicates,
        "unusual_transactions": anomalies,
        "savings_goal": round(float(savings_goal), 2),
        "savings_suggestions": savings["savings_suggestions"],
        "calculated_baseline": savings["calculated_baseline"],
        "unallocated_savings_goal": savings["unallocated_savings_goal"],
        "financial_health": health,
    }
