<div align="center">

# 💸 WhereIsMyMoney AI

### Agentic Personal Finance Intelligence Suite

[![Live Demo](https://img.shields.io/badge/Live_Demo-Render-46E3B7?style=flat-square&logo=render&logoColor=0F172A)](https://whereismymoney-1.onrender.com)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=0F172A)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflow-1C3C3C?style=flat-square)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-Tool_Calling-F55036?style=flat-square)](https://groq.com/)
[![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy_2-003B57?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)

**Turn raw bank, wallet, and UPI statements into interactive analytics, anomaly audits, and human-approved savings plans.**

[Live Demo](#-live-demo) · [Main Features](#-main-features) · [Screenshots](#-application-screenshots) · [Tech Stack](#-technology-stack) · [Quick Start](#-quick-start) · [Full Documentation](whereismymoney_ai/README.md)

</div>

---

## 📌 Overview

**WhereIsMyMoney AI** is a full-stack agentic personal finance web application. Users upload messy **CSV, multi-sheet Excel, or PDF** bank/UPI statements into isolated authenticated workspaces where deterministic financial analytics and a **LangGraph + Groq** investigation agent surface spending spikes, duplicate charges, statistical outliers, recurring subscriptions, and user-approved budget plans.

> **📖 Complete Documentation:** Architecture diagrams, agent workflow internals, environment variables, Render deployment steps, REST API reference, security design, and testing details live in **[`whereismymoney_ai/README.md`](whereismymoney_ai/README.md)**.

---

## 🌐 Live Demo

| Service | Link | Notes |
| :--- | :--- | :--- |
| **Web Application (React)** | https://whereismymoney-1.onrender.com | Multi-page dark fintech workspace |
| **API Health Check** | https://whereismymoney-u83r.onrender.com/health | FastAPI & Groq status |
| **Swagger API Docs** | https://whereismymoney-u83r.onrender.com/docs | Interactive OpenAPI endpoints |

> *Render free instances sleep after inactivity—allow 30–60 seconds on the first request. Use the included [`sample_transactions.csv`](whereismymoney_ai/data/sample_transactions.csv) to explore with synthetic data.*

---

## ✨ Main Features

- **Smart Statement Ingestion:** Auto-parses CSV, multi-sheet Paytm/bank Excel workbooks, and text PDFs with header detection, deduplication, and manual column-mapping fallback.
- **Agentic Financial Investigator:** Compiled **LangGraph** workflow using **Groq** tool calling (with a deterministic fallback) to run targeted analytics and explain spending drivers in Markdown.
- **Human-in-the-Loop Governance:** Proposes budgets and review reminders, pauses for user approval and cap overrides, and verifies persisted writes against SQLite.
- **Spending, Anomaly & Subscription Audits:** Month-over-month variance, Z-score/IQR outlier detection, duplicate charge scoring, and cadence-based subscription projections.
- **Multi-User Workspace Security:** Argon2id password hashing, in-memory JWT access tokens, rotated `HttpOnly` refresh cookies with CSRF protection, rate limiting, and per-user data isolation.

---

## 📸 Application Screenshots

### Financial Overview Dashboard
![WhereIsMyMoney AI Financial Overview Dashboard](whereismymoney_ai/docs/screenshots/dashboard.png)
*KPI summary, Financial Health Score (`89 / 100`), period filtering, and interactive Recharts cash-flow visualizations.*

### AI Financial Investigator
![WhereIsMyMoney AI Financial Investigator](whereismymoney_ai/docs/screenshots/ai-investigator.png)
*LangGraph + Groq tool-calling analysis with Markdown findings, savings breakdown, and verified action execution.*

### Recurring Payments & Subscriptions
![WhereIsMyMoney AI Subscriptions Tracker](whereismymoney_ai/docs/screenshots/subscriptions.png)
*Cadence detection across subscriptions, recurring bills, and repeated P2P transfers with annualized cost projections.*

### Account Registration & Workspace Isolation
![WhereIsMyMoney AI Account Registration](whereismymoney_ai/docs/screenshots/registration.png)
*Isolated workspace sign-up flow with real-time 5-rule password strength validation.*

---

## 🛠️ Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, React Router DOM 6, Tailwind CSS 3, Recharts 2, Axios, Lucide React |
| **Backend** | FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2 (`SQLite`) |
| **AI & Analytics** | LangGraph, LangChain Core (`@tool`), Groq SDK, Pandas, NumPy, `openpyxl`, `pdfplumber` |
| **Auth & Testing** | `argon2-cffi` (Argon2id), `PyJWT`, `HttpOnly` refresh cookies + CSRF, `pytest` (38 tests) |

---

## 💻 Quick Start

```powershell
# 1. Clone the repository and enter the app directory
git clone https://github.com/Ankityadav550/WhereIsMyMoney.git
cd WhereIsMyMoney\whereismymoney_ai

# 2. Set up and start the FastAPI backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a second terminal:

```powershell
# 3. Set up and start the React frontend
cd WhereIsMyMoney\whereismymoney_ai\frontend-react
Copy-Item .env.example .env
npm install
npm run dev
```

Open **http://127.0.0.1:5173/** to register and upload `whereismymoney_ai/data/sample_transactions.csv`.

---

## 📚 Full Documentation

Read **[`whereismymoney_ai/README.md`](whereismymoney_ai/README.md)** for the complete project guide, including:
- Detailed LangGraph agent pipeline & tool trace architecture
- Complete environment variable reference & Render deployment setup
- Project file structure, API endpoint table, and `pytest` / Vite build verification
