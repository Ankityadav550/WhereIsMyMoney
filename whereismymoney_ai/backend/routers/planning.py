from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from backend import config, database as db
from backend.schemas import (
    BudgetCreate,
    ReminderCreate,
    ReminderStatusUpdate,
    SavingsGoalCreate,
    SavingsGoalUpdate,
    SettingsUpdate,
)

router = APIRouter(tags=["Planning"])


@router.get("/budgets")
def budgets() -> list[dict[str, Any]]:
    return db.get_table("budgets")


@router.post("/budgets")
def budget(req: BudgetCreate) -> dict[str, Any]:
    i = db.create_budget(req.category, req.monthly_limit)
    db.add_action("budget", f"Manually saved budget of ₹{req.monthly_limit:,.2f} for {req.category}")
    return {"id": i, "status": "saved"}


@router.delete("/budgets/{budget_id}")
def remove_budget(budget_id: int) -> dict[str, Any]:
    if not db.delete_budget(budget_id):
        raise HTTPException(status_code=404, detail=f"Budget #{budget_id} not found.")
    return {"id": budget_id, "status": "deleted"}


@router.get("/reminders")
def reminders() -> list[dict[str, Any]]:
    return db.get_table("reminders")


@router.post("/reminders")
def reminder(req: ReminderCreate) -> dict[str, Any]:
    i = db.create_reminder(req.title, req.due_date, req.note)
    db.add_action("reminder", req.title)
    return {"id": i, "status": "saved"}


@router.patch("/reminders/{reminder_id}")
def patch_reminder(reminder_id: int, req: ReminderStatusUpdate) -> dict[str, Any]:
    if not db.update_reminder_status(reminder_id, req.status):
        raise HTTPException(status_code=404, detail=f"Reminder #{reminder_id} not found.")
    return {"id": reminder_id, "status": req.status}


@router.delete("/reminders/{reminder_id}")
def remove_reminder(reminder_id: int) -> dict[str, Any]:
    if not db.delete_reminder(reminder_id):
        raise HTTPException(status_code=404, detail=f"Reminder #{reminder_id} not found.")
    return {"id": reminder_id, "status": "deleted"}


@router.get("/goals")
def list_goals() -> list[dict[str, Any]]:
    return db.get_table("savings_goals")


@router.post("/goals")
def create_goal(req: SavingsGoalCreate) -> dict[str, Any]:
    gid = db.create_savings_goal(
        req.name,
        req.target_amount,
        req.current_saved,
        req.monthly_target,
        req.target_date,
    )
    db.add_action("goal", f"Created savings goal '{req.name}' (target ₹{req.target_amount:,.2f})")
    return {"id": gid, "status": "saved"}


@router.patch("/goals/{goal_id}")
def patch_goal(goal_id: int, req: SavingsGoalUpdate) -> dict[str, Any]:
    ok = db.update_savings_goal(
        goal_id,
        current_saved=req.current_saved,
        monthly_target=req.monthly_target,
        target_amount=req.target_amount,
        status=req.status,
    )
    if not ok:
        raise HTTPException(status_code=404, detail=f"Savings goal #{goal_id} not found.")
    return {"id": goal_id, "status": "updated"}


@router.delete("/goals/{goal_id}")
def remove_goal(goal_id: int) -> dict[str, Any]:
    if not db.delete_savings_goal(goal_id):
        raise HTTPException(status_code=404, detail=f"Savings goal #{goal_id} not found.")
    return {"id": goal_id, "status": "deleted"}


@router.get("/actions")
def actions() -> list[dict[str, Any]]:
    return db.get_table("actions")


@router.get("/settings")
def get_app_settings() -> dict[str, Any]:
    s = db.get_settings()
    s["groq_configured"] = config.has_groq_api_key()
    s["groq_model"] = config.get_groq_model()
    return s


@router.put("/settings")
def put_app_settings(req: SettingsUpdate) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    if req.default_savings_goal is not None:
        updates["default_savings_goal"] = req.default_savings_goal
    if req.import_mode is not None:
        updates["import_mode"] = req.import_mode
    if req.essential_categories is not None:
        updates["essential_categories"] = req.essential_categories
    if req.extra:
        updates.update(req.extra)
    s = db.update_settings(updates)
    s["groq_configured"] = config.has_groq_api_key()
    s["groq_model"] = config.get_groq_model()
    return s
