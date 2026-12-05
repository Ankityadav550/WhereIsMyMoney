from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from components.upload_widget import render_sidebar_uploader
from services import api_client

st.set_page_config(
    page_icon=":material/account_balance_wallet:",
    layout="wide",
)

if "upload_summary" not in st.session_state:
    st.session_state["upload_summary"] = None
if "active_investigation" not in st.session_state:
    st.session_state["active_investigation"] = None

pages = {
    "Workspace": [
        st.Page(
            "app_pages/overview.py",
            title="Overview",
            icon=":material/dashboard:",
            default=True,
            help="Executive dashboard with KPIs, cash flow trends, category charts, and financial health.",
        ),
        st.Page(
            "app_pages/transactions.py",
            title="Transactions",
            icon=":material/receipt_long:",
            help="Search, filter, re-categorize, and export imported transactions.",
        ),
    ],
    "AI & Intelligence": [
        st.Page(
            "app_pages/investigator.py",
            title="AI Financial Investigator",
            icon=":material/psychology:",
            help="Goal-driven LangGraph agent with tool selection, findings, and human-in-the-loop approvals.",
        ),
        st.Page(
            "app_pages/spending_intelligence.py",
            title="Spending Intelligence",
            icon=":material/insights:",
            help="Month-over-month drivers, category splits, explainable anomalies, and duplicate candidates.",
        ),
        st.Page(
            "app_pages/recurring_payments.py",
            title="Subscriptions & Recurring Payments",
            icon=":material/autorenew:",
            help="Classify subscriptions, recurring bills, P2P transfers, and uncertain patterns with confidence scores.",
        ),
    ],
    "Planning & Governance": [
        st.Page(
            "app_pages/budget_planner.py",
            title="Budget Planner",
            icon=":material/account_balance_wallet:",
            help="Manage category budgets, monitor live usage, and track review reminders.",
        ),
        st.Page(
            "app_pages/savings_goals.py",
            title="Savings Goals",
            icon=":material/savings:",
            help="Create savings targets, update progress, and evaluate cash-flow capacity.",
        ),
        st.Page(
            "app_pages/agent_activity.py",
            title="Agent Activity",
            icon=":material/timeline:",
            help="Inspect full LangGraph execution traces, tool I/O, approvals, and verification records.",
        ),
        st.Page(
            "app_pages/settings.py",
            title="Settings",
            icon=":material/settings:",
            help="Configure defaults, inspect AI runtime status, and audit statement imports.",
        ),
    ],
}

current_page = st.navigation(pages, position="sidebar")

with st.sidebar:
    st.markdown("### WhereIsMyMoney AI")
    st.caption("Agentic Personal FinTech Suite")
    try:
        health = api_client.get_health()
        if health.get("groq_configured"):
            st.caption(":green[:material/bolt:] Groq AI + LangGraph Online")
        else:
            st.caption(":blue[:material/check_circle:] Backend Online (Deterministic AI)")
    except api_client.ApiError:
        st.caption(":red[:material/error:] Backend Offline")
    st.divider()
    render_sidebar_uploader()

st.title(current_page.title, icon=current_page.icon, anchor=False)
current_page.run()
