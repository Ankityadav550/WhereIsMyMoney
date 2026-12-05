from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from backend import database as db
from backend.agent import approve_agent_run, run_agent
from backend.schemas import ApproveRunRequest, InvestigationRequest

router = APIRouter(tags=["Agent"])


@router.post("/agent/investigate")
def investigate_agent(req: InvestigationRequest) -> dict[str, Any]:
    try:
        return run_agent(
            req.goal,
            req.monthly_savings_goal,
            db.get_transactions(),
            auto_execute=req.auto_execute,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/agent/runs")
def list_agent_runs(limit: int = 50) -> list[dict[str, Any]]:
    return db.get_agent_runs(limit=limit)


@router.get("/agent/runs/{run_id}")
def get_single_agent_run(run_id: int) -> dict[str, Any]:
    run = db.get_agent_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Agent run #{run_id} not found.")
    return run


@router.post("/agent/runs/{run_id}/approve")
def approve_run(run_id: int, req: ApproveRunRequest) -> dict[str, Any]:
    try:
        return approve_agent_run(
            run_id,
            decisions=[d.model_dump() for d in req.decisions],
            approve_all=req.approve_all,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
