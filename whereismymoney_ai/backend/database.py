from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
from typing import Any, Iterator

from dotenv import load_dotenv
from sqlalchemy import create_engine, delete, event, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend import config, security
from backend.intelligence import DEFAULT_ESSENTIAL_CATEGORIES, normalize_category_name
from backend.models import (
    ActionLog,
    AgentRun,
    Base,
    Budget,
    ImportHistory,
    PasswordResetToken,
    RefreshSession,
    Reminder,
    SavingsGoal,
    Transaction,
    User,
    UserSetting,
)

load_dotenv()
DB_PATH = os.getenv("DATABASE_PATH", "whereismymoney.db")
logger = config.get_logger("whereismymoney.database")

_ENGINES: dict[str, tuple[Engine, sessionmaker[Session]]] = {}


def _get_engine_and_factory() -> tuple[Engine, sessionmaker[Session]]:
    abs_path = str(Path(DB_PATH).resolve())
    if abs_path not in _ENGINES:
        engine = create_engine(
            f"sqlite:///{abs_path}",
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn: Any, _conn_record: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
        _ENGINES[abs_path] = (engine, factory)
    return _ENGINES[abs_path]


@contextmanager
def get_session() -> Iterator[Session]:
    """Provide a transactional SQLAlchemy ORM session."""
    _, factory = _get_engine_and_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def connect() -> sqlite3.Connection:
    """Low-level SQLite connection helper used for schema inspection/migration."""
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _existing_tables(c: sqlite3.Connection) -> set[str]:
    return {
        row["name"]
        for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }


def _existing_columns(c: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in c.execute(f"PRAGMA table_info({table})").fetchall()}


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


def _ensure_demo_user(session: Session) -> User:
    email = config.get_demo_account_email()
    user = session.scalar(select(User).where(func.lower(User.email) == email))
    if user:
        return user
    try:
        raw_pw = config.get_demo_account_password()
    except RuntimeError:
        raw_pw = secrets.token_urlsafe(32)
        logger.warning(
            "DEMO_ACCOUNT_PASSWORD is not set in production; created locked legacy account '%s' with a random unshared password.",
            email,
        )
    user = User(
        full_name="Demo Account (Legacy Data)",
        email=email,
        password_hash=security.hash_password(raw_pw),
        is_active=True,
        is_demo=True,
    )
    session.add(user)
    session.flush()
    return user


def init_db() -> None:
    """Safely initialize and non-destructively migrate SQLite schema to multi-user ORM."""
    db_file = Path(DB_PATH)
    legacy_tables = {
        "transactions",
        "budgets",
        "reminders",
        "actions",
        "savings_goals",
        "agent_runs",
        "import_history",
        "app_settings",
    }

    needs_migration = False
    if db_file.exists() and db_file.stat().st_size > 0:
        with connect() as c:
            tables = _existing_tables(c)
            for t in legacy_tables & tables:
                cols = _existing_columns(c, t)
                if "user_id" not in cols:
                    needs_migration = True
                    break

    if needs_migration:
        backup_path = Path(f"{DB_PATH}.pre_auth.bak")
        if not backup_path.exists():
            shutil.copy2(db_file, backup_path)
            logger.info("Created pre-auth database backup at %s", backup_path)

    engine, _ = _get_engine_and_factory()
    # Create users/auth tables and any missing domain tables first
    Base.metadata.create_all(engine)

    with connect() as c:
        tables = _existing_tables(c)
        has_legacy_rows = False
        for t in legacy_tables & tables:
            cols = _existing_columns(c, t)
            if "user_id" not in cols:
                cnt = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                if cnt > 0:
                    has_legacy_rows = True
                    break

    demo_user_id: int | None = None
    if has_legacy_rows:
        with get_session() as session:
            demo_user = _ensure_demo_user(session)
            demo_user_id = demo_user.id

    with connect() as c:
        tables = _existing_tables(c)
        for t in (
            "transactions",
            "budgets",
            "reminders",
            "actions",
            "savings_goals",
            "agent_runs",
            "import_history",
        ):
            if t not in tables:
                continue
            cols = _existing_columns(c, t)
            if t == "transactions":
                if "reference_number" not in cols:
                    c.execute("ALTER TABLE transactions ADD COLUMN reference_number TEXT DEFAULT ''")
                if "tx_hash" not in cols:
                    c.execute("ALTER TABLE transactions ADD COLUMN tx_hash TEXT DEFAULT ''")
                if "created_at" not in cols:
                    c.execute("ALTER TABLE transactions ADD COLUMN created_at TEXT DEFAULT ''")
                c.execute(
                    "UPDATE transactions SET reference_number='' WHERE reference_number IS NULL"
                )
                c.execute("UPDATE transactions SET tx_hash='' WHERE tx_hash IS NULL")
                c.execute("UPDATE transactions SET created_at='' WHERE created_at IS NULL")
            if t == "reminders" and "status" not in cols:
                c.execute("ALTER TABLE reminders ADD COLUMN status TEXT DEFAULT 'pending'")
                c.execute("UPDATE reminders SET status='pending' WHERE status IS NULL")

            if "user_id" not in cols:
                c.execute(f"ALTER TABLE {t} ADD COLUMN user_id INTEGER REFERENCES users(id)")
                if demo_user_id is not None:
                    c.execute(f"UPDATE {t} SET user_id = ? WHERE user_id IS NULL", (demo_user_id,))
                else:
                    # Table had 0 rows; nothing to backfill
                    pass
                c.execute(f"CREATE INDEX IF NOT EXISTS ix_{t}_user_id ON {t}(user_id)")

        if "budgets" in tables:
            c.execute(
                """
                DELETE FROM budgets
                WHERE id NOT IN (
                    SELECT MAX(id) FROM budgets GROUP BY user_id, LOWER(category)
                )
                """
            )
            c.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_budgets_user_category ON budgets(user_id, category)"
            )
        if "transactions" in tables:
            c.execute(
                "CREATE INDEX IF NOT EXISTS ix_transactions_user_date ON transactions(user_id, date)"
            )
            c.execute(
                "CREATE INDEX IF NOT EXISTS ix_transactions_user_hash ON transactions(user_id, tx_hash)"
            )

        # Migrate legacy app_settings (which used key TEXT PRIMARY KEY without user_id)
        if "app_settings" in tables:
            settings_cols = _existing_columns(c, "app_settings")
            if "user_id" not in settings_cols:
                legacy_settings = c.execute("SELECT key, value, updated_at FROM app_settings").fetchall()
                c.execute("ALTER TABLE app_settings RENAME TO app_settings_legacy")
                c.execute(
                    """
                    CREATE TABLE app_settings (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        "key" VARCHAR(120) NOT NULL,
                        value TEXT NOT NULL,
                        updated_at VARCHAR(64) NOT NULL,
                        CONSTRAINT uq_app_settings_user_key UNIQUE (user_id, "key")
                    )
                    """
                )
                c.execute("CREATE INDEX IF NOT EXISTS ix_app_settings_user_id ON app_settings(user_id)")
                if legacy_settings and demo_user_id is not None:
                    for row in legacy_settings:
                        c.execute(
                            'INSERT INTO app_settings(user_id, "key", value, updated_at) VALUES(?,?,?,?)',
                            (demo_user_id, row["key"], row["value"], row["updated_at"] or ""),
                        )
                c.execute("DROP TABLE app_settings_legacy")
        c.commit()

    Base.metadata.create_all(engine)
    _normalize_existing_categories_safely()


