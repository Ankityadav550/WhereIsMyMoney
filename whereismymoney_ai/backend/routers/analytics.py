from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from backend import database as db
from backend import intelligence as intel
from backend.deps import get_current_user

router = APIRouter(tags=["Analytics"])


@router.get("/analysis")
def analysis(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    uid = int(current_user["id"])
    try:
        rows = db.get_transactions(uid)
        budgets = db.get_table("budgets", uid)
        settings = db.get_settings(uid)
        return intel.investigate(
            rows,
            savings_goal=float(settings.get("default_savings_goal", 2000)),
            budgets=budgets,
            essential_categories=settings.get("essential_categories"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/analytics/overview")
def overview(
    period: str = Query(default="all"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    rows = db.get_transactions(uid)
    settings = db.get_settings(uid)
    return intel.compute_overview_metrics(
        rows,
        period=period,
        start_date=start_date,
        end_date=end_date,
        essential_categories=settings.get("essential_categories"),
    )


@router.get("/analytics/spending")
def spending_intelligence(
    period: str = Query(default="all"),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    rows = db.get_transactions(uid)
    filtered, meta = intel.filter_transactions_by_period(
        rows, period=period, start_date=start_date, end_date=end_date
    )
    settings = db.get_settings(uid)
    return {
        "period_meta": meta,
        "monthly": intel.analyze_monthly_spending(filtered),
        "month_comparison": intel.compare_months(filtered),
        "categories": intel.analyze_category_spending(
            filtered, essential_categories=settings.get("essential_categories")
        ),
        "unusual_transactions": intel.detect_unusual_transactions(filtered),
        "duplicate_candidates": intel.detect_possible_duplicates(filtered),
    }


@router.get("/analytics/recurring")
def recurring_payments(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return intel.identify_recurring_payments(db.get_transactions(int(current_user["id"])))


@router.get("/analytics/duplicates")
def duplicate_candidates(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return intel.detect_possible_duplicates(db.get_transactions(int(current_user["id"])))


@router.get("/analytics/anomalies")
def unusual_transactions(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return intel.detect_unusual_transactions(db.get_transactions(int(current_user["id"])))


@router.get("/analytics/savings")
def savings_opportunities(
    savings_goal: float = Query(default=2000.0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    uid = int(current_user["id"])
    rows = db.get_transactions(uid)
    budgets = db.get_table("budgets", uid)
    settings = db.get_settings(uid)
    return intel.calculate_savings_opportunities(
        rows,
        savings_goal=savings_goal,
        budgets=budgets,
        essential_categories=settings.get("essential_categories"),
    )
