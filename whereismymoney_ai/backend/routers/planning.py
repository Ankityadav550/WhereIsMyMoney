from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from backend import config, database as db
from backend.deps import get_current_user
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
def budgets(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_table("budgets", int(current_user["id"]))


@router.post("/budgets")
def budget(
    req: BudgetCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    i = db.create_budget(req.category, req.monthly_limit, uid)
    db.add_action(
        "budget",
        f"Manually saved budget of ₹{req.monthly_limit:,.2f} for {req.category}",
        user_id=uid,
    )
    return {"id": i, "status": "saved"}


@router.delete("/budgets/{budget_id}")
def remove_budget(
    budget_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not db.delete_budget(budget_id, int(current_user["id"])):
        raise HTTPException(status_code=404, detail=f"Budget #{budget_id} not found.")
    return {"id": budget_id, "status": "deleted"}


@router.get("/reminders")
def reminders(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_table("reminders", int(current_user["id"]))


@router.post("/reminders")
def reminder(
    req: ReminderCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    i = db.create_reminder(req.title, req.due_date, req.note, user_id=uid)
    db.add_action("reminder", req.title, user_id=uid)
    return {"id": i, "status": "saved"}


@router.patch("/reminders/{reminder_id}")
def patch_reminder(
    reminder_id: int,
    req: ReminderStatusUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not db.update_reminder_status(reminder_id, req.status, int(current_user["id"])):
        raise HTTPException(status_code=404, detail=f"Reminder #{reminder_id} not found.")
    return {"id": reminder_id, "status": req.status}


@router.delete("/reminders/{reminder_id}")
def remove_reminder(
    reminder_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not db.delete_reminder(reminder_id, int(current_user["id"])):
        raise HTTPException(status_code=404, detail=f"Reminder #{reminder_id} not found.")
    return {"id": reminder_id, "status": "deleted"}


@router.get("/goals")
def list_goals(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_table("savings_goals", int(current_user["id"]))


@router.post("/goals")
def create_goal(
    req: SavingsGoalCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    gid = db.create_savings_goal(
        req.name,
        req.target_amount,
        req.current_saved,
        req.monthly_target,
        req.target_date,
        user_id=uid,
    )
    db.add_action(
        "goal",
        f"Created savings goal '{req.name}' (target ₹{req.target_amount:,.2f})",
        user_id=uid,
    )
    return {"id": gid, "status": "saved"}


@router.patch("/goals/{goal_id}")
def patch_goal(
    goal_id: int,
    req: SavingsGoalUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    ok = db.update_savings_goal(
        goal_id,
        int(current_user["id"]),
        current_saved=req.current_saved,
        monthly_target=req.monthly_target,
        target_amount=req.target_amount,
        status=req.status,
    )
    if not ok:
        raise HTTPException(status_code=404, detail=f"Savings goal #{goal_id} not found.")
    return {"id": goal_id, "status": "updated"}


@router.delete("/goals/{goal_id}")
def remove_goal(
    goal_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not db.delete_savings_goal(goal_id, int(current_user["id"])):
        raise HTTPException(status_code=404, detail=f"Savings goal #{goal_id} not found.")
    return {"id": goal_id, "status": "deleted"}


@router.get("/actions")
def actions(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_table("actions", int(current_user["id"]))


@router.get("/settings")
def get_app_settings(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    s = db.get_settings(int(current_user["id"]))
    s["groq_configured"] = config.has_groq_api_key()
    s["groq_model"] = config.get_groq_model()
    return s


@router.put("/settings")
def put_app_settings(
    req: SettingsUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    updates: dict[str, Any] = {}
    if req.default_savings_goal is not None:
        updates["default_savings_goal"] = req.default_savings_goal
    if req.import_mode is not None:
        updates["import_mode"] = req.import_mode
    if req.essential_categories is not None:
        updates["essential_categories"] = req.essential_categories
    if req.currency_symbol is not None:
        updates["currency_symbol"] = req.currency_symbol
    if req.extra:
        updates.update(req.extra)
    try:
        s = db.update_settings(updates, uid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    s["groq_configured"] = config.has_groq_api_key()
    s["groq_model"] = config.get_groq_model()
    return s
