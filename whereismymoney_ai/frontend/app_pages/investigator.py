from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import format_inr, render_card_header, render_empty_state
from services import api_client

st.caption(
    "LangGraph tool-calling financial investigator. Selects relevant analytical tools, "
    "presents findings, proposes budgets/reminders, and waits for your confirmation before saving."
)

try:
    txns = api_client.get_transactions()
    settings = api_client.get_settings()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to reach backend")
    st.stop()

if not txns:
    render_empty_state()
    st.stop()

SUGGESTED_GOALS = {
    ":blue[:material/trending_up:] Why did spending increase?": "Investigate why my spending increased this month and help me save ₹3,000.",
    ":green[:material/autorenew:] Audit subscriptions & bills": "Identify recurring subscriptions and bills I can optimize to save ₹2,000.",
    ":orange[:material/content_copy:] Check duplicates & spikes": "Check for possible duplicate charges and unusual high-value transactions.",
    ":violet[:material/savings:] Build full savings plan": "Perform a full audit of my spending and build a realistic savings plan.",
}

groq_ready = bool(settings.get("groq_configured"))
mode_badge = (
    f":green-badge[:material/bolt: Groq LLM + LangGraph ({settings.get('groq_model')})]"
    if groq_ready
    else ":blue-badge[:material/memory: Deterministic Goal-Aware LangGraph]"
)
st.markdown(f"**Execution engine:** {mode_badge}")

with st.container(border=True):
    render_card_header("Give the agent a financial goal", "The agent dynamically selects only the tools needed for your request.")
    picked_pill = st.pills(
        "Quick investigation goals",
        list(SUGGESTED_GOALS.keys()),
        key="inv_goal_pills",
        label_visibility="collapsed",
    )
    default_goal = SUGGESTED_GOALS.get(
        picked_pill,
        st.session_state.get(
            "inv_goal_text",
            "Investigate why my spending increased this month and help me save ₹3,000.",
        ),
    )

    c1, c2 = st.columns([2.6, 1.0], vertical_alignment="bottom")
    with c1:
        goal_text = st.text_area(
            "Natural-language goal",
            value=default_goal,
            height=84,
            key="inv_goal_input",
        )
    with c2:
        savings_target = st.number_input(
            "Monthly savings target (₹)",
            min_value=0,
            value=int(settings.get("default_savings_goal", 3000)),
            step=500,
            key="inv_savings_target",
        )

    c_btn1, c_btn2 = st.columns([1.5, 2.5], vertical_alignment="center")
    with c_btn1:
        run_clicked = st.button(
            "Run AI investigation",
            type="primary",
            icon=":material/psychology:",
            width="stretch",
            key="inv_run_btn",
        )
    with c_btn2:
        require_confirm = st.checkbox(
            "Ask for my confirmation before saving budgets/reminders",
            value=True,
            key="inv_require_confirm",
        )

if run_clicked:
    st.session_state["inv_goal_text"] = goal_text
    with st.status(":shimmer[Running LangGraph tool-calling investigation...]", expanded=True) as status:
        try:
            res = api_client.run_investigator(
                goal_text,
                float(savings_target),
                auto_execute=not require_confirm,
            )
            st.session_state["active_investigation"] = res
            for step in res.get("tool_trace") or []:
                with st.status(
                    f"Step {step['step']}: `{step['tool']}` ({step.get('duration_ms', 0)} ms)",
                    type="step",
                    state="complete" if step.get("status") == "success" else "error",
                ):
                    st.caption(step.get("output_summary", ""))
            status.update(
                label=f"Investigation complete ({len(res.get('selected_tools', []))} tools called)",
                state="complete",
            )
        except api_client.ApiError as exc:
            status.update(label="Investigation failed", state="error")
            st.error(str(exc))