def _normalize_existing_categories_safely() -> None:
    """Idempotently normalize emoji/# prefixes in stored categories without deleting rows."""
    with get_session() as session:
        tx_rows = session.scalars(select(Transaction)).all()
        for tx in tx_rows:
            norm = normalize_category_name(tx.category)
            if norm != tx.category:
                tx.category = norm

        budget_rows = session.scalars(select(Budget)).all()
        existing_by_user: dict[int, set[str]] = {}
        for b in budget_rows:
            existing_by_user.setdefault(b.user_id, set()).add(b.category.strip().lower())
        for b in budget_rows:
            norm = normalize_category_name(b.category)
            if norm != b.category:
                user_cats = existing_by_user[b.user_id]
                if norm.lower() not in user_cats:
                    user_cats.discard(b.category.strip().lower())
                    user_cats.add(norm.lower())
                    b.category = norm


# ---------------------------------------------------------------------------
# User & Auth Persistence
# ---------------------------------------------------------------------------

def _user_to_dict(u: User) -> dict[str, Any]:
    return {
        "id": u.id,
        "full_name": u.full_name,
        "email": u.email,
        "is_active": u.is_active,
        "is_demo": u.is_demo,
        "created_at": u.created_at.isoformat() if u.created_at else "",
    }


def create_user(
    full_name: str,
    email: str,
    password_hash: str,
    *,
    is_demo: bool = False,
) -> dict[str, Any]:
    norm_email = email.strip().lower()
    with get_session() as session:
        user = User(
            full_name=full_name.strip(),
            email=norm_email,
            password_hash=password_hash,
            is_active=True,
            is_demo=is_demo,
        )
        session.add(user)
        session.flush()
        return _user_to_dict(user)


