<div align="center">

# 💸 WhereIsMyMoney AI

**Local-First Agentic Personal-Finance Investigation & Planning Application**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=0F172A)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Workflow-1C3C3C?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![Pytest](https://img.shields.io/badge/Pytest-38_Passing-0A9EDC?style=flat-square&logo=pytest&logoColor=white)](tests/)

*Import CSV, Paytm/bank Excel, and PDF statements · Compute deterministic financial insights · Investigate with a human-in-the-loop LangGraph AI agent*

[Features](#-core-features) · [Architecture](#-architecture) · [Setup](#-installation--setup) · [Run App](#-running-the-application) · [API](#-api-reference)

</div>

> **Safety & Privacy Notice:** Use sample or redacted statements for demos. This application does **not** connect to bank APIs, move money, cancel subscriptions, or contact merchants. Duplicate and anomaly flags are candidates for human review only (never proof of fraud), and generated suggestions are educational — not financial advice.

---

## ✨ Core Features

### 1. Flexible Statement Importer (`CSV`, `.xlsx`/`.xls`, `.pdf`)
- **Smart format discovery:** Scans multi-sheet Excel workbooks, skips banner/title/blank rows, and resolves merged headers across Paytm, bank, and wallet exports.
- **Broad schema normalization:** Supports single signed `Amount`, `Amount + Type (Dr/Cr)`, and separate `Debit`/`Credit` (`Withdrawal`/`Deposit`) columns, currency symbols, emoji-prefixed Paytm tags, and an interactive **manual column-mapping fallback** in the sidebar.
- **Upload security & deduplication:** Enforces `MAX_UPLOAD_SIZE_MB`, magic-byte/header validation, 100-page PDF limits, and `Replace` vs. hash-deduplicated `Append` import modes.

### 2. Agentic LangGraph Financial Investigator
- **Real tool-calling workflow:** Runs a compiled LangGraph `StateGraph` (`run_tools → build_plan → execute_and_verify → synthesize_explanation`) using Groq (`openai/gpt-oss-120b` default) with automatic deterministic goal-aware fallback when no API key is configured or an upstream error occurs.
- **Human-in-the-loop approval:** Pauses before modifying SQLite so users can approve/decline proposed budgets or reminders and override budget amounts inline.
- **Read-back verification & Markdown reports:** Queries SQLite after every action to confirm persistence, logs full tool traces/timings/recovery notices, and renders formatted Markdown reports cleanly in the UI.

### 3. Dark Fintech React Workspace (9 Views + Auth & Profile)

| View | Route | Key Capabilities |
| :--- | :--- | :--- |
| **Overview** | `/` | Income/Expense/Net KPIs, 100-pt Financial Health card, monthly area & bar charts, category share donut, custom period filtering |
| **Transactions** | `/transactions` | Search across merchant/description/UTR, direction & category filters, inline recategorization, 50-row pagination, CSV export |
| **AI Investigator** | `/investigator` | Goal presets, savings target extraction, live tool execution trace, Markdown findings, HITL approval panel |
| **Spending Intelligence** | `/insights` | Month-over-month deltas, Essential vs. Discretionary table, explainable Z-score/IQR anomalies, duplicate candidates |
| **Subscriptions** | `/subscriptions` | Classifies subscriptions, recurring bills, and P2P transfers across Weekly / Biweekly / Monthly / Quarterly / Annual cadences |
| **Budget Planner** | `/budgets` | Monthly category caps, accurate >100% overspend tracking, data-driven target recommendations, review reminder CRUD |
| **Savings Goals** | `/goals` | Goal target tracking, monthly pace ETA calculations, observed monthly cash-flow surplus comparison |
| **Agent Activity** | `/agent-activity` | Searchable run history, expandable JSON tool inputs/outputs, verified action cards, fallback/recovery alerts |
| **Settings & Profile** | `/settings`, `/profile` | Default savings goal, default import mode, Essential category toggles, import audit log, password updates |

### 4. Production-Conscious Authentication & Multi-User Isolation
- **Auth flows:** Register, Login, Logout, Profile, Password Change, and single-use Forgot/Reset Password tokens (honestly reporting when SMTP is unconfigured without pretending emails were sent).
- **Security controls:** Argon2id password hashing, in-memory Bearer JWT access tokens, `HttpOnly` + `SameSite=Lax` rotated refresh cookies with double-submit `X-CSRF-Token` validation, auth endpoint rate limiting (`429`), strict settings key allowlisting, and per-`user_id` ORM filtering across every table.

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Client ["Frontend (React 18 · Vite · Tailwind CSS · Recharts)"]
        Pages["9 Workspace Pages + Auth"]
        API_Client["Axios Client\n(In-memory JWT + CSRF Refresh Interceptor)"]
    end

    subgraph Server ["Backend (FastAPI · Python 3.11+)"]
        Routers["Routers: auth · transactions · analytics · agent · planning"]
        Ingest["backend/ingestion.py\n(CSV · Excel · PDF · Magic-Byte Checks)"]
        Intel["backend/intelligence.py\n(MoM · Recurring · Duplicates · Anomalies · Health)"]
        Agent["backend/agent.py + tools.py\n(LangGraph StateGraph · Groq · HITL Approval)"]
        Sec["backend/security.py\n(Argon2id · JWT · Rate Limiter)"]
    end

    DB[("SQLite Database\n(SQLAlchemy 2 ORM · Per-User Scoped)")]

    Pages --> API_Client --> Routers
    Routers --> Sec
    Routers --> Ingest
    Routers --> Intel
    Routers --> Agent
    Agent --> Intel
    Routers <--> DB
    Agent <--> DB
```

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, React Router 6, Tailwind CSS 3, Recharts, Axios, Lucide React |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, SQLite |
| **AI & Data** | LangGraph, LangChain Core, Groq Python SDK, Pandas, NumPy, `openpyxl`, `pdfplumber` |
| **Security & QA** | `argon2-cffi`, `PyJWT`, `python-dotenv`, `pytest` |

---

## 📋 Prerequisites

- **Python** `3.11+`
- **Node.js** `18+` and **npm**
- **Groq API key** *(optional)* — enables LLM tool selection and Markdown narrative synthesis; without it, all features run locally in deterministic mode

---

## ⚙️ Installation & Setup

### 1. Clone the repository

```powershell
git clone https://github.com/Ankityadav550/WhereIsMyMoney.git
cd WhereIsMyMoney\whereismymoney_ai
```

### 2. Configure the FastAPI Backend

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

<details>
<summary><strong>Environment Variables Reference (<code>.env.example</code>)</strong></summary>

| Variable | Description | Default |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | Optional server-side Groq API key (never exposed to browser) | *(empty)* |
| `GROQ_MODEL` | Active Groq tool-calling model ID | `openai/gpt-oss-120b` |
| `DATABASE_PATH` | SQLite database file path | `whereismymoney.db` |
| `ENVIRONMENT` | `development` or `production` | `development` |
| `JWT_SECRET_KEY` | Strong random signing secret (enforced in production) | `change-me-to-a-long-random-secret` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Bearer JWT expiration window | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh session cookie lifetime | `7` |
| `COOKIE_SECURE` | Set `true` behind HTTPS in production | `false` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed origins (strictly enforced in production) | `http://localhost:5173,http://127.0.0.1:5173` |
| `MAX_UPLOAD_SIZE_MB` | Maximum allowed statement upload size in MB | `10` |

</details>

### 3. Configure the React Frontend

```powershell
cd frontend-react
Copy-Item .env.example .env
npm install
```

> `frontend-react/.env.example` configures `VITE_API_URL=http://127.0.0.1:8000`.

---

## 🚀 Running the Application

Run the backend and frontend in two separate terminals:

```powershell
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000 · Docs: /docs)
cd WhereIsMyMoney\whereismymoney_ai
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

```powershell
# Terminal 2 — React Vite Dev Server (http://127.0.0.1:5173)
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
npm run dev
```

---

## 🧪 Demo Login & Synthetic Dataset

1. **Fresh Workspace (Recommended):** Open **http://127.0.0.1:5173/**, click **Create an account** (`/register`), and upload the bundled 32-row synthetic dataset [`data/sample_transactions.csv`](data/sample_transactions.csv) from the sidebar.
2. **Local Development Demo Account:** When running in `ENVIRONMENT=development` on a migrated database, the seeded demo account uses `demo@whereismymoney.local` / `DemoPass@123` (override via `DEMO_ACCOUNT_EMAIL` and `DEMO_ACCOUNT_PASSWORD`; in `production`, `DEMO_ACCOUNT_PASSWORD` must be explicitly configured).

---

## ✅ Testing & Production Build

```powershell
# Run backend test suite (38 tests covering ingestion, auth/isolation, intelligence, and LangGraph agent)
cd WhereIsMyMoney\whereismymoney_ai
.\.venv\Scripts\python.exe -m pytest -v

# Build production React bundle
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
npm run build
```

---

## 📁 Project Structure

```text
whereismymoney_ai/
├── backend/
│   ├── agent.py              # LangGraph workflow, Groq tool-calling, HITL execution & SQLite verification
│   ├── analysis.py           # Compatibility facade re-exporting ingestion & intelligence
│   ├── config.py             # Environment, CORS, upload limit, and Groq model helpers
│   ├── database.py           # SQLAlchemy ORM sessions, safe migrations, per-user isolated queries
│   ├── deps.py               # FastAPI Bearer JWT dependency
│   ├── ingestion.py          # CSV/Excel/PDF parser, sheet/header detection, magic-byte validation
│   ├── intelligence.py       # Financial analytics, MoM variance, recurring, duplicates, anomalies, health
│   ├── main.py               # FastAPI app initialization & CORS middleware
│   ├── models.py             # SQLAlchemy declarative models
│   ├── routers/              # auth, transactions, analytics, agent, planning API routes
│   ├── schemas.py            # Pydantic v2 request schemas & settings allowlist validation
│   ├── security.py           # Argon2id hashing, JWT creation/decoding, opaque tokens, rate limiter
│   └── tools.py              # LangChain @tool registry & Groq JSON schemas
├── data/
│   └── sample_transactions.csv
├── frontend-react/
│   └── src/
│       ├── components/       # Layout, SidebarUploader, MarkdownText, PeriodFilterBar, ErrorBoundary, etc.
│       ├── context/          # AuthContext & ToastContext
│       ├── hooks/            # useApiData (with stale-request cancellation)
│       ├── pages/            # 9 dashboard routes + Profile & 4 Auth pages
│       ├── services/         # Axios API client with silent refresh & CSRF interceptor
│       └── utils/            # INR/axis formatters & FastAPI error normalization
├── tests/                    # Pytest integration & unit suite
├── .env.example
├── .gitignore
└── requirements.txt
```

---

## 🔌 API Reference

<details>
<summary><strong>Click to expand REST endpoints</strong></summary>

| Domain | Endpoints |
| :--- | :--- |
| **Health** | `GET /health` |
| **Auth & Profile** | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/forgot-password`, `POST /auth/reset-password` |
| **Transactions** | `POST /transactions/inspect`, `POST /transactions/upload`, `GET /transactions`, `PATCH /transactions/{id}/category`, `GET /transactions/imports` |
| **Analytics** | `GET /analysis`, `GET /analytics/overview`, `GET /analytics/spending`, `GET /analytics/recurring`, `GET /analytics/duplicates`, `GET /analytics/anomalies`, `GET /analytics/savings` |
| **AI Agent** | `POST /agent/investigate`, `GET /agent/runs`, `GET /agent/runs/{id}`, `POST /agent/runs/{id}/approve` |
| **Planning & Settings** | `GET/POST/DELETE /budgets`, `GET/POST/PATCH/DELETE /reminders`, `GET/POST/PATCH/DELETE /goals`, `GET /actions`, `GET/PUT /settings` |

</details>
