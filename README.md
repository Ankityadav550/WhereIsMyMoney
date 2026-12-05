# WhereIsMyMoney AI

An agentic personal-finance investigation and planning web application powered by **FastAPI**, **LangGraph**, **Groq LLM**, **SQLite / SQLAlchemy**, and a **React + Vite + Tailwind CSS + Recharts** dashboard.

> Full documentation, environment setup, API endpoints, and test instructions live in [`whereismymoney_ai/README.md`](whereismymoney_ai/README.md).

## Overview

WhereIsMyMoney AI ingests bank, wallet, and UPI statements (CSV, multi-sheet Paytm/bank Excel, and text-based PDFs), computes transparent deterministic analytics, and uses a tool-calling LangGraph financial investigator with human-in-the-loop confirmation before writing budgets or reminders to SQLite.

## Quick Start (Windows PowerShell)

```powershell
# 1. Backend
cd whereismymoney_ai
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn backend.main:app --reload

# 2. Frontend (new terminal)
cd whereismymoney_ai\frontend-react
Copy-Item .env.example .env
npm install
npm run dev
```

Open **http://127.0.0.1:5173/** to sign up or sign in and upload `whereismymoney_ai/data/sample_transactions.csv`.

## Key Highlights

- **Multi-User Isolation & Security:** Argon2id password hashing, short-lived Bearer JWT access tokens, `HttpOnly` rotated refresh cookies with CSRF protection, auth rate limiting, and strict per-user SQLAlchemy scoping.
- **Flexible Statement Ingestion:** Automatic sheet & header detection, merged-banner skipping, single/split Debit-Credit normalization, magic-byte content validation, upload size limits, emoji category normalization, and manual column mapping fallback.
- **Agentic LangGraph Investigator:** Selects relevant analytical tools (via Groq tool-calling or deterministic goal-aware fallback), renders Markdown investigation reports, pauses for user approval/budget overrides, and verifies persisted records in SQLite.
- **9 Dashboard Views + Profile/Auth:** Overview, Transactions, AI Investigator, Spending Intelligence, Subscriptions, Budget Planner, Savings Goals, Agent Activity, Settings, and Profile.

See [`whereismymoney_ai/README.md`](whereismymoney_ai/README.md) for full details.
