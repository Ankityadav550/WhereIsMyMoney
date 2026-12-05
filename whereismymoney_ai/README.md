# WhereIsMyMoney AI

An agentic personal-finance investigation, analytics, and planning application built with **FastAPI**, **LangGraph**, **Groq**, **SQLite (SQLAlchemy ORM)**, and a **React + Vite + Tailwind CSS + Recharts** frontend.

> **Safety & Privacy Notice:** Use sample or redacted statements for demos. This application does **not** connect to bank APIs, move money, cancel subscriptions, or contact merchants. Duplicate and unusual-spending flags are review candidates only (never automated fraud claims), and insights are educational — not financial advice.

---

## Key Features

- **Flexible Statement Importer (`CSV`, `.xlsx`/`.xls`, `.pdf`):**
  - Multi-sheet workbook scanning, banner/title/blank-row skipping, and merged header detection.
  - Supports single signed `Amount`, `Amount + Type (Dr/Cr)`, and split `Debit`/`Credit` (`Withdrawal`/`Deposit`) columns, currency symbols, emoji-prefixed Paytm categories, and a manual column-mapping fallback UI.
  - Enforces upload size limits (`MAX_UPLOAD_SIZE_MB`) and magic-byte/content validation, plus `Replace` and `Append` (hash-deduplicated) import modes.
- **9 Dashboard Views (+ Auth & Profile):**
  1. **Overview:** Income/expense KPIs, net cash flow, financial health score breakdown, area/bar cash-flow charts, category share donut, and period filters.
  2. **Transactions:** Instant search, direction/category filters, inline category editing, 50-row pagination, and CSV export.
  3. **AI Financial Investigator:** LangGraph workflow with Groq tool calling (`openai/gpt-oss-120b` default) and transparent deterministic fallback, Markdown report rendering, and human-in-the-loop confirmation/override before saving to SQLite.
  4. **Spending Intelligence:** Month-over-month category drivers, Essential vs. Discretionary tagging, explainable Z-score/IQR unusual transactions, and duplicate-charge review candidates.
  5. **Subscriptions & Recurring Payments:** Classifies `Likely Subscription`, `Recurring Bill`, `Repeated P2P Transfer`, and `Uncertain Recurring Pattern` with cadence-adjusted annualized projections (`Weekly`, `Biweekly`, `Monthly`, `Quarterly`, `Annual`).
  6. **Budget Planner & Reminders:** Category monthly caps with real-time usage bars, savings target recommendations, and review reminders (create, complete, reopen, delete).
  7. **Savings Goals:** Track target amounts, saved balances, monthly pace ETAs, and observed monthly cash-flow surplus.
  8. **Agent Activity:** Persistent run history, tool execution timelines with timings/inputs/outputs, verification badges, recovery notices, and audit logs.
  9. **Settings & Profile:** Configure default savings target, default import mode, protected Essential categories, import audit history, and password updates.
- **Authentication & Multi-User Isolation:**
  - Registration, login, logout, password change, and single-use reset tokens (no fake emails sent when SMTP is unconfigured).
  - Argon2id password hashing, JWT access tokens stored in memory, `HttpOnly` + `SameSite=Lax` rotated refresh cookies with double-submit `X-CSRF-Token` validation, auth rate limiting, and per-`user_id` ORM data isolation.

---

## Tech Stack

- **Frontend:** React 18, Vite 6, React Router DOM 6, Tailwind CSS 3, Recharts, Axios, Lucide React
- **Backend:** FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, SQLite
- **AI & Analytics:** LangGraph, LangChain Core tools, Groq API, Pandas, NumPy, `openpyxl`, `pdfplumber`
- **Security & Testing:** `argon2-cffi`, `PyJWT`, `python-dotenv`, `pytest`

---

## Prerequisites

- **Python:** 3.11+ (3.14 tested)
- **Node.js:** 18+ and **npm**
- **Optional:** A Groq API key (`GROQ_API_KEY`) for LLM tool selection and Markdown narrative synthesis. Without a key, the LangGraph agent automatically runs its transparent deterministic goal-aware workflow.

---

## Installation & Environment Setup

### 1. Clone and enter the project directory

```powershell
git clone https://github.com/Ankityadav550/WhereIsMyMoney.git
cd WhereIsMyMoney\whereismymoney_ai
```

### 2. Backend setup (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Review `.env` and adjust as needed (do **not** commit `.env`):

