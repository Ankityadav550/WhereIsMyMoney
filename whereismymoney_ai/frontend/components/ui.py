from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import streamlit as st

PERIOD_OPTIONS: dict[str, str] = {
    "All time": "all",
    "This month": "this_month",
    "Last month": "last_month",
    "Last 3 months": "last_3_months",
    "Last 6 months": "last_6_months",
    "Custom range": "custom",
}


def format_inr(value: float | int | None, decimals: int = 0) -> str:
    """Format a number in Indian Rupee notation."""
    val = float(value or 0.0)
    sign = "-" if val < 0 else ""
    abs_val = abs(val)
    if decimals > 0:
        formatted = f"{abs_val:,.{decimals}f}"
    else:
        formatted = f"{abs_val:,.0f}"
    return f"{sign}₹{formatted}"


def render_empty_state(page_hint: str = "") -> None:
    """Render a clean onboarding banner when no transactions are imported yet."""
    st.info(
        "Upload a Paytm Excel statement, CSV, Excel, or PDF statement from the sidebar to unlock live analytics and AI investigations."
        + (f" {page_hint}" if page_hint else ""),
        icon=":material/upload_file:",
        title="No transactions imported yet",
    )


def render_period_filter(key_prefix: str) -> tuple[str, str | None, str | None]:
    """Render date-range controls and return (period_code, start_date_iso, end_date_iso)."""
    with st.container(horizontal=True, vertical_alignment="center"):
        selected_label = st.segmented_control(
            "Date range",
            list(PERIOD_OPTIONS.keys()),
            default="All time",
            required=True,
            key=f"{key_prefix}_period_label",
            label_visibility="collapsed",
        )
    period_code = PERIOD_OPTIONS.get(selected_label or "All time", "all")
    start_iso: str | None = None
    end_iso: str | None = None

    if period_code == "custom":
        c1, c2 = st.columns(2)
        with c1:
            d_start = st.date_input(
                "Start date",
                value=date(2025, 1, 1),
                key=f"{key_prefix}_start_date",
            )
        with c2:
            d_end = st.date_input(
                "End date",
                value=date.today(),
                key=f"{key_prefix}_end_date",
            )
        start_iso = d_start.strftime("%Y-%m-%d")
        end_iso = d_end.strftime("%Y-%m-%d")

    return period_code, start_iso, end_iso


def render_card_header(title: str, caption: str | None = None, *, badge: str | None = None) -> None:
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container(gap=None):
            badge_str = f" {badge}" if badge else ""
            st.markdown(f"**{title}**{badge_str}")
            if caption:
                st.caption(caption)


def echarts_monthly_trend(monthly_df: pd.DataFrame, *, key: str) -> None:
    if monthly_df.empty:
        st.caption("No monthly data available for this range.")
        return
    src = monthly_df[["month", "expense"]].copy()
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "₹%,.0f"},
            "grid": {"left": 56, "right": 20, "top": 24, "bottom": 36},
            "dataset": {"source": src},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "line",
                    "name": "Expenses",
                    "smooth": True,
                    "symbolSize": 7,
                    "areaStyle": {"opacity": 0.18},
                    "encode": {"x": "month", "y": "expense"},
                }
            ],
        },
        height=290,
        key=key,
        alt="Monthly expense trend over the selected period",
    )


def echarts_income_vs_expense(monthly_df: pd.DataFrame, *, key: str) -> None:
    if monthly_df.empty:
        st.caption("No monthly cash-flow data available for this range.")
        return
    src = monthly_df[["month", "income", "expense"]].copy()
    st.echarts_chart(
        {
            "legend": {"top": 0},
            "tooltip": {"trigger": "axis", "valueFormatter": "₹%,.0f"},
            "grid": {"left": 56, "right": 20, "top": 38, "bottom": 36},
            "dataset": {"source": src},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "series": [
                {
                    "type": "bar",
                    "name": "Income",
                    "itemStyle": {"color": "#34D399"},
                    "encode": {"x": "month", "y": "income"},
                },
                {
                    "type": "bar",
                    "name": "Expenses",
                    "itemStyle": {"color": "#F87171"},
                    "encode": {"x": "month", "y": "expense"},
                },
            ],
        },
        height=290,
        key=key,
        alt="Monthly income compared against expenses",
    )


def echarts_category_donut(cat_df: pd.DataFrame, *, key: str) -> None:
    if cat_df.empty:
        st.caption("No category spending data available.")
        return
    src = cat_df[["category", "amount"]].copy()
    st.echarts_chart(
        {
            "tooltip": {"trigger": "item", "formatter": "{b}: ₹{c} ({d}%)"},
            "legend": {"type": "scroll", "orient": "horizontal", "bottom": 0},
            "dataset": {"source": src},
            "series": [
                {
                    "type": "pie",
                    "radius": ["46%", "74%"],
                    "center": ["50%", "44%"],
                    "label": {"show": False},
                    "emphasis": {"label": {"show": True, "fontWeight": "bold"}},
                    "encode": {"itemName": "category", "value": "amount"},
                }
            ],
        },
        height=300,
        key=key,
        alt="Expense distribution across spending categories",
    )


def echarts_category_horizontal_bar(cat_df: pd.DataFrame, *, key: str) -> None:
    if cat_df.empty:
        st.caption("No category data available.")
        return
    ordered = cat_df.sort_values("amount", ascending=True).copy()
    chart_height = max(240, 60 + 28 * len(ordered))
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "₹%,.0f"},
            "grid": {"left": 140, "right": 24, "top": 16, "bottom": 28},
            "dataset": {"source": ordered[["category", "amount"]]},
            "xAxis": {"type": "value", "axisLabel": {"formatter": "compact"}},
            "yAxis": {"type": "category"},
            "series": [
                {
                    "type": "bar",
                    "name": "Spend",
                    "encode": {"x": "amount", "y": "category"},
                }
            ],
        },
        height=chart_height,
        key=key,
        alt="Total spend ranked by category",
    )
