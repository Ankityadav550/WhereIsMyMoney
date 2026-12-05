from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from backend import database as db
from backend import intelligence as intel

router = APIRouter(tags=["Analytics"])


@router.get("/analysis")
def analysis() -> dict[str, Any]:
    try:
        rows = db.get_transactions()
        budgets = db.get_table("budgets")
        settings = db.get_settings()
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
) -> dict[str, Any]:
    rows = db.get_transactions()
    settings = db.get_settings()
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
) -> dict[str, Any]:
    rows = db.get_transactions()
    filtered, meta = intel.filter_transactions_by_period(
        rows, period=period, start_date=start_date, end_date=end_date
    )
    settings = db.get_settings()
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
def recurring_payments() -> list[dict[str, Any]]:
    return intel.identify_recurring_payments(db.get_transactions())


@router.get("/analytics/duplicates")
def duplicate_candidates() -> list[dict[str, Any]]:
    return intel.detect_possible_duplicates(db.get_transactions())


@router.get("/analytics/anomalies")
def unusual_transactions() -> list[dict[str, Any]]:
    return intel.detect_unusual_transactions(db.get_transactions())


@router.get("/analytics/savings")
def savings_opportunities(savings_goal: float = Query(default=2000.0, ge=0)) -> dict[str, Any]:
    rows = db.get_transactions()
    budgets = db.get_table("budgets")
    settings = db.get_settings()
    return intel.calculate_savings_opportunities(
        rows,
        savings_goal=savings_goal,
        budgets=budgets,
        essential_categories=settings.get("essential_categories"),
    )