| Variable | Purpose | Default / Example |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Optional server-side Groq API key | *(empty for local deterministic mode)* |
| `GROQ_MODEL` | Active Groq tool-calling model | `openai/gpt-oss-120b` |
| `DATABASE_PATH` | SQLite database file path | `whereismymoney.db` |
| `ENVIRONMENT` | `development` or `production` | `development` |
| `JWT_SECRET_KEY` | Long random secret (required in production) | `change-me-to-a-long-random-secret` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access token lifetime | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh session lifetime | `7` |
| `COOKIE_SECURE` | Set `true` behind HTTPS in production | `false` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `MAX_UPLOAD_SIZE_MB` | Maximum statement upload size in MB | `10` |

### 3. Frontend setup (Windows PowerShell)

```powershell
cd frontend-react
Copy-Item .env.example .env
npm install
```

`frontend-react/.env.example` points to `VITE_API_URL=http://127.0.0.1:8000`.

---

## Running the Application

### Terminal 1 — FastAPI Backend

```powershell
cd WhereIsMyMoney\whereismymoney_ai
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

API server runs at **http://127.0.0.1:8000** (interactive OpenAPI docs at **http://127.0.0.1:8000/docs**).

### Terminal 2 — React Frontend

```powershell
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
npm run dev
```

Open **http://127.0.0.1:5173/** in your browser.

---

## Demo Login & Sample Data

1. **Recommended:** Click **Create an account** (`/register`) to start with a clean, isolated workspace, then upload the included 32-row synthetic dataset [`data/sample_transactions.csv`](data/sample_transactions.csv) from the sidebar uploader.
2. **Legacy / Demo Account (Development Only):** If migrating a pre-auth database in `ENVIRONMENT=development`, records are assigned to `demo@whereismymoney.local` (default dev password `DemoPass@123`, configurable via `DEMO_ACCOUNT_EMAIL` / `DEMO_ACCOUNT_PASSWORD`). In `production`, `DEMO_ACCOUNT_PASSWORD` must be explicitly configured.

---

## Running Tests & Production Build

```powershell
# Backend test suite
cd WhereIsMyMoney\whereismymoney_ai
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production bundle
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
npm run build
```

---

## Project Structure

```text
whereismymoney_ai/
├── backend/
│   ├── agent.py          # LangGraph workflow, Groq tool-calling, HITL execution & verification
│   ├── analysis.py       # Re-exports ingestion & intelligence APIs
│   ├── config.py         # Environment, CORS, upload limit, and Groq settings
│   ├── database.py       # SQLAlchemy ORM sessions, safe migrations, user-isolated CRUD
│   ├── deps.py           # Bearer JWT dependency
│   ├── ingestion.py      # CSV/Excel/PDF parser, column detection, validation
│   ├── intelligence.py   # Analytics, health score, duplicates, recurring, savings planner
│   ├── main.py           # FastAPI app & CORS middleware
│   ├── models.py         # SQLAlchemy models
│   ├── routers/          # auth, transactions, analytics, agent, planning endpoints
│   ├── schemas.py        # Pydantic request/validation schemas
│   ├── security.py       # Argon2id, JWT, opaque tokens, rate limiter
│   └── tools.py          # LangChain tool registry & Groq schemas
├── data/
│   └── sample_transactions.csv
├── frontend-react/       # React + Vite + Tailwind CSS + Recharts SPA
├── tests/                # Pytest suite (ingestion, auth/isolation, intelligence/agent)
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## API Overview

- **System:** `GET /health`
- **Auth & Profile:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/forgot-password`, `POST /auth/reset-password`
- **Transactions:** `POST /transactions/inspect`, `POST /transactions/upload`, `GET /transactions`, `PATCH /transactions/{id}/category`, `GET /transactions/imports`
- **Analytics:** `GET /analysis`, `GET /analytics/overview`, `GET /analytics/spending`, `GET /analytics/recurring`, `GET /analytics/duplicates`, `GET /analytics/anomalies`, `GET /analytics/savings`
- **Agent:** `POST /agent/investigate`, `GET /agent/runs`, `GET /agent/runs/{id}`, `POST /agent/runs/{id}/approve`
- **Planning & Settings:** `GET/POST/DELETE /budgets`, `GET/POST/PATCH/DELETE /reminders`, `GET/POST/PATCH/DELETE /goals`, `GET /actions`, `GET/PUT /settings`
