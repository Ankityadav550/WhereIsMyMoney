from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import (
    echarts_category_horizontal_bar,
    format_inr,
    render_card_header,
    render_empty_state,
    render_period_filter,
)
from services import api_client

st.caption("Month-over-month spending drivers, Essential vs. Discretionary split, explainable anomalies, and duplicate candidates.")

period_code, start_iso, end_iso = render_period_filter("intel")

try:
    intel_data = api_client.get_spending_intelligence(
        period=period_code, start_date=start_iso, end_date=end_iso
    )
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load spending intelligence")
    st.stop()

cats = intel_data.get("categories") or []
if not cats:
    render_empty_state()
    st.stop()

comp = intel_data.get("month_comparison") or {}
anomalies = intel_data.get("unusual_transactions") or []
dups = intel_data.get("duplicate_candidates") or []

if comp.get("comparable"):
    delta = float(comp.get("expense_delta", 0.0))
    pct = float(comp.get("expense_delta_pct", 0.0))
    with st.grid(4, gap="medium"):
        st.metric(
            f"Previous ({comp['previous_month']})",
            format_inr(comp.get("previous_expense", 0)),
            border=True,
            height="stretch",
        )
        st.metric(
            f"Latest ({comp['current_month']})",
            format_inr(comp.get("current_expense", 0)),
            delta=f"{delta:+,.0f} ({pct:+.1f}%)",
            delta_color="inverse",
            border=True,
            height="stretch",
        )
        st.metric("Unusual flags", str(len(anomalies)), border=True, height="stretch")
        st.metric("Duplicate candidates", str(len(dups)), border=True, height="stretch")
else:
    st.info(comp.get("reason", "Upload multiple months to compare month-over-month changes."))

col1, col2 = st.columns([1.2, 1.0], gap="medium")
cat_df = pd.DataFrame(cats)

with col1:
    with st.container(border=True):
        render_card_header("Category intelligence", "Essential vs. Discretionary breakdown & MoM change")
        st.dataframe(
            cat_df,
            hide_index=True,
            width="stretch",
            column_config={
                "amount": st.column_config.NumberColumn("Total (₹)", format="₹%.2f"),
                "monthly_average": st.column_config.NumberColumn("Monthly Avg (₹)", format="₹%.2f"),
                "share_pct": st.column_config.NumberColumn("Share %", format="%.1f%%"),
                "mom_change_pct": st.column_config.NumberColumn("MoM %", format="%.1f%%"),
            },
            alt="Category spending intelligence table",
        )

with col2:
    with st.container(border=True):
        render_card_header("Essential vs. Discretionary split", "Ranked by total spend")
        echarts_category_horizontal_bar(cat_df, key="intel_cat_bar")

if comp.get("comparable") and comp.get("category_deltas"):
    with st.container(border=True):
        render_card_header(
            f"Category drivers ({comp['previous_month']} → {comp['current_month']})",
            "Categories driving spending increases or decreases",
        )
        delta_df = pd.DataFrame(comp["category_deltas"])
        st.dataframe(
            delta_df,
            hide_index=True,
            width="stretch",
            column_config={
                "previous_amount": st.column_config.NumberColumn("Previous (₹)", format="₹%.2f"),
                "current_amount": st.column_config.NumberColumn("Current (₹)", format="₹%.2f"),
                "delta": st.column_config.NumberColumn("Change (₹)", format="₹%.2f"),
                "delta_pct": st.column_config.NumberColumn("Change %", format="%.1f%%"),
            },
            alt="Month-over-month category changes",
        )

c_anom, c_dup = st.columns(2, gap="medium")
with c_anom:
    with st.container(border=True):
        render_card_header(
            "Explainable unusual transactions",
            "Statistical Z-score and per-category IQR outliers",
            badge=f":orange-badge[{len(anomalies)} flagged]" if anomalies else ":green-badge[None]",
        )
        if anomalies:
            st.dataframe(
                pd.DataFrame(anomalies),
                hide_index=True,
                width="stretch",
                column_config={"amount": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f")},
                alt="Unusual spending transactions with explanations",
            )
        else:
            st.caption("No statistically unusual spending spikes in this period.")

with c_dup:
    with st.container(border=True):
        render_card_header(
            "Possible duplicate charges",
            "Candidates for manual review only — never labeled fraud automatically",
            badge=f":yellow-badge[{len(dups)} group(s)]" if dups else ":green-badge[None]",
        )
        if dups:
            st.dataframe(
                pd.DataFrame(dups),
                hide_index=True,
                width="stretch",
                column_config={
                    "amount": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
                    "confidence_score": st.column_config.ProgressColumn("Confidence", min_value=0.0, max_value=1.0, format="%.2f"),
                },
                alt="Candidate duplicate transaction groups",
            )
        else:
            st.caption("No possible duplicate groups detected in this period.")
