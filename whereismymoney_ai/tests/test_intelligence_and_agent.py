from __future__ import annotations

from fastapi.testclient import TestClient

from backend import agent, database as db, intelligence as intel, security
from backend.main import app


def _sample_multi_month_rows():
    return [
        # Month 1 (Jan 2025)
        {"date": "2025-01-01", "description": "Monthly Salary", "merchant": "Salary", "amount": 50000.0, "direction": "income", "category": "Income", "reference_number": "SAL01"},
        {"date": "2025-01-05", "description": "Netflix Subscription", "merchant": "Netflix", "amount": 649.0, "direction": "expense", "category": "Entertainment", "reference_number": "NF01"},
        {"date": "2025-01-10", "description": "Airtel WiFi Bill", "merchant": "Airtel", "amount": 999.0, "direction": "expense", "category": "Bills & Utilities", "reference_number": "AIR01"},
        {"date": "2025-01-14", "description": "Swiggy Food Order", "merchant": "Swiggy", "amount": 400.0, "direction": "expense", "category": "Food & Dining", "reference_number": "SW01"},
        {"date": "2025-01-18", "description": "UPI Paid to Rahul", "merchant": "Rahul", "amount": 500.0, "direction": "expense", "category": "Other", "reference_number": "P2P01"},
        # Month 2 (Feb 2025)
        {"date": "2025-02-01", "description": "Monthly Salary", "merchant": "Salary", "amount": 50000.0, "direction": "income", "category": "Income", "reference_number": "SAL02"},
        {"date": "2025-02-05", "description": "Netflix Subscription", "merchant": "Netflix", "amount": 649.0, "direction": "expense", "category": "Entertainment", "reference_number": "NF02"},
        {"date": "2025-02-10", "description": "Airtel WiFi Bill", "merchant": "Airtel", "amount": 999.0, "direction": "expense", "category": "Bills & Utilities", "reference_number": "AIR02"},
        {"date": "2025-02-14", "description": "Swiggy Food Order", "merchant": "Swiggy", "amount": 420.0, "direction": "expense", "category": "Food & Dining", "reference_number": "SW02"},
        {"date": "2025-02-20", "description": "UPI Paid to Rahul", "merchant": "Rahul", "amount": 1200.0, "direction": "expense", "category": "Other", "reference_number": "P2P02"},
        # Month 3 (Mar 2025) - spike in Shopping + duplicate
        {"date": "2025-03-01", "description": "Monthly Salary", "merchant": "Salary", "amount": 50000.0, "direction": "income", "category": "Income", "reference_number": "SAL03"},
        {"date": "2025-03-05", "description": "Netflix Subscription", "merchant": "Netflix", "amount": 649.0, "direction": "expense", "category": "Entertainment", "reference_number": "NF03"},
        {"date": "2025-03-10", "description": "Airtel WiFi Bill", "merchant": "Airtel", "amount": 999.0, "direction": "expense", "category": "Bills & Utilities", "reference_number": "AIR03"},
        {"date": "2025-03-12", "description": "Amazon Electronics Purchase", "merchant": "Amazon", "amount": 18500.0, "direction": "expense", "category": "Shopping", "reference_number": "AMZ99"},
        {"date": "2025-03-15", "description": "Swiggy Food Order", "merchant": "Swiggy", "amount": 450.0, "direction": "expense", "category": "Food & Dining", "reference_number": "SW03"},
        {"date": "2025-03-22", "description": "Cafe Coffee Order Ref 1234567890", "merchant": "Cafe Coffee", "amount": 750.0, "direction": "expense", "category": "Food & Dining", "reference_number": "1234567890"},
        {"date": "2025-03-22", "description": "Cafe Coffee Order Ref 1234567890", "merchant": "Cafe Coffee", "amount": 750.0, "direction": "expense", "category": "Food & Dining", "reference_number": "1234567890"},
    ]


def test_monthly_comparison_and_category_analysis():
    rows = _sample_multi_month_rows()
    comp = intel.compare_months(rows)
    assert comp["comparable"] is True
    assert comp["previous_month"] == "2025-02"
    assert comp["current_month"] == "2025-03"
    assert comp["expense_delta"] > 0
    assert comp["top_increases"][0]["category"] == "Shopping"

    cats = intel.analyze_category_spending(rows)
    by_cat = {c["category"]: c for c in cats}
    assert by_cat["Bills & Utilities"]["category_type"] == "Essential"
    assert by_cat["Shopping"]["category_type"] == "Discretionary"