def get_user_by_email(email: str, *, include_hash: bool = False) -> dict[str, Any] | None:
    norm_email = (email or "").strip().lower()
    with get_session() as session:
        u = session.scalar(select(User).where(func.lower(User.email) == norm_email))
        if not u:
            return None
        d = _user_to_dict(u)
        if include_hash:
            d["password_hash"] = u.password_hash
        return d


def get_user_by_id(user_id: int, *, include_hash: bool = False) -> dict[str, Any] | None:
    with get_session() as session:
        u = session.get(User, int(user_id))
        if not u:
            return None
        d = _user_to_dict(u)
        if include_hash:
            d["password_hash"] = u.password_hash
        return d


def update_user_password(user_id: int, new_password_hash: str) -> bool:
    with get_session() as session:
        u = session.get(User, int(user_id))
        if not u:
            return False
        u.password_hash = new_password_hash
        u.updated_at = datetime.now(timezone.utc)
        return True


def create_refresh_session(
    user_id: int, token_hash: str, csrf_token: str, expires_at: datetime
) -> int:
    with get_session() as session:
        rs = RefreshSession(
            user_id=user_id,
            token_hash=token_hash,
            csrf_token=csrf_token,
            revoked=False,
            expires_at=expires_at,
        )
        session.add(rs)
        session.flush()
        return rs.id


def get_refresh_session_by_hash(token_hash: str) -> dict[str, Any] | None:
    with get_session() as session:
        rs = session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        )
        if not rs:
            return None
        return {
            "id": rs.id,
            "user_id": rs.user_id,
            "token_hash": rs.token_hash,
            "csrf_token": rs.csrf_token,
            "revoked": rs.revoked,
            "expires_at": rs.expires_at,
        }


def revoke_refresh_session(session_id: int) -> None:
    with get_session() as session:
        rs = session.get(RefreshSession, int(session_id))
        if rs:
            rs.revoked = True


def revoke_refresh_session_by_hash(token_hash: str) -> None:
    with get_session() as session:
        rs = session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        )
        if rs:
            rs.revoked = True


def revoke_all_user_sessions(user_id: int) -> None:
    with get_session() as session:
        rows = session.scalars(
            select(RefreshSession).where(
                RefreshSession.user_id == user_id, RefreshSession.revoked == False  # noqa: E712
            )
        ).all()
        for r in rows:
            r.revoked = True


def create_password_reset_token(user_id: int, token_hash: str, expires_at: datetime) -> int:
    with get_session() as session:
        # Invalidate previous unused reset tokens for this user
        prev = session.scalars(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used == False,  # noqa: E712
            )
        ).all()
        for p in prev:
            p.used = True
        tok = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            used=False,
            expires_at=expires_at,
        )
        session.add(tok)
        session.flush()
        return tok.id


def get_password_reset_token(token_hash: str) -> dict[str, Any] | None:
    with get_session() as session:
        tok = session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        if not tok:
            return None
        return {
            "id": tok.id,
            "user_id": tok.user_id,
            "used": tok.used,
            "expires_at": tok.expires_at,
        }


def mark_password_reset_used(token_id: int) -> None:
    with get_session() as session:
        tok = session.get(PasswordResetToken, int(token_id))
        if tok:
            tok.used = True


# ---------------------------------------------------------------------------
# User-Isolated Financial Data Operations
# ---------------------------------------------------------------------------

def _tx_to_dict(t: Transaction) -> dict[str, Any]:
    return {
        "id": t.id,
        "user_id": t.user_id,
        "date": t.date,
        "description": t.description,
        "merchant": t.merchant,
        "amount": float(t.amount),
        "direction": t.direction,
        "category": t.category,
        "reference_number": t.reference_number or "",
        "tx_hash": t.tx_hash or "",
        "created_at": t.created_at or "",
    }


