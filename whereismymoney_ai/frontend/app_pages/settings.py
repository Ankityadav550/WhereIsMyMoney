from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import render_card_header
from services import api_client

st.caption("Configure application defaults, inspect LLM integration status, and audit statement imports.")

try:
    health = api_client.get_health()
    settings = api_client.get_settings()
    imports = api_client.get_import_history()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load settings")
    st.stop()

c1, c2 = st.columns(2, gap="medium")

with c1:
    with st.container(border=True):
        render_card_header("System & AI Runtime Status", "API keys remain strictly on the backend server")
        st.markdown(f"- **Backend API:** :green-badge[:material/check_circle: {health.get('status', 'ok').upper()}]")
        if settings.get("groq_configured"):
            st.markdown(
                f"- **Groq LLM:** :green-badge[:material/bolt: Configured ({settings.get('groq_model')})]"
            )
        else:
            st.markdown(
                "- **Groq LLM:** :blue-badge[:material/memory: Not configured — Deterministic LangGraph active]"
            )
            st.caption("To enable Groq tool-calling and summaries, set `GROQ_API_KEY` in the backend `.env` file and restart uvicorn.")

with c2:
    with st.container(border=True):
        render_card_header("Financial & Import Preferences", "Saved in SQLite")
        with st.form("settings_form", border=False):
            default_goal = st.number_input(
                "Default monthly savings goal (₹)",
                min_value=0.0,
                value=float(settings.get("default_savings_goal", 3000.0)),
                step=500.0,
            )
            import_mode = st.segmented_control(
                "Default statement import behavior",
                ["replace", "append"],
                default=settings.get("import_mode", "replace"),
                required=True,
                format_func=lambda x: "Replace existing" if x == "replace" else "Append (skip duplicates)",
            )
            all_cats = [
                "Bills & Utilities",
                "Health",
                "Transport",
                "Groceries",
                "Rent",
                "Education",
                "Food & Dining",
                "Shopping",
                "Entertainment",
                "Other",
            ]
            current_ess = [c for c in (settings.get("essential_categories") or []) if c in all_cats]
            essentials = st.multiselect(
                "Essential categories (protected from aggressive savings cuts)",
                all_cats,
                default=current_ess,
            )
            if st.form_submit_button("Save settings", type="primary", width="stretch"):
                api_client.update_settings(
                    default_savings_goal=float(default_goal),
                    import_mode=import_mode or "replace",
                    essential_categories=essentials,
                )
                st.success("Settings saved.")
                st.rerun()

with st.container(border=True):
    render_card_header("Statement Import Audit History", "Recent CSV, Excel, and PDF imports")
    if imports:
        st.dataframe(
            pd.DataFrame(imports),
            hide_index=True,
            width="stretch",
            column_config={
                "total_income": st.column_config.NumberColumn("Income (₹)", format="₹%.2f"),
                "total_expense": st.column_config.NumberColumn("Expense (₹)", format="₹%.2f"),
            },
            alt="Statement import audit log",
        )
    else:
        st.caption("No imports recorded in the audit log yet.")