result = st.session_state.get("active_investigation")
if result:
    st.divider()
    run_id = result.get("run_id")
    run_status = result.get("status", "completed")
    badge_map = {
        "awaiting_approval": ":yellow-badge[:material/pending_actions: Awaiting confirmation]",
        "completed": ":green-badge[:material/verified: Executed & verified]",
        "declined": ":gray-badge[:material/cancel: Declined by user]",
        "failed": ":red-badge[:material/error: Failed]",
    }

    with st.container(border=True):
        render_card_header(
            f"Investigation Report (Run #{run_id})",
            f"Mode: {result.get('mode', 'deterministic')} | Tools selected: {', '.join(result.get('selected_tools', []))}",
            badge=badge_map.get(run_status, ""),
        )
        st.markdown(result.get("explanation", ""))

        pts = result.get("findings", {}).get("summary_points") or []
        if pts:
            st.markdown("**Key Calculated Findings**")
            for p in pts:
                st.markdown(f"- {p}")

    # Tool Execution Timeline
    with st.expander(
        f"Tool-calling trace ({len(result.get('tool_trace', []))} step(s))",
        expanded=False,
        icon=":material/account_tree:",
    ):
        for step in result.get("tool_trace") or []:
            with st.status(
                f"Step {step['step']} — {step['tool']} ({step.get('duration_ms', 0)} ms)",
                type="step",
                state="complete" if step.get("status") == "success" else "error",
            ):
                st.markdown(f"**Summary:** {step.get('output_summary', '')}")
                st.caption(f"Input: `{step.get('input', {})}`")

    # Consequential Action Confirmation Flow
    planned = result.get("planned_actions") or []
    if run_status == "awaiting_approval" and planned:
        with st.container(border=True):
            render_card_header(
                "Action Plan — Confirmation Required",
                "Review and adjust proposed budgets or reminders before writing to SQLite.",
                badge=":yellow-badge[:material/shield: Human-in-the-loop]",
            )
            decisions: list[dict] = []
            for act in planned:
                idx = int(act["action_index"])
                c_chk, c_desc, c_edit = st.columns([0.5, 2.8, 1.2], vertical_alignment="center")
                with c_chk:
                    approved = st.checkbox(
                        f"Approve action {idx + 1}",
                        value=True,
                        key=f"approve_{run_id}_{idx}",
                        label_visibility="collapsed",
                    )
                with c_desc:
                    kind_label = "Budget" if act["type"] == "budget" else "Reminder"
                    st.markdown(f"**[{kind_label}]** {act.get('description', '')}")
                with c_edit:
                    override_amt = None
                    if act["type"] == "budget":
                        override_amt = st.number_input(
                            f"Monthly limit for {act['category']}",
                            min_value=1.0,
                            value=float(act.get("amount", 100.0)),
                            step=100.0,
                            key=f"limit_{run_id}_{idx}",
                            label_visibility="collapsed",
                        )
                decisions.append(
                    {
                        "action_index": idx,
                        "approved": approved,
                        "override_amount": override_amt,
                    }
                )

            b1, b2, _ = st.columns([1.4, 1.2, 2.0])
            with b1:
                if st.button(
                    "Approve & execute selected",
                    type="primary",
                    icon=":material/check_circle:",
                    width="stretch",
                    key=f"exec_approve_{run_id}",
                ):
                    try:
                        updated = api_client.approve_run(run_id, decisions)
                        st.session_state["active_investigation"] = {**result, **updated, "execution": updated.get("executed_actions", [])}
                        st.rerun()
                    except api_client.ApiError as exc:
                        st.error(str(exc))
            with b2:
                if st.button(
                    "Decline all",
                    icon=":material/close:",
                    width="stretch",
                    key=f"exec_decline_{run_id}",
                ):
                    try:
                        declined_decisions = [{"action_index": d["action_index"], "approved": False} for d in decisions]
                        updated = api_client.approve_run(run_id, declined_decisions)
                        st.session_state["active_investigation"] = {**result, **updated, "execution": updated.get("executed_actions", [])}
                        st.rerun()
                    except api_client.ApiError as exc:
                        st.error(str(exc))

    # Execution & Verification Summary
    elif run_status in {"completed", "declined"}:
        ver = result.get("verification") or {}
        exec_items = result.get("execution") or result.get("executed_actions") or []
        with st.container(border=True):
            render_card_header(
                "Execution & SQLite Verification",
                "Verified directly against persisted SQLite records.",
                badge=":green-badge[:material/verified: Verified]" if ver.get("success") else None,
            )
            if exec_items:
                st.dataframe(
                    pd.DataFrame(exec_items),
                    hide_index=True,
                    width="stretch",
                    alt="Executed actions saved to SQLite",
                )
            else:
                st.info("No actions were executed for this run.")
            st.caption(
                f"Checked actions: {ver.get('checked_actions', 0)} | "
                f"Verified in DB: {ver.get('verified_count', 0)} | "
                f"Success: {ver.get('success', False)}"
            )

    # Detailed Findings Tabs
    rep = result.get("report") or {}
    if rep:
        t1, t2, t3, t4 = st.tabs(
            ["Savings Plan", "Recurring Candidates", "Unusual Spending", "Possible Duplicates"]
        )
        with t1:
            s_df = pd.DataFrame(rep.get("savings_suggestions") or [])
            if not s_df.empty:
                st.dataframe(s_df, hide_index=True, width="stretch", alt="Suggested savings targets")
            else:
                st.caption("No savings suggestions generated.")
        with t2:
            r_df = pd.DataFrame(rep.get("recurring_candidates") or [])
            if not r_df.empty:
                st.dataframe(r_df, hide_index=True, width="stretch", alt="Recurring payment candidates")
            else:
                st.caption("No recurring payment patterns found.")
        with t3:
            u_df = pd.DataFrame(rep.get("unusual_transactions") or [])
            if not u_df.empty:
                st.dataframe(u_df, hide_index=True, width="stretch", alt="Statistically unusual transactions")
            else:
                st.caption("No unusual transactions detected.")
        with t4:
            d_df = pd.DataFrame(rep.get("duplicate_candidates") or [])
            if not d_df.empty:
                st.dataframe(d_df, hide_index=True, width="stretch", alt="Possible duplicate transaction groups")
            else:
                st.caption("No possible duplicate groups detected.")
