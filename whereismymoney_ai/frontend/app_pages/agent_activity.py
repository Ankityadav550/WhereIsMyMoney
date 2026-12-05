from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import render_card_header
from services import api_client

st.caption(
    "Full audit trail of every LangGraph investigation: goals, dynamic tool selection, tool inputs/outputs, "
    "planned actions, user approvals, SQLite verification, and error recovery."
)

try:
    runs = api_client.get_agent_runs(limit=50)
    actions = api_client.get_actions()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load agent activity")
    st.stop()

completed_cnt = sum(1 for r in runs if r.get("status") == "completed")
awaiting_cnt = sum(1 for r in runs if r.get("status") == "awaiting_approval")
err_cnt = sum(len(r.get("errors") or []) for r in runs)

with st.grid(4, gap="medium"):
    st.metric("Total agent runs", str(len(runs)), border=True, height="stretch")
    st.metric("Completed & verified", str(completed_cnt), border=True, height="stretch")
    st.metric("Awaiting approval", str(awaiting_cnt), border=True, height="stretch")
    st.metric("Recoveries / errors", str(err_cnt), border=True, height="stretch")

if not runs:
    st.info("No agent investigations recorded yet. Run one on the AI Financial Investigator page.")
else:
    run_labels = {
        f"Run #{r['id']} · [{r['status']}] {r['goal'][:60]}": r for r in runs
    }
    picked = st.selectbox("Select investigation run", list(run_labels.keys()), key="act_run_pick")
    run = run_labels[picked]

    status = run.get("status", "unknown")
    badge_map = {
        "completed": ":green-badge[:material/verified: Verified & Completed]",
        "awaiting_approval": ":yellow-badge[:material/pending_actions: Awaiting Approval]",
        "declined": ":gray-badge[:material/cancel: Declined]",
        "failed": ":red-badge[:material/error: Failed]",
    }

    with st.container(border=True):
        render_card_header(
            f"Run #{run['id']} — {run.get('mode', 'deterministic')}",
            f"Created: {run.get('created_at', '')} | Updated: {run.get('updated_at', '')}",
            badge=badge_map.get(status, ""),
        )
        st.markdown(f"**Original goal:** {run.get('goal', '')}")
        st.markdown(f"**Monthly savings target:** ₹{float(run.get('monthly_savings_goal', 0)):,.2f}")
        st.markdown(f"**Tools selected:** `{'`, `'.join(run.get('selected_tools') or [])}`")
        if run.get("explanation"):
            st.divider()
            st.markdown(run["explanation"])

    c1, c2 = st.columns([1.2, 1.0], gap="medium")

    with c1:
        with st.container(border=True):
            render_card_header("Execution Timeline & Tool I/O", "Step-by-step LangGraph tool execution trace")
            trace = run.get("tool_trace") or []
            if not trace:
                st.caption("No tool calls recorded.")
            else:
                for step in trace:
                    st_state = "complete" if step.get("status") == "success" else "error"
                    with st.status(
                        f"Step {step['step']}: {step['tool']} ({step.get('duration_ms', 0)} ms)",
                        type="step",
                        state=st_state,
                    ):
                        st.markdown(f"**Summary:** {step.get('output_summary', '')}")
                        st.markdown("**Tool input:**")
                        st.json(step.get("input", {}))
                        st.markdown("**Tool output (preview):**")
                        st.json(step.get("output", {}))

    with c2:
        with st.container(border=True):
            render_card_header("Findings, Approvals & Verification", "State transitions and SQLite verification")
            pts = (run.get("findings") or {}).get("summary_points") or []
            if pts:
                st.markdown("**Findings**")
                for p in pts:
                    st.markdown(f"- {p}")

            st.markdown("**Planned Actions**")
            st.json(run.get("planned_actions") or [])

            st.markdown("**Approved Actions**")
            st.json(run.get("approved_actions") or [])

            st.markdown("**Executed Actions & Verification**")
            st.json(
                {
                    "executed": run.get("executed_actions") or [],
                    "verification": run.get("verification") or {},
                }
            )

            errs = run.get("errors") or []
            if errs:
                st.markdown("**Errors & Recovery Attempts**")
                st.json(errs)

with st.expander("Database Action Audit Log", icon=":material/history:"):
    if actions:
        st.dataframe(
            pd.DataFrame(actions),
            hide_index=True,
            width="stretch",
            alt="Persisted action audit history",
        )
    else:
        st.caption("No action history recorded yet.")