def test_recurring_classification_distinguishes_sub_bill_p2p():
    rows = _sample_multi_month_rows()
    rec = intel.identify_recurring_payments(rows)
    by_merchant = {r["merchant"]: r for r in rec}
    assert by_merchant["Netflix"]["classification"] == "Likely Subscription"
    assert by_merchant["Netflix"]["cadence"] == "Monthly"
    assert by_merchant["Netflix"]["confidence_score"] >= 0.8

    assert by_merchant["Airtel"]["classification"] == "Recurring Bill"
    assert by_merchant["Rahul"]["classification"] == "Repeated P2P Transfer"


def test_duplicate_detection_with_reference_and_no_fraud_claim():
    rows = _sample_multi_month_rows()
    dups = intel.detect_possible_duplicates(rows)
    assert len(dups) == 1
    assert dups[0]["merchant"] == "Cafe Coffee"
    assert dups[0]["confidence_score"] >= 0.95
    assert "fraud" not in dups[0]["match_basis"].lower()
    assert "not proof of fraud" in dups[0]["note"].lower()


def test_unusual_transaction_detection_explains_reason():
    rows = _sample_multi_month_rows()
    anoms = intel.detect_unusual_transactions(rows)
    assert len(anoms) >= 1
    assert anoms[0]["merchant"] == "Amazon"
    assert anoms[0]["amount"] == 18500.0
    assert "above overall mean" in anoms[0]["reason"]


def test_savings_calculations_respect_essentials_and_budgets():
    rows = _sample_multi_month_rows()
    sav = intel.calculate_savings_opportunities(
        rows,
        savings_goal=3000.0,
        budgets=[{"category": "Entertainment", "monthly_limit": 700.0}],
    )
    assert sav["calculated_baseline"]["avg_monthly_income"] == 50000.0
    assert len(sav["savings_suggestions"]) >= 1
    assert sav["savings_suggestions"][0]["category_type"] == "Discretionary"


def test_agent_goal_aware_tool_selection(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    dup_tools = [t["name"] for t in agent.select_tools_for_goal("Check for duplicate charges", 2000)]
    assert "detect_possible_duplicates" in dup_tools
    assert "identify_recurring_payments" not in dup_tools

    inc_tools = [t["name"] for t in agent.select_tools_for_goal("Why did spending increase this month?", 2000)]
    assert "compare_months" in inc_tools
    assert "detect_unusual_transactions" in inc_tools
    assert "detect_possible_duplicates" not in inc_tools


def test_agent_human_in_the_loop_approval_and_verification(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "hitl.db"))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    db.init_db()
    user = db.create_user("HITL Tester", "hitl@example.com", security.hash_password("StrongPass@123"))
    uid = user["id"]
    rows = _sample_multi_month_rows()
    db.replace_transactions(rows, uid)

    paused = agent.run_agent(
        "Investigate why my spending increased this month and help me save ₹3,000.",
        3000.0,
        rows,
        user_id=uid,
        auto_execute=False,
    )
    assert paused["status"] == "awaiting_approval"
    assert len(paused["planned_actions"]) >= 1
    assert paused["execution"] == []
    assert db.get_table("budgets", uid) == []

    # Approve first planned action (budget) with custom override amount
    first_act = paused["planned_actions"][0]
    decisions = [{"action_index": first_act["action_index"], "approved": True, "override_amount": 4500.0}]
    completed = agent.approve_agent_run(paused["run_id"], user_id=uid, decisions=decisions)
    assert completed["status"] == "completed"
    assert completed["verification"]["success"] is True
    assert completed["verification"]["verified_count"] == 1

    saved_budgets = db.get_table("budgets", uid)
    if first_act["type"] == "budget":
        assert len(saved_budgets) == 1
        assert saved_budgets[0]["monthly_limit"] == 4500.0

    persisted_run = db.get_agent_run(paused["run_id"], uid)
    assert persisted_run is not None
    assert persisted_run["status"] == "completed"
    assert len(persisted_run["tool_trace"]) >= 3


