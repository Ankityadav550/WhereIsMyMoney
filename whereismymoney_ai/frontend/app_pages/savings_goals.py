from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import format_inr, render_card_header
from services import api_client

st.caption("Define savings targets, track progress in SQLite, and inspect savings opportunities grounded in your cash flow.")

try:
    goals = api_client.get_goals()
    settings = api_client.get_settings()
    txns = api_client.get_transactions()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load savings goals")
    st.stop()

default_monthly = float(settings.get("default_savings_goal", 3000.0))
total_target = sum(float(g["target_amount"]) for g in goals)
total_saved = sum(float(g["current_saved"]) for g in goals)
total_monthly_commit = sum(float(g.get("monthly_target", 0.0)) for g in goals if g.get("status") == "active")

with st.grid(4, gap="medium"):
    st.metric("Active goals", str(sum(1 for g in goals if g.get("status") == "active")), border=True, height="stretch")
    st.metric("Total target", format_inr(total_target), border=True, height="stretch")
    st.metric("Saved so far", format_inr(total_saved), border=True, height="stretch")
    st.metric("Monthly goal target", format_inr(total_monthly_commit or default_monthly), border=True, height="stretch")

c_left, c_right = st.columns([1.45, 1.0], gap="medium")

with c_left:
    with st.container(border=True):
        render_card_header("Your savings goals", "Update saved progress or mark goals completed")
        if not goals:
            st.info("Create your first savings goal on the right (e.g., Emergency Fund, Laptop, Vacation).")
        else:
            for g in goals:
                gid = int(g["id"])
                tgt = float(g["target_amount"])
                cur = float(g["current_saved"])
                m_tgt = float(g.get("monthly_target") or 0.0)
                pct = min(1.0, cur / tgt) if tgt > 0 else 0.0
                rem = max(0.0, tgt - cur)
                eta = f" · ~{rem / m_tgt:.1f} mo left" if m_tgt > 0 and rem > 0 else ""

                with st.container(border=True):
                    st.markdown(
                        f"**{g['name']}** — {format_inr(cur)} / {format_inr(tgt)} ({pct * 100:.0f}%){eta}"
                    )
                    st.progress(pct)
                    c_u1, c_u2, c_u3 = st.columns([1.5, 1.2, 0.7], vertical_alignment="bottom")
                    with c_u1:
                        new_saved = st.number_input(
                            "Saved amount (₹)",
                            min_value=0.0,
                            value=cur,
                            step=500.0,
                            key=f"goal_saved_{gid}",
                        )
                    with c_u2:
                        if st.button("Update", key=f"goal_upd_{gid}", width="stretch"):
                            status_val = "completed" if new_saved >= tgt else "active"
                            api_client.update_goal(gid, current_saved=float(new_saved), status=status_val)
                            st.rerun()
                    with c_u3:
                        if st.button("", icon=":material/delete:", key=f"goal_del_{gid}", help=f"Delete {g['name']}"):
                            api_client.delete_goal(gid)
                            st.rerun()

with c_right:
    with st.container(border=True):
        render_card_header("New savings goal", "Stored persistently in SQLite")
        with st.form("create_goal_form", border=False):
            g_name = st.text_input("Goal name", placeholder="e.g., Emergency Fund")
            g_target = st.number_input("Target amount (₹)", min_value=500.0, value=25000.0, step=1000.0)
            g_saved = st.number_input("Already saved (₹)", min_value=0.0, value=0.0, step=500.0)
            g_monthly = st.number_input("Monthly savings target (₹)", min_value=0.0, value=default_monthly, step=500.0)
            g_date = st.text_input("Target date (optional)", placeholder="e.g., 2025-12-31")
            if st.form_submit_button("Create goal", type="primary", width="stretch"):
                if not g_name.strip():
                    st.error("Enter a goal name.")
                else:
                    api_client.create_goal(g_name.strip(), float(g_target), float(g_saved), float(g_monthly), g_date.strip())
                    st.success(f"Created goal '{g_name.strip()}'.")
                    st.rerun()

if txns:
    goal_probe = total_monthly_commit if total_monthly_commit > 0 else default_monthly
    sav = api_client.get_savings_opportunities(goal_probe)
    base = sav.get("calculated_baseline") or {}
    with st.container(border=True):
        render_card_header(
            "Cash-flow capacity & savings opportunities",
            f"Evaluated for a {format_inr(goal_probe)}/month savings target",
        )
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Avg monthly income", format_inr(base.get("avg_monthly_income", 0)))
        b2.metric("Avg monthly expense", format_inr(base.get("avg_monthly_expense", 0)))
        b3.metric("Observed surplus/mo", format_inr(base.get("current_monthly_surplus", 0)))
        b4.metric("Sub candidates/mo", format_inr(base.get("subscription_candidates_monthly_total", 0)))

        sugs = sav.get("savings_suggestions") or []
        if sugs:
            st.dataframe(
                pd.DataFrame(sugs),
                hide_index=True,
                width="stretch",
                column_config={
                    "current_monthly_avg": st.column_config.NumberColumn("Current Avg (₹)", format="₹%.2f"),
                    "monthly_reduction_target": st.column_config.NumberColumn("Reduction (₹)", format="₹%.2f"),
                    "suggested_monthly_budget": st.column_config.NumberColumn("Suggested Cap (₹)", format="₹%.2f"),
                },
                alt="Calculated savings opportunities by category",
            )
        st.caption(sav.get("note", ""))
