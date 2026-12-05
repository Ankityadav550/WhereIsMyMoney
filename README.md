<div align="center">

# 💸 WhereIsMyMoney AI

**Agentic Personal-Finance Investigation, Analytics & Planning Suite**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=0F172A)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflow-1C3C3C?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy_2-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)

*Ingest CSV, Paytm/bank Excel, and PDF statements · Audit spending anomalies & subscriptions · Investigate with a human-in-the-loop LangGraph AI agent*

[Documentation](whereismymoney_ai/README.md) · [Quick Start](#-quick-start) · [Architecture](#-architecture) · [UI Workspace](#-dashboard-views)

</div>

---

## ✨ Why WhereIsMyMoney AI?

Most finance trackers either dump raw spreadsheets or rely on opaque AI black boxes. **WhereIsMyMoney AI** combines **deterministic pandas/NumPy financial calculations** with a **goal-driven LangGraph agent** (powered by Groq tool-calling with automatic deterministic fallback) and **human-in-the-loop verification** before any budget or reminder is written to SQLite.

| Pillar | What It Delivers |
| :--- | :--- |
| **📥 Flexible Ingestion** | Auto-detects multi-sheet Paytm/bank `.xlsx`, `.csv`, and text-based `.pdf` statements, skips banners/summaries, normalizes emoji categories, and validates magic bytes & upload size. |
| **🧠 Agentic Investigation** | LangGraph `StateGraph` selects relevant analytical tools, streams findings into Markdown reports, pauses for user approval/amount overrides, and verifies persisted records in SQLite. |
| **📊 Financial Intelligence** | Month-over-month variance drivers, Essential vs. Discretionary tagging, Z-score/IQR outlier explanations, duplicate-charge candidates (never auto-labeled fraud), and cadence-adjusted subscription forecasts. |
| **🔐 Multi-User Security** | Argon2id password hashing, short-lived Bearer JWTs in memory, rotated `HttpOnly` refresh cookies with CSRF protection, auth rate limiting, and strict per-user SQLAlchemy isolation. |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind\n(9 Views + Auth)"] -->|Bearer JWT + HttpOnly Refresh| API["FastAPI Routers\n(Auth · Ingestion · Analytics · Agent · Planning)"]
    API --> ING["Statement Parser\n(CSV · Excel · PDF)"]
    API --> INTEL["Deterministic Intelligence\n(MoM · Recurring · Anomalies · Health)"]
    API --> LG["LangGraph StateGraph\n(Tool Selection → Plan → HITL Approval → Verify)"]
    LG <-->|Tool Calling & Synthesis| GROQ["Groq LLM\n(with Deterministic Fallback)"]
    API <--> DB[("SQLite via SQLAlchemy 2\n(Strict per-user isolation)")]
```

---

## 🖥️ Dashboard Views

| Route | View | Highlights |
| :--- | :--- | :--- |
| `/` | **Overview** | Income/expense KPIs, financial health breakdown, area/bar cash-flow charts, category share donut, period filters |
| `/transactions` | **Transactions** | Search, direction & category filters, inline category updates, 50-row pagination, CSV export |
| `/investigator` | **AI Investigator** | Natural-language goal input, tool trace timings, Markdown analysis reports, approval & override controls |
| `/insights` | **Spending Intelligence** | MoM category deltas, Essential vs. Discretionary breakdown, explainable anomalies & duplicate candidates |
| `/subscriptions` | **Subscriptions** | Weekly / Biweekly / Monthly / Quarterly / Annual detection with cadence-adjusted annualized totals |
| `/budgets` | **Budget Planner** | Category monthly caps, >100% overspend tracking, data-backed target suggestions, review reminders |
| `/goals` | **Savings Goals** | Target progress bars, monthly pace ETAs, observed monthly cash-flow surplus |
| `/agent-activity` | **Agent Activity** | Persistent execution history, step-by-step tool trace, SQLite verification cards, recovery logs |
| `/settings` & `/profile` | **Settings & Profile** | Default savings goal, import mode, Essential category tags, import audit log, password management |

---

## ⚡ Quick Start

> Full configuration reference, API documentation, and test commands are in **[`whereismymoney_ai/README.md`](whereismymoney_ai/README.md)**.

```powershell
# 1. Start FastAPI Backend
cd whereismymoney_ai
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

```powershell
# 2. Start React Frontend (new terminal)
cd whereismymoney_ai\frontend-react
Copy-Item .env.example .env
npm install
npm run dev
```

Open **http://127.0.0.1:5173/**, create an account, and upload [`whereismymoney_ai/data/sample_transactions.csv`](whereismymoney_ai/data/sample_transactions.csv) to explore all views immediately.

---

<div align="center">

Built as a local-first fintech engineering showcase · Uses sample or redacted data only

</div>