def replace_transactions(rows: list[dict[str, Any]], user_id: int) -> int:
    """Replace only the specified user's transactions."""
    enriched = _with_hashes(rows)
    with get_session() as session:
        session.execute(delete(Transaction).where(Transaction.user_id == user_id))
        for r in enriched:
            session.add(
                Transaction(
                    user_id=user_id,
                    date=str(r["date"]),
                    description=str(r["description"]),
                    merchant=str(r["merchant"]),
                    amount=float(r["amount"]),
                    direction=str(r["direction"]),
                    category=str(r["category"]),
                    reference_number=str(r.get("reference_number") or ""),
                    tx_hash=str(r["tx_hash"]),
                )
            )
    return len(enriched)


def append_transactions(rows: list[dict[str, Any]], user_id: int) -> tuple[int, int]:
    """Append transactions for user_id while skipping rows already present for that user."""
    enriched = _with_hashes(rows)
    with get_session() as session:
        existing_rows = session.scalars(
            select(Transaction).where(Transaction.user_id == user_id)
        ).all()
        existing_hashes: set[str] = set()
        occ_counts: dict[tuple[str, str, str, str, str], int] = {}
        for er in existing_rows:
            if er.tx_hash:
                existing_hashes.add(er.tx_hash)
            else:
                sig = (
                    str(er.date or "").strip(),
                    str(er.description or "").strip().lower(),
                    f"{float(er.amount or 0.0):.2f}",
                    str(er.direction or "").strip().lower(),
                    str(er.reference_number or "").strip().lower(),
                )
                occ = occ_counts.get(sig, 0)
                occ_counts[sig] = occ + 1
                existing_hashes.add(
                    compute_transaction_hash(
                        {
                            "date": sig[0],
                            "description": sig[1],
                            "amount": er.amount,
                            "direction": sig[3],
                            "reference_number": sig[4],
                        },
                        occ,
                    )
                )

        to_insert = [r for r in enriched if r["tx_hash"] not in existing_hashes]
        duplicate_skipped = len(enriched) - len(to_insert)
        for r in to_insert:
            session.add(
                Transaction(
                    user_id=user_id,
                    date=str(r["date"]),
                    description=str(r["description"]),
                    merchant=str(r["merchant"]),
                    amount=float(r["amount"]),
                    direction=str(r["direction"]),
                    category=str(r["category"]),
                    reference_number=str(r.get("reference_number") or ""),
                    tx_hash=str(r["tx_hash"]),
                )
            )
    return len(to_insert), duplicate_skipped


def get_transactions(user_id: int) -> list[dict[str, Any]]:
    with get_session() as session:
        rows = session.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.date.desc(), Transaction.id.desc())
        ).all()
        return [_tx_to_dict(r) for r in rows]


def update_transaction_category(tx_id: int, category: str, user_id: int) -> bool:
    clean_cat = normalize_category_name(category)
    with get_session() as session:
        tx = session.scalar(
            select(Transaction).where(Transaction.id == tx_id, Transaction.user_id == user_id)
        )
        if not tx:
            return False
        tx.category = clean_cat
        return True


def create_budget(category: str, limit: float, user_id: int) -> int:
    clean_cat = normalize_category_name(category)
    with get_session() as session:
        existing = session.scalar(
            select(Budget).where(
                Budget.user_id == user_id, func.lower(Budget.category) == clean_cat.lower()
            )
        )
        if existing:
            existing.category = clean_cat
            existing.monthly_limit = float(limit)
            session.flush()
            return int(existing.id)
        b = Budget(user_id=user_id, category=clean_cat, monthly_limit=float(limit))
        session.add(b)
        session.flush()
        return int(b.id)


def delete_budget(budget_id: int, user_id: int) -> bool:
    with get_session() as session:
        b = session.scalar(
            select(Budget).where(Budget.id == budget_id, Budget.user_id == user_id)
        )
        if not b:
            return False
        session.delete(b)
        return True


def create_reminder(
    title: str, due_date: str, note: str = "", status: str = "pending", *, user_id: int
) -> int:
    with get_session() as session:
        r = Reminder(
            user_id=user_id, title=title, due_date=due_date, note=note, status=status
        )
        session.add(r)
        session.flush()
        return int(r.id)


def update_reminder_status(reminder_id: int, status: str, user_id: int) -> bool:
    with get_session() as session:
        r = session.scalar(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )
        if not r:
            return False
        r.status = status
        return True


def delete_reminder(reminder_id: int, user_id: int) -> bool:
    with get_session() as session:
        r = session.scalar(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )
        if not r:
            return False
        session.delete(r)
        return True


