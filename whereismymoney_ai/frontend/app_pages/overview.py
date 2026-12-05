from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import (
    echarts_category_donut,
    echarts_category_horizontal_bar,
    echarts_income_vs_expense,
    echarts_monthly_trend,
    format_inr,
    render_card_header,
    render_empty_state,
    render_period_filter,
)
from services import api_client

st.caption("Executive financial snapshot calculated directly from your imported transactions.")

period_code, start_iso, end_iso = render_period_filter("overview")

try:
    data = api_client.get_overview(period=period_code, start_date=start_iso, end_date=end_iso)
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load overview")
    st.stop()

if data.get("transaction_count", 0) == 0:
    meta = data.get("period_meta") or {}
    if meta.get("anchor_date"):
        st.warning(
            f"No transactions fall within the selected date window ({meta.get('start_date')} to {meta.get('end_date')}). "
            f"Statement data spans {meta.get('dataset_min_date')} to {meta.get('dataset_max_date')}.",
            title="No matching transactions",
        )
    else:
        render_empty_state()
    st.stop()

meta = data.get("period_meta") or {}
if meta.get("start_date") and meta.get("end_date"):
    st.caption(
        f"Showing **{data['transaction_count']}** transactions from `{meta['start_date']}` to `{meta['end_date']}`."
    )

monthly_list = data.get("monthly_cashflow") or []
monthly_df = pd.DataFrame(monthly_list)
inc_spark = monthly_df["income"].tolist() if len(monthly_df) > 1 else None
exp_spark = monthly_df["expense"].tolist() if len(monthly_df) > 1 else None
net_spark = monthly_df["net"].tolist() if len(monthly_df) > 1 else None

health = data.get("financial_health") or {}
health_score = health.get("score", 0)
health_rating = health.get("rating", "Moderate")

with st.grid(4, gap="medium"):
    st.metric(
        "Total income",
        format_inr(data.get("total_income", 0)),
        border=True,
        height="stretch",
        chart_data=inc_spark,
        chart_type="bar" if inc_spark else "line",
    )
    st.metric(
        "Total expenses",
        format_inr(data.get("total_expense", 0)),
        border=True,
        height="stretch",
        chart_data=exp_spark,
        chart_type="line",
    )
    net_val = float(data.get("net_cash_flow", 0.0))
    st.metric(
        "Net cash flow",
        format_inr(net_val),
        delta=f"{data.get('savings_rate', 0):.1f}% savings rate",
        delta_color="normal" if net_val >= 0 else "inverse",
        border=True,
        height="stretch",
        chart_data=net_spark,
        chart_type="area" if net_spark else "line",
    )
    st.metric(
        "Financial health",
        f"{health_score} / 100",
        delta=health_rating,
        delta_color="normal" if health_score >= 70 else ("off" if health_score >= 50 else "inverse"),
        border=True,
        height="stretch",
        help="Computed from savings rate, cash flow cushion, discretionary balance, and review flags.",
    )

col_left, col_right = st.columns(2, gap="medium")
with col_left:
    with st.container(border=True):
        render_card_header("Monthly spending trend", "Observed expense trajectory by month")
        echarts_monthly_trend(monthly_df, key="ov_monthly_trend")

with col_right:
    with st.container(border=True):
        render_card_header("Income vs. expenses", "Monthly cash-flow comparison")
        echarts_income_vs_expense(monthly_df, key="ov_income_vs_expense")

cat_df = pd.DataFrame(data.get("category_spending") or [])
top_df = pd.DataFrame(data.get("top_categories") or [])

c_cat1, c_cat2 = st.columns([1.1, 1.2], gap="medium")
with c_cat1:
    with st.container(border=True):
        render_card_header("Category-wise spending", "Share of total expenses by category")
        echarts_category_donut(cat_df, key="ov_category_donut")

with c_cat2:
    with st.container(border=True):
        render_card_header("Top spending categories", "Highest expense categories in selected period")
        echarts_category_horizontal_bar(top_df, key="ov_top_categories")

b_left, b_right = st.columns([1.5, 1.0], gap="medium")
with b_left:
    with st.container(border=True):
        render_card_header("Recent transactions", "Latest imported entries in this period")
        rec_df = pd.DataFrame(data.get("recent_transactions") or [])
        if not rec_df.empty:
            show_cols = [c for c in ["date", "merchant", "category", "direction", "amount", "description"] if c in rec_df.columns]
            st.dataframe(
                rec_df[show_cols],
                hide_index=True,
                width="stretch",
                column_config={
                    "amount": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
                    "direction": st.column_config.TextColumn("Type"),
                },
                alt="Recent transactions in selected date range",
            )

with b_right:
    with st.container(border=True):
        badge = (
            ":green-badge[:material/verified: Healthy]"
            if health_score >= 75
            else (":yellow-badge[:material/info: Moderate]" if health_score >= 50 else ":red-badge[:material/warning: Needs Attention]")
        )
        render_card_header("Monthly health breakdown", "Score components from real data", badge=badge)
        for factor in health.get("factors") or []:
            st.markdown(f"- {factor}")
        if not cat_df.empty:
            disc_amt = float(cat_df.loc[cat_df["category_type"] == "Discretionary", "amount"].sum())
            ess_amt = float(cat_df.loc[cat_df["category_type"] == "Essential", "amount"].sum())
            st.divider()
            m1, m2 = st.columns(2)
            m1.metric("Essential spend", format_inr(ess_amt))
            m2.metric("Discretionary spend", format_inr(disc_amt))
