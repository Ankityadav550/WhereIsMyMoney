from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
import requests
import streamlit as st

load_dotenv()
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


class ApiError(RuntimeError):
    """Raised when the backend API returns an error or is unreachable."""

    def __init__(self, message: str, payload: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.payload = payload or {}


def clear_api_cache() -> None:
    """Clear cached GET responses after mutating operations."""
    st.cache_data.clear()


def _request(method: str, path: str, **kwargs: Any) -> Any:
    timeout = kwargs.pop("timeout", 30)
    try:
        resp = requests.request(method, f"{API_URL}{path}", timeout=timeout, **kwargs)
    except requests.RequestException as exc:
        raise ApiError(
            f"Backend API unavailable at {API_URL}. Start it with: uvicorn backend.main:app --reload. ({exc})"
        ) from exc

    if not resp.ok:
        if "application/json" in resp.headers.get("content-type", ""):
            payload = resp.json()
            detail = payload.get("detail") or f"Request failed ({resp.status_code})"
            raise ApiError(str(detail), payload=payload)
        raise ApiError(resp.text or f"Request failed ({resp.status_code})")

    return resp.json()


@st.cache_data(ttl=30, show_spinner=False)
def get_health() -> dict[str, Any]:
    return _request("GET", "/health", timeout=10)


@st.cache_data(ttl=30, show_spinner=False)
def get_transactions() -> list[dict[str, Any]]:
    return _request("GET", "/transactions")


@st.cache_data(ttl=30, show_spinner=False)
def get_overview(period: str = "all", start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    params: dict[str, str] = {"period": period}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return _request("GET", "/analytics/overview", params=params)


@st.cache_data(ttl=30, show_spinner=False)
def get_spending_intelligence(period: str = "all", start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    params: dict[str, str] = {"period": period}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    return _request("GET", "/analytics/spending", params=params)


@st.cache_data(ttl=30, show_spinner=False)
def get_recurring() -> list[dict[str, Any]]:
    return _request("GET", "/analytics/recurring")


@st.cache_data(ttl=30, show_spinner=False)
def get_savings_opportunities(savings_goal: float) -> dict[str, Any]:
    return _request("GET", "/analytics/savings", params={"savings_goal": savings_goal})


@st.cache_data(ttl=30, show_spinner=False)
def get_budgets() -> list[dict[str, Any]]:
    return _request("GET", "/budgets")


@st.cache_data(ttl=30, show_spinner=False)
def get_reminders() -> list[dict[str, Any]]:
    return _request("GET", "/reminders")


@st.cache_data(ttl=30, show_spinner=False)
def get_goals() -> list[dict[str, Any]]:
    return _request("GET", "/goals")


@st.cache_data(ttl=30, show_spinner=False)
def get_actions() -> list[dict[str, Any]]:
    return _request("GET", "/actions")


@st.cache_data(ttl=30, show_spinner=False)
def get_import_history() -> list[dict[str, Any]]:
    return _request("GET", "/transactions/imports")


@st.cache_data(ttl=15, show_spinner=False)
def get_agent_runs(limit: int = 50) -> list[dict[str, Any]]:
    return _request("GET", "/agent/runs", params={"limit": limit})


@st.cache_data(ttl=30, show_spinner=False)
def get_settings() -> dict[str, Any]:
    return _request("GET", "/settings")


def inspect_statement(filename: str, raw: bytes, sheet_name: str | None = None) -> dict[str, Any]:
    data = {"sheet_name": sheet_name} if sheet_name else {}
    return _request(
        "POST",
        "/transactions/inspect",
        files={"file": (filename, raw)},
        data=data,
        timeout=60,
    )


def upload_statement(
    filename: str,
    raw: bytes,
    *,
    mapping: dict[str, str] | None = None,
    sheet_name: str | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    data: dict[str, str] = {}
    if mapping:
        data["mapping"] = json.dumps(mapping)
    if sheet_name:
        data["sheet_name"] = sheet_name
    if mode:
        data["mode"] = mode
    res = _request(
        "POST",
        "/transactions/upload",
        files={"file": (filename, raw)},
        data=data,
        timeout=60,
    )
    clear_api_cache()
    return res


def update_transaction_category(tx_id: int, category: str) -> dict[str, Any]:
    res = _request("PATCH", f"/transactions/{tx_id}/category", json={"category": category})
    clear_api_cache()
    return res


def run_investigator(goal: str, monthly_savings_goal: float, *, auto_execute: bool = False) -> dict[str, Any]:
    res = _request(
        "POST",
        "/agent/investigate",
        json={
            "goal": goal,
            "monthly_savings_goal": monthly_savings_goal,
            "auto_execute": auto_execute,
        },
        timeout=120,
    )
    clear_api_cache()
    return res


def approve_run(run_id: int, decisions: list[dict[str, Any]], *, approve_all: bool = False) -> dict[str, Any]:
    res = _request(
        "POST",
        f"/agent/runs/{run_id}/approve",
        json={"decisions": decisions, "approve_all": approve_all},
        timeout=60,
    )
    clear_api_cache()
    return res


def save_budget(category: str, monthly_limit: float) -> dict[str, Any]:
    res = _request("POST", "/budgets", json={"category": category, "monthly_limit": monthly_limit})
    clear_api_cache()
    return res


def remove_budget(budget_id: int) -> dict[str, Any]:
    res = _request("DELETE", f"/budgets/{budget_id}")
    clear_api_cache()
    return res


def save_reminder(title: str, due_date: str, note: str = "") -> dict[str, Any]:
    res = _request("POST", "/reminders", json={"title": title, "due_date": due_date, "note": note})
    clear_api_cache()
    return res


def set_reminder_status(reminder_id: int, status: str) -> dict[str, Any]:
    res = _request("PATCH", f"/reminders/{reminder_id}", json={"status": status})
    clear_api_cache()
    return res


def create_goal(
    name: str,
    target_amount: float,
    current_saved: float = 0.0,
    monthly_target: float = 0.0,
    target_date: str = "",
) -> dict[str, Any]:
    res = _request(
        "POST",
        "/goals",
        json={
            "name": name,
            "target_amount": target_amount,
            "current_saved": current_saved,
            "monthly_target": monthly_target,
            "target_date": target_date,
        },
    )
    clear_api_cache()
    return res


def update_goal(goal_id: int, **updates: Any) -> dict[str, Any]:
    res = _request("PATCH", f"/goals/{goal_id}", json=updates)
    clear_api_cache()
    return res


def delete_goal(goal_id: int) -> dict[str, Any]:
    res = _request("DELETE", f"/goals/{goal_id}")
    clear_api_cache()
    return res


def update_settings(**updates: Any) -> dict[str, Any]:
    res = _request("PUT", "/settings", json=updates)
    clear_api_cache()
    return res
