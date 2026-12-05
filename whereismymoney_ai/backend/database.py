from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from typing import Any
from dotenv import load_dotenv

load_dotenv()
DB_PATH = os.getenv("DATABASE_PATH", "whereismymoney.db")


def connect() -> sqlite3.Connection:
    """Open a SQLite connection with Row factory enabled."""
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _existing_columns(c: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in c.execute(f"PRAGMA table_info({table})")}


def _ensure_column(c: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    if column not in _existing_columns(c, table):
        c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def compute_transaction_hash(row: dict[str, Any], occurrence: int = 0) -> str:
    """Build a deterministic fingerprint for duplicate-import prevention."""
    key = "|".join(
        [
            str(row.get("date", "")).strip(),
            str(row.get("description", "")).strip().lower(),
            f"{float(row.get('amount', 0.0)):.2f}",
            str(row.get("direction", "")).strip().lower(),
            str(row.get("reference_number", "")).strip().lower(),
            str(occurrence),
        ]
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def _with_hashes(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: dict[tuple[str, str, str, str, str], int] = {}
    enriched: list[dict[str, Any]] = []
    for r in rows:
        sig = (
            str(r.get("date", "")).strip(),
            str(r.get("description", "")).strip().lower(),
            f"{float(r.get('amount', 0.0)):.2f}",
            str(r.get("direction", "")).strip().lower(),
            str(r.get("reference_number", "")).strip().lower(),
        )
        occ = counts.get(sig, 0)
        counts[sig] = occ + 1
        item = dict(r)
        item.setdefault("reference_number", "")
        item["tx_hash"] = item.get("tx_hash") or compute_transaction_hash(item, occ)
        enriched.append(item)
    return enriched


def init_db() -> None:
    """Create and non-destructively migrate all SQLite tables."""
    with connect() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS transactions(
                id INTEGER PRIMARY KEY,
                date TEXT,
                description TEXT,
                merchant TEXT,
                amount REAL,
                direction TEXT,
                category TEXT,
                reference_number TEXT DEFAULT '',
                tx_hash TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS budgets(
                id INTEGER PRIMARY KEY,
                category TEXT,
                monthly_limit REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS reminders(
                id INTEGER PRIMARY KEY,
                title TEXT,
                due_date TEXT,
                note TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS actions(
                id INTEGER PRIMARY KEY,
                action_type TEXT,
                description TEXT,
                status TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS savings_goals(
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                target_amount REAL NOT NULL,
                current_saved REAL DEFAULT 0,
                monthly_target REAL DEFAULT 0,
                target_date TEXT DEFAULT '',
                status TEXT DEFAULT 'active',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS agent_runs(
                id INTEGER PRIMARY KEY,
                goal TEXT NOT NULL,
                monthly_savings_goal REAL DEFAULT 0,
                mode TEXT DEFAULT 'deterministic',
                status TEXT DEFAULT 'completed',
                selected_tools_json TEXT DEFAULT '[]',
                tool_trace_json TEXT DEFAULT '[]',
                findings_json TEXT DEFAULT '{}',
                planned_actions_json TEXT DEFAULT '[]',
                approved_actions_json TEXT DEFAULT '[]',
                executed_actions_json TEXT DEFAULT '[]',
                verification_json TEXT DEFAULT '{}',
                explanation TEXT DEFAULT '',
                errors_json TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS import_history(
                id INTEGER PRIMARY KEY,
                filename TEXT,
                detected_format TEXT,
                sheet_name TEXT DEFAULT '',
                imported_count INTEGER DEFAULT 0,
                skipped_rows INTEGER DEFAULT 0,
                duplicate_skipped INTEGER DEFAULT 0,
                total_income REAL DEFAULT 0,
                total_expense REAL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS app_settings(
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        # Non-destructive migrations for pre-existing tables
        _ensure_column(c, "transactions", "reference_number", "TEXT DEFAULT ''")
        _ensure_column(c, "transactions", "tx_hash", "TEXT DEFAULT ''")
        _ensure_column(c, "transactions", "created_at", "TEXT DEFAULT ''")
        _ensure_column(c, "reminders", "status", "TEXT DEFAULT 'pending'")


def replace_transactions(rows: list[dict[str, Any]]) -> int:
    """Replace all transactions with the newly imported batch."""
    enriched = _with_hashes(rows)
    with connect() as c:
        c.execute("DELETE FROM transactions")
        c.executemany(
            """
            INSERT INTO transactions(date,description,merchant,amount,direction,category,reference_number,tx_hash)
            VALUES(:date,:description,:merchant,:amount,:direction,:category,:reference_number,:tx_hash)
            """,
            enriched,
        )
    return len(enriched)


def append_transactions(rows: list[dict[str, Any]]) -> tuple[int, int]:
    """Append transactions while skipping rows already present in SQLite."""
    enriched = _with_hashes(rows)
    with connect() as c:
        existing_rows = c.execute(
            "SELECT date,description,amount,direction,reference_number,tx_hash FROM transactions"
        ).fetchall()
        existing_hashes: set[str] = set()
        occ_counts: dict[tuple[str, str, str, str, str], int] = {}
        for er in existing_rows:
            if er["tx_hash"]:
                existing_hashes.add(er["tx_hash"])
            else:
                sig = (
                    str(er["date"] or "").strip(),
                    str(er["description"] or "").strip().lower(),
                    f"{float(er['amount'] or 0.0):.2f}",
                    str(er["direction"] or "").strip().lower(),
                    str(er["reference_number"] or "").strip().lower(),
                )
                occ = occ_counts.get(sig, 0)
                occ_counts[sig] = occ + 1
                existing_hashes.add(
                    compute_transaction_hash(
                        {
                            "date": sig[0],
                            "description": sig[1],
                            "amount": er["amount"],
                            "direction": sig[3],
                            "reference_number": sig[4],
                        },
                        occ,
                    )
                )

        to_insert = [r for r in enriched if r["tx_hash"] not in existing_hashes]
        duplicate_skipped = len(enriched) - len(to_insert)
        if to_insert:
            c.executemany(
                """
                INSERT INTO transactions(date,description,merchant,amount,direction,category,reference_number,tx_hash)
                VALUES(:date,:description,:merchant,:amount,:direction,:category,:reference_number,:tx_hash)
                """,
                to_insert,
            )
    return len(to_insert), duplicate_skipped


def get_transactions() -> list[dict[str, Any]]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM transactions ORDER BY date DESC,id DESC")]


def update_transaction_category(tx_id: int, category: str) -> bool:
    with connect() as c:
        cur = c.execute("UPDATE transactions SET category=? WHERE id=?", (category.strip(), tx_id))
        return cur.rowcount > 0


def create_budget(category: str, limit: float) -> int:
    with connect() as c:
        existing = c.execute(
            "SELECT id FROM budgets WHERE lower(category)=lower(?)", (category.strip(),)
        ).fetchone()
        if existing:
            c.execute(
                "UPDATE budgets SET category=?, monthly_limit=? WHERE id=?",
                (category.strip(), float(limit), existing["id"]),
            )
            return int(existing["id"])
        cur = c.execute(
            "INSERT INTO budgets(category,monthly_limit) VALUES(?,?)",
            (category.strip(), float(limit)),
        )
        return int(cur.lastrowid)


def delete_budget(budget_id: int) -> bool:
    with connect() as c:
        cur = c.execute("DELETE FROM budgets WHERE id=?", (budget_id,))
        return cur.rowcount > 0


def create_reminder(title: str, due_date: str, note: str = "", status: str = "pending") -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO reminders(title,due_date,note,status) VALUES(?,?,?,?)",
            (title, due_date, note, status),
        )
        return int(cur.lastrowid)


def update_reminder_status(reminder_id: int, status: str) -> bool:
    with connect() as c:
        cur = c.execute("UPDATE reminders SET status=? WHERE id=?", (status, reminder_id))
        return cur.rowcount > 0


def delete_reminder(reminder_id: int) -> bool:
    with connect() as c:
        cur = c.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
        return cur.rowcount > 0


def add_action(kind: str, description: str, status: str = "completed") -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO actions(action_type,description,status) VALUES(?,?,?)",
            (kind, description, status),
        )
        return int(cur.lastrowid)


def create_savings_goal(
    name: str,
    target_amount: float,
    current_saved: float = 0.0,
    monthly_target: float = 0.0,
    target_date: str = "",
) -> int:
    with connect() as c:
        cur = c.execute(
            """
            INSERT INTO savings_goals(name,target_amount,current_saved,monthly_target,target_date)
            VALUES(?,?,?,?,?)
            """,
            (name.strip(), float(target_amount), float(current_saved), float(monthly_target), target_date),
        )
        return int(cur.lastrowid)


def update_savings_goal(
    goal_id: int,
    *,
    current_saved: float | None = None,
    monthly_target: float | None = None,
    target_amount: float | None = None,
    status: str | None = None,
) -> bool:
    updates: list[str] = []
    params: list[Any] = []
    if current_saved is not None:
        updates.append("current_saved=?")
        params.append(float(current_saved))
    if monthly_target is not None:
        updates.append("monthly_target=?")
        params.append(float(monthly_target))
    if target_amount is not None:
        updates.append("target_amount=?")
        params.append(float(target_amount))
    if status is not None:
        updates.append("status=?")
        params.append(status)
    if not updates:
        return False
    params.append(goal_id)
    with connect() as c:
        cur = c.execute(f"UPDATE savings_goals SET {', '.join(updates)} WHERE id=?", params)
        return cur.rowcount > 0


def delete_savings_goal(goal_id: int) -> bool:
    with connect() as c:
        cur = c.execute("DELETE FROM savings_goals WHERE id=?", (goal_id,))
        return cur.rowcount > 0


def record_import_history(
    *,
    filename: str,
    detected_format: str,
    sheet_name: str | None,
    imported_count: int,
    skipped_rows: int,
    duplicate_skipped: int,
    total_income: float,
    total_expense: float,
) -> int:
    with connect() as c:
        cur = c.execute(
            """
            INSERT INTO import_history(
                filename,detected_format,sheet_name,imported_count,
                skipped_rows,duplicate_skipped,total_income,total_expense
            )
            VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                filename,
                detected_format,
                sheet_name or "",
                int(imported_count),
                int(skipped_rows),
                int(duplicate_skipped),
                float(total_income),
                float(total_expense),
            ),
        )
        return int(cur.lastrowid)


def create_agent_run(
    *,
    goal: str,
    monthly_savings_goal: float,
    mode: str,
    status: str,
    selected_tools: list[str],
    tool_trace: list[dict[str, Any]],
    findings: dict[str, Any],
    planned_actions: list[dict[str, Any]],
    approved_actions: list[dict[str, Any]],
    executed_actions: list[dict[str, Any]],
    verification: dict[str, Any],
    explanation: str,
    errors: list[dict[str, Any]],
) -> int:
    with connect() as c:
        cur = c.execute(
            """
            INSERT INTO agent_runs(
                goal,monthly_savings_goal,mode,status,selected_tools_json,
                tool_trace_json,findings_json,planned_actions_json,
                approved_actions_json,executed_actions_json,verification_json,
                explanation,errors_json
            )
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                goal,
                float(monthly_savings_goal),
                mode,
                status,
                json.dumps(selected_tools),
                json.dumps(tool_trace),
                json.dumps(findings),
                json.dumps(planned_actions),
                json.dumps(approved_actions),
                json.dumps(executed_actions),
                json.dumps(verification),
                explanation,
                json.dumps(errors),
            ),
        )
        return int(cur.lastrowid)


def update_agent_run(
    run_id: int,
    *,
    status: str,
    approved_actions: list[dict[str, Any]],
    executed_actions: list[dict[str, Any]],
    verification: dict[str, Any],
    errors: list[dict[str, Any]] | None = None,
    explanation: str | None = None,
) -> bool:
    with connect() as c:
        fields = [
            "status=?",
            "approved_actions_json=?",
            "executed_actions_json=?",
            "verification_json=?",
            "updated_at=CURRENT_TIMESTAMP",
        ]
        params: list[Any] = [
            status,
            json.dumps(approved_actions),
            json.dumps(executed_actions),
            json.dumps(verification),
        ]
        if errors is not None:
            fields.append("errors_json=?")
            params.append(json.dumps(errors))
        if explanation is not None:
            fields.append("explanation=?")
            params.append(explanation)
        params.append(run_id)
        cur = c.execute(f"UPDATE agent_runs SET {', '.join(fields)} WHERE id=?", params)
        return cur.rowcount > 0


def _decode_agent_run(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "goal": d["goal"],
        "monthly_savings_goal": d["monthly_savings_goal"],
        "mode": d["mode"],
        "status": d["status"],
        "selected_tools": json.loads(d.get("selected_tools_json") or "[]"),
        "tool_trace": json.loads(d.get("tool_trace_json") or "[]"),
        "findings": json.loads(d.get("findings_json") or "{}"),
        "planned_actions": json.loads(d.get("planned_actions_json") or "[]"),
        "approved_actions": json.loads(d.get("approved_actions_json") or "[]"),
        "executed_actions": json.loads(d.get("executed_actions_json") or "[]"),
        "verification": json.loads(d.get("verification_json") or "{}"),
        "explanation": d.get("explanation") or "",
        "errors": json.loads(d.get("errors_json") or "[]"),
        "created_at": d.get("created_at"),
        "updated_at": d.get("updated_at"),
    }


def get_agent_runs(limit: int = 50) -> list[dict[str, Any]]:
    with connect() as c:
        rows = c.execute(
            "SELECT * FROM agent_runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_decode_agent_run(r) for r in rows]


def get_agent_run(run_id: int) -> dict[str, Any] | None:
    with connect() as c:
        row = c.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        return _decode_agent_run(row) if row else None


def verify_record_exists(table: str, record_id: int) -> dict[str, Any] | None:
    if table not in {"budgets", "reminders", "savings_goals", "actions"}:
        raise ValueError(f"Unsupported verification table: {table}")
    with connect() as c:
        row = c.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone()
        return dict(row) if row else None


def get_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "default_savings_goal": 3000.0,
        "import_mode": "replace",
        "currency_symbol": "₹",
        "essential_categories": ["Bills & Utilities", "Health", "Transport", "Groceries", "Rent", "Education"],
    }
    with connect() as c:
        rows = c.execute("SELECT key, value FROM app_settings").fetchall()
    for r in rows:
        try:
            defaults[r["key"]] = json.loads(r["value"])
        except Exception:
            defaults[r["key"]] = r["value"]
    return defaults


def update_settings(updates: dict[str, Any]) -> dict[str, Any]:
    with connect() as c:
        for k, v in updates.items():
            c.execute(
                """
                INSERT INTO app_settings(key, value, updated_at)
                VALUES(?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP
                """,
                (k, json.dumps(v)),
            )
    return get_settings()


def get_table(table: str) -> list[dict[str, Any]]:
    if table not in {"budgets", "reminders", "actions", "savings_goals", "import_history"}:
        raise ValueError("Unsupported table")
    with connect() as c:
        return [dict(r) for r in c.execute(f"SELECT * FROM {table} ORDER BY id DESC")]
