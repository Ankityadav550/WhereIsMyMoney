<div align="center">

# 💸 WhereIsMyMoney AI

### Agentic Personal Finance Intelligence Suite

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=0F172A)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflow-1C3C3C?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-Tool_Calling-F55036?style=flat-square)](https://groq.com/)
[![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy_2-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)

**Turn raw bank, wallet, and UPI statements into clear financial intelligence, anomaly audits, and human-approved savings plans.**

[Live Demo](#-live-demo) · [Screenshots](#-application-screenshots) · [Key Features](#-key-features) · [How Agentic AI Works](#-how-agentic-ai-works) · [Architecture](#-architecture) · [Local Setup](#-local-installation-and-setup) · [Deployment](#-deployment-render) · [API Docs](#-api-documentation) · [Resume Summary](#-resume-project-description)

</div>

---

## 📌 Project Overview

**WhereIsMyMoney AI** is a full-stack agentic fintech web application designed to solve a practical personal-finance challenge: raw bank and UPI exports (CSV, multi-sheet Paytm/bank Excel workbooks, and text-based PDFs) are messy, inconsistent, and hard to audit manually.

Users upload their statements into an isolated, authenticated workspace where deterministic financial analytics and a goal-driven **LangGraph** AI agent collaborate to identify spending drivers, flag possible duplicate charges and statistical outliers, classify recurring subscriptions, and propose concrete budgets or review reminders—requiring **explicit user confirmation** before writing any action to SQLite.

---

## 🌐 Live Demo

| Service | URL | Notes |
| :--- | :--- | :--- |
| **Live Web App (React Frontend)** | https://whereismymoney-1.onrender.com | Full multi-page dark fintech workspace |
| **Backend Health Endpoint** | https://whereismymoney-u83r.onrender.com/health | Returns API & Groq configuration status |
| **Swagger / OpenAPI Docs** | https://whereismymoney-u83r.onrender.com/docs | Interactive FastAPI endpoint documentation |

> **Note on Cold Starts:** Both services are hosted on Render free instances. After periods of inactivity, the first request may take **30–60 seconds** while the backend wakes up. For quick testing, create a fresh account and upload the anonymized sample CSV included at [`data/sample_transactions.csv`](data/sample_transactions.csv).

---

## 📸 Application Screenshots

### 1. Financial Overview Dashboard

![WhereIsMyMoney AI Financial Overview Dashboard](docs/screenshots/dashboard.png)

Interactive KPI overview displaying total income (`₹1,54,850`), total expenses (`₹1,02,217`), net cash flow (`₹52,633`, `34%` savings rate), and a calculated Financial Health Score (`89 / 100`), alongside period filters, a monthly spending trajectory chart, and month-over-month income vs. expense comparisons.

---

### 2. AI Financial Investigator

![WhereIsMyMoney AI Financial Investigator](docs/screenshots/ai-investigator.png)

LangGraph-powered investigation workflow backed by Groq tool-calling (`compare_months`, `calculate_savings_opportunities`). The agent explains spending spikes, structures budget recommendations in clean Markdown, highlights key calculated findings, and executes user-approved budget actions with SQLite verification.

---

### 3. Recurring Payments & Subscription Intelligence

![WhereIsMyMoney AI Subscriptions Tracker](docs/screenshots/subscriptions.png)

Automated cadence detection that classifies recurring charges into subscriptions, recurring bills, and repeated P2P transfers with payment counts, confidence percentages, annual subscription cost projections (`₹61,056`), next expected billing dates, and one-click reminder creation.

---

### 4. Account Registration & Workspace Isolation

![WhereIsMyMoney AI Account Registration](docs/screenshots/registration.png)

User registration interface with isolated multi-user financial workspaces, password visibility toggle, confirmation matching, and real-time password strength validation across all five security rules.

---

## ✨ Key Features

- **User Registration, Login & Password Recovery:** Registration, login, logout, profile password change, and single-use reset tokens (transparently reporting when SMTP email delivery is not configured).
- **Secure Authentication & Isolated Financial Workspaces:** Argon2id password hashing, short-lived Bearer JWT access tokens in memory, rotated `HttpOnly` refresh cookies with double-submit CSRF protection, auth rate limiting, and strict per-user SQLAlchemy ORM isolation.
- **CSV, Excel & PDF Statement Uploads:** Multi-sheet Excel scanning, banner/title skipping, merged-header handling, single/split Debit-Credit normalization, emoji category normalization, magic-byte & size validation, `Replace` / hash-deduplicated `Append` modes, and manual column-mapping fallback.
- **Financial Dashboard & Transaction Analytics:** 9 workspace pages including Overview KPIs, cash-flow trends, category share breakdown, 100-point Financial Health scoring, search/direction/category filtering, inline recategorization, 50-row pagination, and CSV export.
- **AI-Powered Financial Investigation:** Natural-language goal interpretation extracting rupee savings targets and orchestrating analysis through a compiled **LangGraph** `StateGraph` workflow.
- **Groq Tool-Calling Integration (with Deterministic Fallback):** Multi-turn function calling via Groq (`openai/gpt-oss-120b` default) over structured `@tool` schemas, seamlessly falling back to a goal-aware deterministic selector if no API key is configured or an upstream call fails (with failures transparently logged).
- **Duplicate Transaction Detection:** Scores date proximity, identical amounts, merchant/description similarity, and UPI/UTR reference numbers to surface manual review candidates without false fraud labels.
- **Unusual Spending Detection:** Uses dataset Z-score and per-category IQR thresholds to flag high-value outliers with human-readable explanations.
- **Recurring Payment & Subscription Analysis:** Classifies `Likely Subscription`, `Recurring Bill`, `Repeated P2P Transfer`, and `Uncertain Recurring Pattern` across Weekly, Biweekly, Monthly, Quarterly, and Annual cadences with annualized cost projections.
- **Savings Recommendations:** Prioritizes discretionary and rising categories while protecting user-configured Essential categories and respecting existing budgets.
- **Budget Planning & Savings Goals:** Interactive monthly category caps with real-time usage bars, review reminders (create, complete, reopen, delete), and goal progress tracking against observed monthly cash-flow surplus.
- **Approval-Based Actions & Execution Verification:** Pauses agent execution at `awaiting_approval` so users can select actions and customize budget amounts, then executes approved writes and queries SQLite back via `verify_saved_action` to verify persistence.
- **Agent Activity & Investigation History:** Persistent audit trail showing selected tools, step-by-step inputs/outputs/timings, recovery notices, verification badges, and action logs.

---

## 🤖 How Agentic AI Works

WhereIsMyMoney AI implements an end-to-end **LangGraph `StateGraph`** pipeline rather than a single prompt wrapper:

1. **Goal Submission:** The user enters a natural-language financial goal (e.g., *"Investigate why my spending increased this month and help me save ₹3,000"*).
2. **Goal Interpretation & Target Parsing:** `_extract_goal_amount` parses explicit currency amounts while ignoring unrelated durations (e.g., *"3 months"*).
3. **Dynamic Tool Selection:** When `GROQ_API_KEY` is configured, the LLM selects only the relevant `@tool` functions (`analyze_monthly_spending`, `compare_months`, `analyze_category_spending`, `detect_unusual_transactions`, `detect_possible_duplicates`, `identify_recurring_payments`, `calculate_savings_opportunities`); without a key, `select_tools_for_goal` selects matching tools deterministically.
4. **Transaction Data Investigation:** Selected tools execute against the authenticated user's isolated transactions and record per-step inputs, output summaries, and execution timings in `tool_trace`.
5. **Evidence-Backed Synthesis:** Key calculated findings and a Markdown summary are generated strictly from verified tool outputs (using Groq when available, or a deterministic summary otherwise).
6. **Human-in-the-Loop Approval:** When confirmation is enabled (`auto_execute: false`), the graph halts before database mutations (`status: "awaiting_approval"`) and presents proposed budgets and review reminders for user review and limit overrides.
7. **Execution & SQLite Verification:** Approved actions (`POST /agent/runs/{run_id}/approve`) persist budgets/reminders to SQLite and immediately run `verify_saved_action` read-back checks, logging the verified result in `agent_runs` and `actions`.

---

## 🛠️ Technology Stack

| Layer | Technologies Used |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, React Router DOM 6, Tailwind CSS 3, Recharts 2, Axios, Lucide React |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, `python-multipart`, `python-dotenv` |
| **AI / Agentic** | LangGraph, LangChain Core (`@tool` schemas), Groq Python SDK |
| **Data & Parsing** | Pandas, NumPy, `openpyxl`, `pdfplumber` |
| **Security & Auth** | `argon2-cffi` (Argon2id), `PyJWT` (HS256 access tokens), `HttpOnly` refresh cookies + CSRF validation |
| **Database** | SQLite (with ORM models & idempotent schema migration) |
| **Testing & Build** | `pytest` (backend unit & integration suite), Vite production bundler (`npm run build`) |

---

## 🏗️ Architecture

```mermaid
flowchart LR
    FE["React + Vite Frontend\n(9 Pages + Auth · Axios Client)"] -->|Bearer JWT + HttpOnly Cookie| API["FastAPI Backend\n(Auth · Ingestion · Analytics · Agent · Planning)"]
    API --> AUTH["Authentication & Services\n(Argon2id · JWT · Rate Limiter · User Isolation)"]
    API --> AGENT["LangGraph Agent\n(StateGraph · HITL Approval · Verification)"]
    AGENT <-->|Tool Selection & Markdown Synthesis| GROQ["Groq LLM\n(Optional · Deterministic Fallback)"]
    AGENT <--> TOOLS["Financial Analysis Tools\n(Pandas · NumPy · Recurring · Anomalies · Savings)"]
    AUTH <--> DB[("SQLite Database\n(SQLAlchemy 2 ORM)")]
    TOOLS <--> DB
```

---

## 📁 Project Structure

```text
WhereIsMyMoney/
├── .gitignore
└── whereismymoney_ai/
    ├── .env.example
    ├── .gitignore
    ├── README.md
    ├── docs/
    │   └── screenshots/
    │       ├── dashboard.png
    │       ├── ai-investigator.png
    │       ├── subscriptions.png
    │       └── registration.png
    ├── requirements.txt
    ├── backend/
    │   ├── agent.py              # LangGraph StateGraph, Groq tool-calling, HITL & verification
    │   ├── analysis.py           # Compatibility facade re-exporting ingestion & intelligence
    │   ├── config.py             # Environment, CORS, cookie, upload limit, and Groq helpers
    │   ├── database.py           # SQLAlchemy engine/sessions, migrations, per-user CRUD
    │   ├── deps.py               # FastAPI Bearer JWT authentication dependency
    │   ├── ingestion.py          # CSV/Excel/PDF parsing, sheet/header detection, validation
    │   ├── intelligence.py       # Financial metrics, MoM, recurring, duplicates, anomalies, health
    │   ├── main.py               # FastAPI app initialization, root/health routes, CORS middleware
    │   ├── models.py             # SQLAlchemy declarative database models
    │   ├── schemas.py            # Pydantic v2 request schemas & settings allowlist validation
    │   ├── security.py           # Argon2id, JWT, opaque tokens, rate limiter
    │   ├── tools.py              # LangChain @tool registry & Groq JSON schemas
    │   └── routers/
    │       ├── agent.py          # /agent/investigate, /agent/runs, /agent/runs/{id}/approve
    │       ├── analytics.py      # /analysis, /analytics/* endpoints
    │       ├── auth.py           # /auth/* endpoints
    │       ├── planning.py       # /budgets, /reminders, /goals, /actions, /settings
    │       └── transactions.py   # /transactions/inspect, /upload, /imports, category patch
    ├── data/
    │   └── sample_transactions.csv
    ├── frontend-react/
    │   ├── .env.example
    │   ├── index.html
    │   ├── package.json
    │   ├── tailwind.config.js
    │   ├── vite.config.js
    │   └── src/
    │       ├── App.jsx
    │       ├── components/       # Layout, SidebarUploader, MarkdownText, PeriodFilterBar, ErrorBoundary, etc.
    │       ├── context/          # AuthContext, ToastContext
    │       ├── hooks/            # useApiData
    │       ├── pages/            # 9 workspace pages + Profile & 4 Auth pages
    │       ├── services/         # Shared Axios client + silent token refresh interceptor
    │       └── utils/            # INR/axis formatters & FastAPI error normalizer
    └── tests/
        ├── conftest.py
        ├── test_analysis.py
        ├── test_auth_and_isolation.py
        └── test_intelligence_and_agent.py
```

---

## 💻 Local Installation and Setup

### Prerequisites
- **Python** 3.11+
- **Node.js** 18+ and **npm**
- **Git**

### Windows PowerShell Setup

1. **Clone the repository**
   ```powershell
   git clone https://github.com/Ankityadav550/WhereIsMyMoney.git
   cd WhereIsMyMoney\whereismymoney_ai
   ```

2. **Create and activate the Python virtual environment & install backend dependencies**
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Configure backend environment variables**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` to add an optional `GROQ_API_KEY` or customize local settings (without committing `.env`).

4. **Start the FastAPI backend**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
   ```
   Backend runs at `http://127.0.0.1:8000` (Swagger UI at `http://127.0.0.1:8000/docs`).

5. **Install frontend dependencies & configure frontend API URL (open a second terminal)**
   ```powershell
   cd WhereIsMyMoney\whereismymoney_ai\frontend-react
   Copy-Item .env.example .env
   npm install
   ```
   Verify `frontend-react/.env` points to `VITE_API_URL=http://127.0.0.1:8000`.

6. **Start the React/Vite frontend**
   ```powershell
   npm run dev
   ```
   Open **http://127.0.0.1:5173/**, create an account, and upload `whereismymoney_ai/data/sample_transactions.csv` to test all features with synthetic data.

---

## 🔐 Environment Variables

Safe configuration templates are provided in [`.env.example`](.env.example) and [`frontend-react/.env.example`](frontend-react/.env.example).

### Backend (`whereismymoney_ai/.env`)

| Variable | Purpose | Safe Example / Default |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Optional server-side Groq API key (never exposed to frontend) | *(leave blank for deterministic mode)* |
| `GROQ_MODEL` | Groq model identifier used for tool calling & synthesis | `openai/gpt-oss-120b` |
| `DATABASE_PATH` | SQLite file path | `whereismymoney.db` |
| `ENVIRONMENT` | `development` or `production` | `development` |
| `JWT_SECRET_KEY` | Strong random signing secret (enforced in `production`) | `change-me-to-a-long-random-secret` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Bearer JWT expiration time in minutes | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh cookie lifetime in days | `7` |
| `COOKIE_SECURE` | Require HTTPS for auth cookies (`true` in production) | `false` |
| `COOKIE_SAMESITE` | Cookie `SameSite` policy (`none` for cross-origin HTTPS) | `lax` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed frontend origins (required in production) | `http://localhost:5173,http://127.0.0.1:5173` |
| `MAX_UPLOAD_SIZE_MB` | Maximum statement file size in MB | `10` |

### Frontend (`whereismymoney_ai/frontend-react/.env`)

| Variable | Purpose | Safe Example / Default |
| :--- | :--- | :--- |
| `VITE_API_URL` | FastAPI backend base URL baked into Vite at build time | `http://127.0.0.1:8000` |

---

## ☁️ Deployment (Render)

WhereIsMyMoney AI is structured as two decoupled Render services from the `whereismymoney_ai/` application directory:

1. **Backend Web Service (FastAPI + Uvicorn)**
   - **Root Directory:** `whereismymoney_ai`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - **Required Environment Variables:**
     - `ENVIRONMENT=production`
     - `JWT_SECRET_KEY=<strong-random-secret>`
     - `CORS_ALLOWED_ORIGINS=https://whereismymoney-1.onrender.com` (exact deployed frontend origin)
     - `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none` (for cross-origin HTTPS refresh cookies)
     - `GROQ_API_KEY=<optional-server-side-key>`

2. **Frontend Static Site (React + Vite)**
   - **Root Directory:** `whereismymoney_ai/frontend-react`
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Build-Time Environment Variable:** `VITE_API_URL=https://whereismymoney-u83r.onrender.com`

---

## 🔌 API Documentation

Interactive OpenAPI / Swagger UI is served at `/docs` locally (`http://127.0.0.1:8000/docs`) and in production ([Swagger Docs](https://whereismymoney-u83r.onrender.com/docs)).

<details>
<summary><strong>Click to expand REST endpoints</strong></summary>

| Domain | Endpoints |
| :--- | :--- |
| **Root & Health** | `GET /`, `GET /health` |
| **Authentication & Profile** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/forgot-password`, `POST /auth/reset-password` |
| **Transactions** | `POST /transactions/inspect`, `POST /transactions/upload`, `GET /transactions`, `PATCH /transactions/{tx_id}/category`, `GET /transactions/imports` |
| **Analytics** | `GET /analysis`, `GET /analytics/overview`, `GET /analytics/spending`, `GET /analytics/recurring`, `GET /analytics/duplicates`, `GET /analytics/anomalies`, `GET /analytics/savings` |
| **AI Agent** | `POST /agent/investigate`, `GET /agent/runs`, `GET /agent/runs/{run_id}`, `POST /agent/runs/{run_id}/approve` |
| **Planning & Settings** | `GET/POST /budgets`, `DELETE /budgets/{budget_id}`, `GET/POST /reminders`, `PATCH/DELETE /reminders/{reminder_id}`, `GET/POST /goals`, `PATCH/DELETE /goals/{goal_id}`, `GET /actions`, `GET/PUT /settings` |

</details>

---

## 🧪 Testing

Run backend tests and the frontend production build from `whereismymoney_ai/`:

```powershell
# Run all 38 backend unit & integration tests (ingestion, auth/isolation, intelligence, agent)
cd WhereIsMyMoney\whereismymoney_ai
.\.venv\Scripts\python.exe -m pytest -v

# Verify React production bundle
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
npm run build
```

Verified locally:
- `pytest -v`: **38 passed, 0 failed** across `tests/test_analysis.py`, `tests/test_auth_and_isolation.py`, and `tests/test_intelligence_and_agent.py`.
- `npm run build`: clean Vite production bundle (`vite build`).

---

## 🛡️ Security and Privacy

- **Authentication & Storage:** Passwords are hashed with **Argon2id**; short-lived JWT access tokens stay in JavaScript memory (not `localStorage`), paired with rotated `HttpOnly` refresh cookies and double-submit `X-CSRF-Token` verification.
- **Per-User Data Isolation:** Every SQLAlchemy query on transactions, budgets, reminders, goals, agent runs, imports, and settings filters strictly by the authenticated `user_id`.
- **Upload & Rate-Limit Protections:** Auth endpoints enforce sliding-window rate limits (`429`); statement uploads enforce byte limits (`413`) and magic-byte/header validation; user settings keys are strictly allowlisted.
- **Approval-Based Actions & Synthetic Demo Boundary:** The AI agent cannot modify budgets or reminders when confirmation is required without explicit user approval. **This application does not connect to live bank accounts, transfer money, or automatically cancel subscriptions.** Use synthetic (`data/sample_transactions.csv`) or redacted statements for evaluation.

---

## 🚀 Future Improvements

- Support additional bank/wallet statement layouts, OCR for scanned image-based PDFs, and multi-currency conversion.
- Add interactive budget/goal notifications, scheduled digest reports, and customizable merchant categorization rules.
- Add route-level code splitting (`React.lazy`) to reduce initial frontend bundle size and Playwright end-to-end UI tests.
- Optional PostgreSQL backend configuration and SMTP integration for production password-reset emails.

---

## 📄 Resume Project Description

> **WhereIsMyMoney AI — Agentic Personal Finance Intelligence Suite** *(React, FastAPI, LangGraph, Groq, SQLite)*
> - Built a full-stack multi-user personal finance platform enabling CSV, multi-sheet Paytm/bank Excel, and PDF statement ingestion with automated schema detection, duplicate prevention, and responsive dark-theme Recharts analytics across 9 workspace views.
> - Engineered a goal-driven **LangGraph** financial investigator integrating **Groq** function calling with a deterministic fallback engine to diagnose MoM spending drivers, flag statistical Z-score/IQR anomalies, classify recurring subscriptions, and render structured Markdown reports.
> - Implemented **human-in-the-loop (HITL)** action approval with inline budget overrides and post-write SQLite verification checks (`verify_saved_action`), ensuring zero unapproved financial plan mutations.
> - Secured the API and SPA with **Argon2id** password hashing, in-memory Bearer JWTs, rotated `HttpOnly` refresh cookies with CSRF validation, auth rate limiting, strict per-user SQLAlchemy isolation, and 38 automated `pytest` tests.

---

## 🤝 Contribution and License

- **Contributions:** Issues, bug reports, and pull requests are welcome. Please fork the repository, create a feature branch, run `pytest -v` and `npm run build` before opening a PR, and never commit `.env` files, personal financial statements, or `.db` files.
- **License:** No `LICENSE` file is currently included in this repository. All rights remain with the author unless an open-source license file (such as MIT) is added later.
