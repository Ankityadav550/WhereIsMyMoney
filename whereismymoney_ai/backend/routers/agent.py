from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from backend import database as db
from backend.agent import approve_agent_run, run_agent
from backend.deps import get_current_user
from backend.schemas import ApproveRunRequest, InvestigationRequest

router = APIRouter(tags=["Agent"])


@router.post("/agent/investigate")
def investigate_agent(
    req: InvestigationRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    try:
        return run_agent(
            req.goal,
            req.monthly_savings_goal,
            db.get_transactions(uid),
            user_id=uid,
            auto_execute=req.auto_execute,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/agent/runs")
def list_agent_runs(
    limit: int = 50,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return db.get_agent_runs(int(current_user["id"]), limit=limit)


@router.get("/agent/runs/{run_id}")
def get_single_agent_run(
    run_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    run = db.get_agent_run(run_id, int(current_user["id"]))
    if not run:
        raise HTTPException(status_code=404, detail=f"Agent run #{run_id} not found.")
    return run


@router.post("/agent/runs/{run_id}/approve")
def approve_run(
    run_id: int,
    req: ApproveRunRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    try:
        return approve_agent_run(
            run_id,
            user_id=int(current_user["id"]),
            decisions=[d.model_dump() for d in req.decisions],
            approve_all=req.approve_all,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