def add_action(kind: str, description: str, status: str = "completed", *, user_id: int) -> int:
    with get_session() as session:
        a = ActionLog(
            user_id=user_id, action_type=kind, description=description, status=status
        )
        session.add(a)
        session.flush()
        return int(a.id)


def create_savings_goal(
    name: str,
    target_amount: float,
    current_saved: float = 0.0,
    monthly_target: float = 0.0,
    target_date: str = "",
    *,
    user_id: int,
) -> int:
    with get_session() as session:
        g = SavingsGoal(
            user_id=user_id,
            name=name.strip(),
            target_amount=float(target_amount),
            current_saved=float(current_saved),
            monthly_target=float(monthly_target),
            target_date=target_date,
        )
        session.add(g)
        session.flush()
        return int(g.id)


def update_savings_goal(
    goal_id: int,
    user_id: int,
    *,
    current_saved: float | None = None,
    monthly_target: float | None = None,
    target_amount: float | None = None,
    status: str | None = None,
) -> bool:
    with get_session() as session:
        g = session.scalar(
            select(SavingsGoal).where(
                SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id
            )
        )
        if not g:
            return False
        changed = False
        if current_saved is not None:
            g.current_saved = float(current_saved)
            changed = True
        if monthly_target is not None:
            g.monthly_target = float(monthly_target)
            changed = True
        if target_amount is not None:
            g.target_amount = float(target_amount)
            changed = True
        if status is not None:
            g.status = status
            changed = True
        return changed


def delete_savings_goal(goal_id: int, user_id: int) -> bool:
    with get_session() as session:
        g = session.scalar(
            select(SavingsGoal).where(
                SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id
            )
        )
        if not g:
            return False
        session.delete(g)
        return True


def record_import_history(
    *,
    user_id: int,
    filename: str,
    detected_format: str,
    sheet_name: str | None,
    imported_count: int,
    skipped_rows: int,
    duplicate_skipped: int,
    total_income: float,
    total_expense: float,
) -> int:
    with get_session() as session:
        ih = ImportHistory(
            user_id=user_id,
            filename=filename,
            detected_format=detected_format,
            sheet_name=sheet_name or "",
            imported_count=int(imported_count),
            skipped_rows=int(skipped_rows),
            duplicate_skipped=int(duplicate_skipped),
            total_income=float(total_income),
            total_expense=float(total_expense),
        )
        session.add(ih)
        session.flush()
        return int(ih.id)


def create_agent_run(
    *,
    user_id: int,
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
    with get_session() as session:
        run = AgentRun(
            user_id=user_id,
            goal=goal,
            monthly_savings_goal=float(monthly_savings_goal),
            mode=mode,
            status=status,
            selected_tools_json=json.dumps(selected_tools),
            tool_trace_json=json.dumps(tool_trace),
            findings_json=json.dumps(findings),
            planned_actions_json=json.dumps(planned_actions),
            approved_actions_json=json.dumps(approved_actions),
            executed_actions_json=json.dumps(executed_actions),
            verification_json=json.dumps(verification),
            explanation=explanation,
            errors_json=json.dumps(errors),
        )
        session.add(run)
        session.flush()
        return int(run.id)


def update_agent_run(
    run_id: int,
    user_id: int,
    *,
    status: str,
    approved_actions: list[dict[str, Any]],
    executed_actions: list[dict[str, Any]],
    verification: dict[str, Any],
    errors: list[dict[str, Any]] | None = None,
    explanation: str | None = None,
) -> bool:
    with get_session() as session:
        run = session.scalar(
            select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == user_id)
        )
        if not run:
            return False
        run.status = status
        run.approved_actions_json = json.dumps(approved_actions)
        run.executed_actions_json = json.dumps(executed_actions)
        run.verification_json = json.dumps(verification)
        run.updated_at = datetime.now(timezone.utc).isoformat()
        if errors is not None:
            run.errors_json = json.dumps(errors)
        if explanation is not None:
            run.explanation = explanation
        return True


