from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import format_inr, render_card_header
from services import api_client

st.caption("Set category monthly limits, track observed usage against budgets, and manage review reminders.")

try:
    budgets = api_client.get_budgets()
    reminders = api_client.get_reminders()
    txns = api_client.get_transactions()
    settings = api_client.get_settings()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load planner data")
    st.stop()

# Compute latest month or average monthly spend per category from real transactions
cat_spend_map: dict[str, float] = {}
latest_month_label = "No transactions"
suggested_limits: list[dict] = []

if txns:
    df = pd.DataFrame(txns)
    df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")
    exp = df[df["direction"] == "expense"].copy()
    if not exp.empty:
        exp["month"] = exp["date_dt"].dt.to_period("M").astype(str)
        latest_m = sorted(exp["month"].unique().tolist())[-1]
        latest_month_label = latest_m
        cat_spend_map = (
            exp[exp["month"] == latest_m].groupby("category")["amount"].sum().to_dict()
        )
    try:
        sav = api_client.get_savings_opportunities(float(settings.get("default_savings_goal", 3000)))
        suggested_limits = sav.get("savings_suggestions") or []
    except api_client.ApiError:
        suggested_limits = []

total_budgeted = sum(float(b["monthly_limit"]) for b in budgets)
total_tracked_spend = sum(float(cat_spend_map.get(b["category"], 0.0)) for b in budgets)

with st.grid(3, gap="medium"):
    st.metric("Active budgets", str(len(budgets)), border=True, height="stretch")
    st.metric("Total monthly budget", format_inr(total_budgeted), border=True, height="stretch")
    st.metric(
        f"Tracked spend ({latest_month_label})",
        format_inr(total_tracked_spend),
        delta=f"{(total_tracked_spend / total_budgeted * 100):.0f}% used" if total_budgeted > 0 else None,
        delta_color="inverse" if total_tracked_spend > total_budgeted else "normal",
        border=True,
        height="stretch",
    )

col_left, col_right = st.columns([1.4, 1.0], gap="medium")

with col_left:
    with st.container(border=True):
        render_card_header("Category budget usage", f"Compared against observed spend in {latest_month_label}")
        if not budgets:
            st.info("No category budgets set yet. Add one on the right or apply a suggested limit below.")
        else:
            for b in budgets:
                bid = int(b["id"])
                cat = str(b["category"])
                limit = float(b["monthly_limit"])
                spent = float(cat_spend_map.get(cat, 0.0))
                pct = (spent / limit) if limit > 0 else 0.0
                c_info, c_del = st.columns([4, 0.7], vertical_alignment="center")
                with c_info:
                    status_tag = ":red[Over budget]" if spent > limit else ":green[On track]"
                    st.markdown(
                        f"**{cat}** — {format_inr(spent, 2)} / {format_inr(limit, 2)} ({pct * 100:.0f}%) · {status_tag}"
                    )
                    st.progress(min(1.0, pct))
                with c_del:
                    if st.button("", icon=":material/delete:", key=f"del_budget_{bid}", help=f"Delete {cat} budget"):
                        api_client.remove_budget(bid)
                        st.rerun()

with col_right:
    with st.container(border=True):
        render_card_header("Create or update budget", "Persists in SQLite")
        known_cats = sorted(
            set(cat_spend_map.keys())
            | {b["category"] for b in budgets}
            | {"Food & Dining", "Transport", "Shopping", "Bills & Utilities", "Entertainment", "Health", "Other"}
        )
        with st.form("budget_create_form", border=False):
            sel_cat = st.selectbox("Category", known_cats)
            limit_val = st.number_input("Monthly limit (₹)", min_value=100.0, value=3000.0, step=250.0)
            submitted = st.form_submit_button("Save budget", type="primary", width="stretch")
            if submitted:
                api_client.save_budget(sel_cat, float(limit_val))
                st.success(f"Saved budget for {sel_cat}.")
                st.rerun()

if suggested_limits:
    with st.container(border=True):
        render_card_header("AI-suggested spending limits", "Calculated from your category averages and savings target")
        for idx, s in enumerate(suggested_limits):
            c_txt, c_act = st.columns([3.5, 1], vertical_alignment="center")
            with c_txt:
                st.markdown(
                    f"**{s['category']}** ({s['category_type']}): Current avg {format_inr(s['current_monthly_avg'])}/mo → "
                    f"Suggested limit **{format_inr(s['suggested_monthly_budget'])}/mo** "
                    f"(saves ~{format_inr(s['monthly_reduction_target'])})"
                )
            with c_act:
                if st.button("Apply limit", key=f"apply_sug_{idx}", width="stretch"):
                    api_client.save_budget(s["category"], float(s["suggested_monthly_budget"]))
                    st.rerun()

with st.container(border=True):
    render_card_header("Review reminders", "Manage reminders created manually or by the AI agent")
    if reminders:
        for r in reminders:
            rid = int(r["id"])
            status = r.get("status", "pending")
            c_r1, c_r2 = st.columns([3.8, 1.2], vertical_alignment="center")
            with c_r1:
                badge = ":green-badge[Done]" if status == "completed" else ":yellow-badge[Pending]"
                st.markdown(f"**{r['title']}** ({r['due_date']}) {badge}")
                if r.get("note"):
                    st.caption(r["note"])
            with c_r2:
                next_st = "completed" if status != "completed" else "pending"
                btn_lbl = "Mark done" if status != "completed" else "Reopen"
                if st.button(btn_lbl, key=f"rem_toggle_{rid}", width="stretch"):
                    api_client.set_reminder_status(rid, next_st)
                    st.rerun()
    else:
        st.caption("No reminders saved yet.")