def test_append_mode_duplicate_import_prevention_and_goals_api(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "app.db"))
    db.init_db()
    rows = _sample_multi_month_rows()[:5]
    csv_bytes = (
        "Date,Description,Amount,Type,Category\n"
        + "\n".join(
            f"{r['date']},{r['description']},{r['amount']},{'credit' if r['direction'] == 'income' else 'debit'},{r['category']}"
            for r in rows
        )
    ).encode("utf-8")

    client = TestClient(app)
    reg = client.post(
        "/auth/register",
        json={
            "full_name": "Goals Tester",
            "email": "goals@example.com",
            "password": "StrongPass@123",
            "confirm_password": "StrongPass@123",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    r1 = client.post(
        "/transactions/upload",
        files={"file": ("jan.csv", csv_bytes, "text/csv")},
        data={"mode": "replace"},
        headers=headers,
    )
    assert r1.status_code == 200
    assert r1.json()["imported_count"] == 5

    # Append same CSV again -> should skip all 5 as duplicates
    r2 = client.post(
        "/transactions/upload",
        files={"file": ("jan.csv", csv_bytes, "text/csv")},
        data={"mode": "append"},
        headers=headers,
    )
    assert r2.status_code == 200
    assert r2.json()["imported_count"] == 0
    assert r2.json()["duplicate_skipped"] == 5
    assert len(client.get("/transactions", headers=headers).json()) == 5

    # Overview, Goals, Budgets, Settings endpoints
    ov = client.get("/analytics/overview", params={"period": "this_month"}, headers=headers)
    assert ov.status_code == 200
    assert ov.json()["transaction_count"] == 5

    g = client.post(
        "/goals",
        json={"name": "Emergency Fund", "target_amount": 30000, "current_saved": 5000, "monthly_target": 3000},
        headers=headers,
    )
    assert g.status_code == 200
    gid = g.json()["id"]
    assert client.patch(f"/goals/{gid}", json={"current_saved": 10000}, headers=headers).status_code == 200
    goals = client.get("/goals", headers=headers).json()
    assert goals[0]["current_saved"] == 10000.0
    assert client.delete(f"/goals/{gid}", headers=headers).status_code == 200

    assert client.put("/settings", json={"default_savings_goal": 4000}, headers=headers).status_code == 200
    assert client.get("/settings", headers=headers).json()["default_savings_goal"] == 4000.0


def test_extract_goal_amount_multiple_numbers_and_currencies():
    assert agent._extract_goal_amount("Help me save ₹3,000", 2000.0) == 3000.0
    assert agent._extract_goal_amount("Investigate last 3 months and help me save ₹3,000.", 2000.0) == 3000.0
    assert agent._extract_goal_amount("Cut 15% over 6 months to save Rs. 4,500.75", 2000.0) == 4500.75
    assert agent._extract_goal_amount("Reduce spending by 1,250 INR across 2 weeks", 2000.0) == 1250.0
    assert agent._extract_goal_amount("Save 2500 over 3 months", 2000.0) == 2500.0
    assert agent._extract_goal_amount("Analyze my last 3 months and 2 weeks of spending", 2000.0) == 2000.0


def test_recurring_annual_estimates_across_cadences():
    rows = [
        # Weekly (7d): ₹200 * 52 = ₹10,400
        {"date": "2025-01-01", "description": "Weekly Gym Class", "merchant": "GymPass", "amount": 200.0, "direction": "expense", "category": "Health"},
        {"date": "2025-01-08", "description": "Weekly Gym Class", "merchant": "GymPass", "amount": 200.0, "direction": "expense", "category": "Health"},
        # Biweekly (14d): ₹500 * 26 = ₹13,000
        {"date": "2025-01-01", "description": "Biweekly Box", "merchant": "MealBox", "amount": 500.0, "direction": "expense", "category": "Food & Dining"},
        {"date": "2025-01-15", "description": "Biweekly Box", "merchant": "MealBox", "amount": 500.0, "direction": "expense", "category": "Food & Dining"},
        # Quarterly (90d): ₹1,500 * 4 = ₹6,000
        {"date": "2025-01-01", "description": "Quarterly App Plan", "merchant": "CloudPro", "amount": 1500.0, "direction": "expense", "category": "Entertainment"},
        {"date": "2025-04-01", "description": "Quarterly App Plan", "merchant": "CloudPro", "amount": 1500.0, "direction": "expense", "category": "Entertainment"},
        # Annual (365d): ₹2,400 * 1 = ₹2,400
        {"date": "2024-01-10", "description": "Annual Prime Membership", "merchant": "PrimeAnnual", "amount": 2400.0, "direction": "expense", "category": "Entertainment"},
        {"date": "2025-01-09", "description": "Annual Prime Membership", "merchant": "PrimeAnnual", "amount": 2400.0, "direction": "expense", "category": "Entertainment"},
    ]
    rec = {r["merchant"]: r for r in intel.identify_recurring_payments(rows)}
    assert rec["GymPass"]["cadence"] == "Weekly"
    assert rec["GymPass"]["annualized_amount"] == 10400.0
    assert rec["MealBox"]["cadence"] == "Biweekly"
    assert rec["MealBox"]["annualized_amount"] == 13000.0
    assert rec["CloudPro"]["cadence"] == "Quarterly"
    assert rec["CloudPro"]["annualized_amount"] == 6000.0
    assert rec["PrimeAnnual"]["cadence"] == "Annual"
    assert rec["PrimeAnnual"]["annualized_amount"] == 2400.0


def test_zero_baseline_mom_income_only_months_and_small_savings_goal():
    # Month 1 has income ONLY (0 expenses); Month 2 has income + ₹2,000 Shopping
    rows = [
        {"date": "2025-01-05", "description": "Monthly Salary", "merchant": "Salary", "amount": 50000.0, "direction": "income", "category": "Income"},
        {"date": "2025-02-05", "description": "Monthly Salary", "merchant": "Salary", "amount": 50000.0, "direction": "income", "category": "Income"},
        {"date": "2025-02-12", "description": "🛍 Shopping Mall", "merchant": "Mall", "amount": 2000.0, "direction": "expense", "category": "🛍 Shopping"},
    ]
    comp = intel.compare_months(rows)
    assert comp["comparable"] is True
    assert comp["previous_expense"] == 0.0
    assert comp["current_expense"] == 2000.0
    # Zero-baseline overall MoM must match category_deltas (+100.0%)
    assert comp["expense_delta_pct"] == 100.0
    assert comp["category_deltas"][0]["delta_pct"] == 100.0

    # Income-only month (2 months total) -> category monthly average is 2000 / 2 = 1000.0
    cats = intel.analyze_category_spending(rows)
    assert len(cats) == 1
    assert cats[0]["category"] == "Shopping"
    assert cats[0]["monthly_average"] == 1000.0
    assert cats[0]["mom_change_pct"] == 100.0

    # Small savings goal (< ₹50) must still allocate cleanly
    small_sav = intel.calculate_savings_opportunities(rows, savings_goal=30.0)
    assert small_sav["unallocated_savings_goal"] == 0.0
    assert len(small_sav["savings_suggestions"]) == 1
    assert small_sav["savings_suggestions"][0]["monthly_reduction_target"] == 30.0


def test_groq_config_default_and_transparent_failure_reporting(tmp_path, monkeypatch):
    from backend import config

    monkeypatch.delenv("GROQ_MODEL", raising=False)
    assert config.get_groq_model() == "openai/gpt-oss-120b"

    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "groq_err.db"))
    monkeypatch.setenv("GROQ_API_KEY", "gsk_fake_test_key")
    db.init_db()
    user = db.create_user("Groq Tester", "groqtest@example.com", security.hash_password("StrongPass@123"))
    rows = _sample_multi_month_rows()
    db.replace_transactions(rows, user["id"])

    class _BoomClient:
        def __init__(self, *args, **kwargs):
            self.chat = self
            self.completions = self

        def create(self, *args, **kwargs):
            raise RuntimeError("Simulated Groq API outage")

    import groq

    monkeypatch.setattr(groq, "Groq", _BoomClient)
    out = agent.run_agent(
        "Check for duplicates",
        2000.0,
        rows,
        user_id=user["id"],
        auto_execute=False,
    )
    assert out["mode"] == "deterministic"
    stages = {e["stage"] for e in out["errors"]}
    assert "tool_selection" in stages
    assert "explanation_synthesis" in stages