def _decode_agent_run(r: AgentRun) -> dict[str, Any]:
    return {
        "id": r.id,
        "user_id": r.user_id,
        "goal": r.goal,
        "monthly_savings_goal": r.monthly_savings_goal,
        "mode": r.mode,
        "status": r.status,
        "selected_tools": json.loads(r.selected_tools_json or "[]"),
        "tool_trace": json.loads(r.tool_trace_json or "[]"),
        "findings": json.loads(r.findings_json or "{}"),
        "planned_actions": json.loads(r.planned_actions_json or "[]"),
        "approved_actions": json.loads(r.approved_actions_json or "[]"),
        "executed_actions": json.loads(r.executed_actions_json or "[]"),
        "verification": json.loads(r.verification_json or "{}"),
        "explanation": r.explanation or "",
        "errors": json.loads(r.errors_json or "[]"),
        "created_at": r.created_at,
        "updated_at": r.updated_at,
    }


def get_agent_runs(user_id: int, limit: int = 50) -> list[dict[str, Any]]:
    with get_session() as session:
        rows = session.scalars(
            select(AgentRun)
            .where(AgentRun.user_id == user_id)
            .order_by(AgentRun.id.desc())
            .limit(limit)
        ).all()
        return [_decode_agent_run(r) for r in rows]


def get_agent_run(run_id: int, user_id: int) -> dict[str, Any] | None:
    with get_session() as session:
        r = session.scalar(
            select(AgentRun).where(AgentRun.id == run_id, AgentRun.user_id == user_id)
        )
        return _decode_agent_run(r) if r else None


def verify_record_exists(table: str, record_id: int, user_id: int) -> dict[str, Any] | None:
    model_map = {
        "budgets": Budget,
        "reminders": Reminder,
        "savings_goals": SavingsGoal,
        "actions": ActionLog,
    }
    model = model_map.get(table)
    if not model:
        raise ValueError(f"Unsupported verification table: {table}")
    with get_session() as session:
        row = session.scalar(
            select(model).where(model.id == int(record_id), model.user_id == user_id)
        )
        return _model_to_dict(row) if row else None


ALLOWED_SETTINGS_KEYS = {
    "default_savings_goal",
    "import_mode",
    "essential_categories",
    "currency_symbol",
}


def _dedupe_categories(cats: list[Any]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in cats:
        norm = normalize_category_name(raw)
        key = norm.lower()
        if key not in seen:
            seen.add(key)
            out.append(norm)
    return out


def get_settings(user_id: int) -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "default_savings_goal": 3000.0,
        "import_mode": "replace",
        "currency_symbol": "₹",
        "essential_categories": sorted(DEFAULT_ESSENTIAL_CATEGORIES),
    }
    with get_session() as session:
        rows = session.scalars(
            select(UserSetting).where(UserSetting.user_id == user_id)
        ).all()
        for r in rows:
            if r.key not in ALLOWED_SETTINGS_KEYS:
                continue
            try:
                val = json.loads(r.value)
            except Exception:
                val = r.value
            if r.key == "essential_categories" and isinstance(val, list):
                val = _dedupe_categories(val)
            defaults[r.key] = val
    return defaults


def update_settings(updates: dict[str, Any], user_id: int) -> dict[str, Any]:
    invalid = set(updates.keys()) - ALLOWED_SETTINGS_KEYS
    if invalid:
        raise ValueError(f"Unsupported settings key(s): {', '.join(sorted(invalid))}")
    sanitized: dict[str, Any] = {}
    for k, v in updates.items():
        if k == "essential_categories" and isinstance(v, list):
            sanitized[k] = _dedupe_categories(v)
        else:
            sanitized[k] = v

    now_str = datetime.now(timezone.utc).isoformat()
    with get_session() as session:
        for k, v in sanitized.items():
            existing = session.scalar(
                select(UserSetting).where(
                    UserSetting.user_id == user_id, UserSetting.key == k
                )
            )
            if existing:
                existing.value = json.dumps(v)
                existing.updated_at = now_str
            else:
                session.add(
                    UserSetting(user_id=user_id, key=k, value=json.dumps(v), updated_at=now_str)
                )
    return get_settings(user_id)


def _model_to_dict(obj: Any) -> dict[str, Any]:
    return {col.name: getattr(obj, col.name) for col in obj.__table__.columns}


def get_table(table: str, user_id: int) -> list[dict[str, Any]]:
    model_map = {
        "budgets": Budget,
        "reminders": Reminder,
        "actions": ActionLog,
        "savings_goals": SavingsGoal,
        "import_history": ImportHistory,
    }
    model = model_map.get(table)
    if not model:
        raise ValueError("Unsupported table")
    with get_session() as session:
        rows = session.scalars(
            select(model).where(model.user_id == user_id).order_by(model.id.desc())
        ).all()
        return [_model_to_dict(r) for r in rows]
