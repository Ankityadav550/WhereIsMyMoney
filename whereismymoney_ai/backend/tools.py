from __future__ import annotations

from contextvars import ContextVar
from typing import Any

from langchain_core.tools import tool

from backend import database as db
from backend import intelligence as intel

_TX_CONTEXT: ContextVar[list[dict[str, Any]] | None] = ContextVar("tx_context", default=None)
_USER_CONTEXT: ContextVar[int | None] = ContextVar("user_context", default=None)


def set_transaction_context(rows: list[dict[str, Any]] | None) -> Any:
    """Bind an explicit transaction list for the current agent invocation."""
    return _TX_CONTEXT.set(rows)


def reset_transaction_context(token: Any) -> None:
    """Restore previous transaction context."""
    _TX_CONTEXT.reset(token)


def set_user_context(user_id: int | None) -> Any:
    """Bind the authenticated user_id for the current agent invocation."""
    return _USER_CONTEXT.set(user_id)


def reset_user_context(token: Any) -> None:
    """Restore previous user context."""
    _USER_CONTEXT.reset(token)


def _require_user_id() -> int:
    uid = _USER_CONTEXT.get()
    if uid is None:
        raise RuntimeError("Authenticated user context is required for tool execution.")
    return int(uid)


def _active_transactions() -> list[dict[str, Any]]:
    ctx_rows = _TX_CONTEXT.get()
    if ctx_rows is not None:
        return ctx_rows
    return db.get_transactions(_require_user_id())


@tool
def analyze_monthly_spending() -> dict[str, Any]:
    """Analyze month-by-month income, expenses, net cash flow, and average monthly spending."""
    return intel.analyze_monthly_spending(_active_transactions())


@tool
def compare_months(month_a: str | None = None, month_b: str | None = None) -> dict[str, Any]:
    """Compare spending and category-level drivers between two months (defaults to latest two months)."""
    return intel.compare_months(_active_transactions(), month_a=month_a, month_b=month_b)


@tool
def analyze_category_spending() -> dict[str, Any]:
    """Break down expenses by category, Essential vs Discretionary classification, share %, and MoM change."""
    settings = db.get_settings(_require_user_id())
    cats = intel.analyze_category_spending(
        _active_transactions(), essential_categories=settings.get("essential_categories")
    )
    return {"categories": cats, "category_count": len(cats)}


@tool
def detect_unusual_transactions() -> dict[str, Any]:
    """Identify statistically unusual high-value transactions with explainable reasons."""
    items = intel.detect_unusual_transactions(_active_transactions())
    return {"unusual_transactions": items, "count": len(items)}


@tool
def detect_possible_duplicates() -> dict[str, Any]:
    """Detect candidate duplicate expenses using date, amount, merchant, description, and reference numbers."""
    items = intel.detect_possible_duplicates(_active_transactions())
    return {"duplicate_candidates": items, "count": len(items)}


@tool
def identify_recurring_payments() -> dict[str, Any]:
    """Identify subscriptions, recurring bills, repeated P2P transfers, and uncertain recurring patterns."""
    items = intel.identify_recurring_payments(_active_transactions())
    return {"recurring_candidates": items, "count": len(items)}


@tool
def calculate_savings_opportunities(savings_goal: float = 2000.0) -> dict[str, Any]:
    """Calculate realistic savings targets based on income, spending trends, category types, and existing budgets."""
    uid = _require_user_id()
    settings = db.get_settings(uid)
    budgets = db.get_table("budgets", uid)
    return intel.calculate_savings_opportunities(
        _active_transactions(),
        savings_goal=savings_goal,
        budgets=budgets,
        essential_categories=settings.get("essential_categories"),
    )


@tool
def create_budget(category: str, monthly_limit: float) -> dict[str, Any]:
    """Create or update a category monthly budget limit in SQLite and record an audit action."""
    uid = _require_user_id()
    limit_val = max(1.0, round(float(monthly_limit), 2))
    budget_id = db.create_budget(category, limit_val, uid)
    action_id = db.add_action(
        "budget", f"Saved monthly budget of ₹{limit_val:,.2f} for {category}", user_id=uid
    )
    return {
        "type": "budget",
        "id": budget_id,
        "action_id": action_id,
        "category": category,
        "monthly_limit": limit_val,
        "status": "saved",
    }


@tool
def create_reminder(title: str, due_date: str, note: str = "") -> dict[str, Any]:
    """Create a financial review reminder in SQLite and record an audit action."""
    uid = _require_user_id()
    reminder_id = db.create_reminder(title, due_date, note, user_id=uid)
    action_id = db.add_action("reminder", title, user_id=uid)
    return {
        "type": "reminder",
        "id": reminder_id,
        "action_id": action_id,
        "title": title,
        "due_date": due_date,
        "status": "saved",
    }


@tool
def verify_saved_action(action_type: str, record_id: int) -> dict[str, Any]:
    """Verify by querying SQLite that a saved budget or reminder record actually exists for the current user."""
    uid = _require_user_id()
    table = "budgets" if action_type == "budget" else "reminders"
    record = db.verify_record_exists(table, int(record_id), uid)
    return {
        "verified": record is not None,
        "action_type": action_type,
        "table": table,
        "record_id": int(record_id),
        "record": record,
    }


ANALYSIS_TOOLS = [
    analyze_monthly_spending,
    compare_months,
    analyze_category_spending,
    detect_unusual_transactions,
    detect_possible_duplicates,
    identify_recurring_payments,
    calculate_savings_opportunities,
]

ACTION_TOOLS = [
    create_budget,
    create_reminder,
    verify_saved_action,
]

TOOL_REGISTRY = {t.name: t for t in [*ANALYSIS_TOOLS, *ACTION_TOOLS]}


def groq_tool_schemas(tools: list[Any]) -> list[dict[str, Any]]:
    """Convert LangChain tools into OpenAI/Groq JSON tool-calling schemas."""
    schemas: list[dict[str, Any]] = []
    for t in tools:
        params = t.args_schema.model_json_schema() if t.args_schema else {"type": "object", "properties": {}}
        params.pop("title", None)
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": params,
                },
            }
        )
    return schemas
