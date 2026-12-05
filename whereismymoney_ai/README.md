# WhereIsMyMoney AI

An agentic personal-finance investigation and planning application built with **FastAPI**, **LangGraph**, **SQLite**, and a modern **React + Vite + Tailwind CSS + Recharts** frontend (legacy Streamlit UI preserved in `frontend/`). Import CSV, Excel (including multi-sheet Paytm statements), or text-based PDF statements, explore financial intelligence across 9 views, and run a tool-calling LangGraph investigator with human-in-the-loop action approvals.

## Safety
Use sample or redacted data. This educational app does not connect to banks, move money, cancel subscriptions, or contact merchants. Duplicate/unusual flags are only candidates for human review, not proof of fraud. Not financial advice.

## Run on Windows (PowerShell)

### Terminal 1 — FastAPI Backend
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn backend.main:app --reload
```

### Terminal 2 — React Frontend
```powershell
cd frontend-react
Copy-Item .env.example .env
npm install
npm run dev
```

Open the React dashboard at http://localhost:5173 (or http://127.0.0.1:5173). API docs: http://127.0.0.1:8000/docs.

> Legacy Streamlit UI (preserved during migration): `.\.venv\Scripts\streamlit.exe run frontend/app.py` (http://localhost:8501).

Upload `data/sample_transactions.csv` or a Paytm Excel statement to try it. Optional: add a Groq API key to `.env`; without it, the LangGraph agent uses a transparent deterministic goal-aware tool selector and all analysis/actions work locally.

## Statement Formats
- **CSV / Excel (`.xlsx`, `.xls` where supported):** Automatically scans multiple sheets and skips title/banner/blank rows to detect `Date` / `Transaction Time`, `Description` / `Transaction Details` / `Remarks` / `Narration`, `Amount` + `Type` (`Dr/Cr`), or separate `Debit` / `Credit` (`Withdrawal` / `Deposit`) columns. Includes a manual column-mapping fallback in the UI.
- **PDF (`.pdf`):** Extracts tables or text-line entries from text-based statements.

## API
- `GET /health`
- `POST /transactions/inspect`, `POST /transactions/upload`, `GET /transactions`, `PATCH /transactions/{id}/category`, `GET /transactions/imports`
- `GET /analysis`, `/analytics/overview`, `/analytics/spending`, `/analytics/recurring`, `/analytics/duplicates`, `/analytics/anomalies`, `/analytics/savings`
- `POST /agent/investigate`, `GET /agent/runs`, `GET /agent/runs/{id}`, `POST /agent/runs/{id}/approve`
- `GET/POST/DELETE /budgets`, `GET/POST/PATCH/DELETE /reminders`, `GET/POST/PATCH/DELETE /goals`, `GET /actions`, `GET/PUT /settings`
