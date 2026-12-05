from __future__ import annotations

from datetime import timedelta
import sqlite3

from fastapi.testclient import TestClient
import pytest

from backend import database as db, security
from backend.main import app


def _register(client: TestClient, full_name: str, email: str, password: str = "StrongPass@123"):
    return client.post(
        "/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def test_password_hashing_and_strength_validation():
    hashed = security.hash_password("StrongPass@123")
    assert hashed != "StrongPass@123"
    assert hashed.startswith("$argon2")
    assert security.verify_password("StrongPass@123", hashed) is True
    assert security.verify_password("WrongPass@123", hashed) is False

    with pytest.raises(ValueError):
        security.validate_password_strength("weak")
    with pytest.raises(ValueError):
        security.validate_password_strength("nouppercase1!")


def test_registration_login_duplicate_and_wrong_password(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "auth.db"))
    db.init_db()
    client = TestClient(app)

    r1 = _register(client, "Alice Verma", "Alice@Example.com")
    assert r1.status_code == 201
    body = r1.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["access_token"]
    assert "wimm_refresh_token" in client.cookies

    # Duplicate email (case-insensitive)
    r_dup = _register(client, "Alice Clone", "alice@example.com")
    assert r_dup.status_code == 409

    # Wrong password
    r_bad = client.post("/auth/login", json={"email": "alice@example.com", "password": "WrongPassword@1"})
    assert r_bad.status_code == 401

    # Valid login
    r_ok = client.post("/auth/login", json={"email": "alice@example.com", "password": "StrongPass@123"})
    assert r_ok.status_code == 200
    assert r_ok.json()["access_token"]


def test_token_validation_expiry_refresh_csrf_and_logout(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "tokens.db"))
    db.init_db()
    client = TestClient(app)

    reg = _register(client, "Bob Rao", "bob@example.com")
    assert reg.status_code == 201
    data = reg.json()
    uid = data["user"]["id"]
    csrf = data["csrf_token"]

    # Invalid token rejected
    assert client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    # Expired token rejected
    expired_tok = security.create_access_token(
        uid, "bob@example.com", expires_delta=timedelta(seconds=-10)
    )
    r_exp = client.get("/auth/me", headers={"Authorization": f"Bearer {expired_tok}"})
    assert r_exp.status_code == 401
    assert "expired" in r_exp.json()["detail"].lower()

    # Refresh without CSRF rejected (403)
    assert client.post("/auth/refresh").status_code == 403

    # Refresh with valid CSRF rotates token and returns fresh access token
    r_ref = client.post("/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert r_ref.status_code == 200
    new_access = r_ref.json()["access_token"]
    new_csrf = r_ref.json()["csrf_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 200

    # Logout revokes refresh session
    r_out = client.post("/auth/logout", headers={"X-CSRF-Token": new_csrf})
    assert r_out.status_code == 200
    assert client.post("/auth/refresh", headers={"X-CSRF-Token": new_csrf}).status_code == 401


def test_forgot_and_reset_password_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "reset.db"))
    monkeypatch.setenv("ENVIRONMENT", "development")
    db.init_db()
    client = TestClient(app)

    _register(client, "Cara Sen", "cara@example.com", "OldPass@123")

    fg = client.post("/auth/forgot-password", json={"email": "cara@example.com"})
    assert fg.status_code == 200
    fg_data = fg.json()
    assert fg_data["email_sent"] is False
    assert fg_data["email_configured"] is False
    assert fg_data.get("dev_reset_token")

    # Production mode must NOT leak dev_reset_token
    monkeypatch.setenv("ENVIRONMENT", "production")
    fg_prod = client.post("/auth/forgot-password", json={"email": "cara@example.com"})
    assert fg_prod.status_code == 200
    assert "dev_reset_token" not in fg_prod.json()

    # Reset using the latest token (created in prod call above? No, grab a dev token first!)
    monkeypatch.setenv("ENVIRONMENT", "development")
    fg2 = client.post("/auth/forgot-password", json={"email": "cara@example.com"})
    reset_tok = fg2.json()["dev_reset_token"]

    rst = client.post(
        "/auth/reset-password",
        json={
            "token": reset_tok,
            "new_password": "NewStrong@456",
            "confirm_password": "NewStrong@456",
        },
    )
    assert rst.status_code == 200

    # Single-use token cannot be reused
    rst_again = client.post(
        "/auth/reset-password",
        json={
            "token": reset_tok,
            "new_password": "AnotherStrong@789",
            "confirm_password": "AnotherStrong@789",
        },
    )
    assert rst_again.status_code == 400

    # Old password fails, new password succeeds
    assert client.post("/auth/login", json={"email": "cara@example.com", "password": "OldPass@123"}).status_code == 401
    assert client.post("/auth/login", json={"email": "cara@example.com", "password": "NewStrong@456"}).status_code == 200


def test_protected_endpoints_require_authentication(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "prot.db"))
    db.init_db()
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    for method, path in [
        ("GET", "/auth/me"),
        ("GET", "/transactions"),
        ("GET", "/analysis"),
        ("GET", "/analytics/overview"),
        ("GET", "/analytics/spending"),
        ("GET", "/analytics/recurring"),
        ("GET", "/analytics/savings"),
        ("POST", "/agent/investigate"),
        ("GET", "/agent/runs"),
        ("GET", "/budgets"),
        ("GET", "/reminders"),
        ("GET", "/goals"),
        ("GET", "/actions"),
        ("GET", "/settings"),
    ]:
        resp = client.request(method, path)
        assert resp.status_code == 401, f"{method} {path} should require auth, got {resp.status_code}"


def test_cross_user_isolation_across_all_resources(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "iso.db"))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    db.init_db()

    client_a = TestClient(app)
    client_b = TestClient(app)

    reg_a = _register(client_a, "User Alpha", "alpha@example.com")
    reg_b = _register(client_b, "User Beta", "beta@example.com")
    hdr_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # User A uploads CSV transactions
    csv_bytes = (
        "Date,Description,Amount,Type,Category\n"
        "2025-01-01,Monthly Salary,60000,credit,Income\n"
        "2025-01-05,Swiggy Dinner,850,debit,Food & Dining\n"
    ).encode("utf-8")
    up_a = client_a.post(
        "/transactions/upload",
        files={"file": ("a.csv", csv_bytes, "text/csv")},
        headers=hdr_a,
    )
    assert up_a.status_code == 200
    tx_a = client_a.get("/transactions", headers=hdr_a).json()
    assert len(tx_a) == 2
    tx_a_id = tx_a[0]["id"]

    # User B sees 0 transactions and cannot modify User A's transaction
    assert client_b.get("/transactions", headers=hdr_b).json() == []
    assert client_b.patch(f"/transactions/{tx_a_id}/category", json={"category": "Other"}, headers=hdr_b).status_code == 404

    # User A creates budget, reminder, goal, and agent run
    b_a = client_a.post("/budgets", json={"category": "Food & Dining", "monthly_limit": 2000}, headers=hdr_a).json()
    r_a = client_a.post("/reminders", json={"title": "Check bill", "due_date": "In 5 days"}, headers=hdr_a).json()
    g_a = client_a.post("/goals", json={"name": "Car Fund", "target_amount": 100000}, headers=hdr_a).json()
    inv_a = client_a.post(
        "/agent/investigate",
        json={"goal": "Help me save ₹2,000", "monthly_savings_goal": 2000, "auto_execute": False},
        headers=hdr_a,
    ).json()
    run_a_id = inv_a["run_id"]

    # User B cannot read, modify, approve, or delete ANY of User A's resources
    assert client_b.get("/budgets", headers=hdr_b).json() == []
    assert client_b.delete(f"/budgets/{b_a['id']}", headers=hdr_b).status_code == 404

    assert client_b.get("/reminders", headers=hdr_b).json() == []
    assert client_b.patch(f"/reminders/{r_a['id']}", json={"status": "completed"}, headers=hdr_b).status_code == 404

    assert client_b.get("/goals", headers=hdr_b).json() == []
    assert client_b.patch(f"/goals/{g_a['id']}", json={"current_saved": 500}, headers=hdr_b).status_code == 404
    assert client_b.delete(f"/goals/{g_a['id']}", headers=hdr_b).status_code == 404

    assert client_b.get("/agent/runs", headers=hdr_b).json() == []
    assert client_b.get(f"/agent/runs/{run_a_id}", headers=hdr_b).status_code == 404
    assert client_b.post(f"/agent/runs/{run_a_id}/approve", json={"approve_all": True}, headers=hdr_b).status_code == 404

    actions_b = client_b.get("/actions", headers=hdr_b).json()
    assert all(a["user_id"] == reg_b.json()["user"]["id"] for a in actions_b)
    assert not any("a.csv" in a["description"] or "Car Fund" in a["description"] for a in actions_b)
    assert client_b.get("/transactions/imports", headers=hdr_b).json() == []


def test_safe_legacy_database_migration_preserves_data(tmp_path, monkeypatch):
    legacy_db = tmp_path / "legacy.db"
    c = sqlite3.connect(legacy_db)
    c.executescript(
        """
        CREATE TABLE transactions(id INTEGER PRIMARY KEY, date TEXT, description TEXT, merchant TEXT, amount REAL, direction TEXT, category TEXT);
        CREATE TABLE budgets(id INTEGER PRIMARY KEY, category TEXT, monthly_limit REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE reminders(id INTEGER PRIMARY KEY, title TEXT, due_date TEXT, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE actions(id INTEGER PRIMARY KEY, action_type TEXT, description TEXT, status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE app_settings(key TEXT PRIMARY KEY, value TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO transactions(date, description, merchant, amount, direction, category)
        VALUES('2025-01-01', 'Legacy Paytm Txn', 'Swiggy', 350.0, 'expense', 'Food & Dining');
        INSERT INTO budgets(category, monthly_limit) VALUES('Food & Dining', 2500.0);
        INSERT INTO app_settings(key, value) VALUES('default_savings_goal', '5000');
        """
    )
    c.commit()
    c.close()

    monkeypatch.setattr(db, "DB_PATH", str(legacy_db))
    db.init_db()

    # Backup created
    assert (tmp_path / "legacy.db.pre_auth.bak").exists()

    # Legacy records assigned to designated demo user
    demo_user = db.get_user_by_email("demo@whereismymoney.local")
    assert demo_user is not None
    assert demo_user["is_demo"] is True

    demo_txns = db.get_transactions(demo_user["id"])
    assert len(demo_txns) == 1
    assert demo_txns[0]["description"] == "Legacy Paytm Txn"
    assert len(db.get_table("budgets", demo_user["id"])) == 1
    assert db.get_settings(demo_user["id"])["default_savings_goal"] == 5000

    # Newly registered user must NOT see legacy demo data
    client = TestClient(app)
    reg = _register(client, "Fresh User", "fresh@example.com")
    assert reg.status_code == 201
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    assert client.get("/transactions", headers=hdr).json() == []
    assert client.get("/budgets", headers=hdr).json() == []


def test_auth_rate_limiting_enforced(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "ratelimit.db"))
    db.init_db()
    client = TestClient(app)
    _register(client, "Rate User", "rate@example.com")

    # Exceed login limit (10 attempts per 60s window)
    for _ in range(10):
        resp = client.post("/auth/login", json={"email": "rate@example.com", "password": "WrongPassword@1"})
        assert resp.status_code == 401
    blocked = client.post("/auth/login", json={"email": "rate@example.com", "password": "WrongPassword@1"})
    assert blocked.status_code == 429
    assert int(blocked.headers.get("Retry-After", "0")) >= 1


def test_production_demo_password_and_cors_restrictions(tmp_path, monkeypatch):
    from backend import config, main as main_mod

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("DEMO_ACCOUNT_PASSWORD", raising=False)
    with pytest.raises(RuntimeError):
        config.get_demo_account_password()

    # Legacy migration in production without DEMO_ACCOUNT_PASSWORD must NOT use DemoPass@123
    legacy_db = tmp_path / "prod_legacy.db"
    c = sqlite3.connect(legacy_db)
    c.executescript(
        """
        CREATE TABLE transactions(id INTEGER PRIMARY KEY, date TEXT, description TEXT, merchant TEXT, amount REAL, direction TEXT, category TEXT);
        INSERT INTO transactions(date, description, merchant, amount, direction, category)
        VALUES('2025-01-01', 'Legacy Txn', 'Swiggy', 200.0, 'expense', '🛒 Groceries');
        """
    )
    c.commit()
    c.close()

    monkeypatch.setattr(db, "DB_PATH", str(legacy_db))
    db.init_db()
    client = TestClient(app)
    bad_demo_login = client.post(
        "/auth/login",
        json={"email": "demo@whereismymoney.local", "password": "DemoPass@123"},
    )
    assert bad_demo_login.status_code == 401

    # Stored legacy emoji category normalized safely without deleting row
    demo_user = db.get_user_by_email("demo@whereismymoney.local")
    assert demo_user is not None
    txns = db.get_transactions(demo_user["id"])
    assert len(txns) == 1
    assert txns[0]["category"] == "Groceries"

    # Production CORS allows only explicitly configured origins and disables localhost regex
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.whereismymoney.example")
    cors_opts = main_mod.get_cors_middleware_options()
    assert cors_opts["allow_origins"] == ["https://app.whereismymoney.example"]
    assert "allow_origin_regex" not in cors_opts

    # Production FRONTEND_URL fallback, path/quote stripping, and cross-origin secure cookie defaults
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)
    monkeypatch.setenv("FRONTEND_URL", '"https://whereismymoney-ui.onrender.com/login"')
    monkeypatch.delenv("COOKIE_SECURE", raising=False)
    monkeypatch.delenv("COOKIE_SAMESITE", raising=False)
    assert config.get_cors_origins() == ["https://whereismymoney-ui.onrender.com"]
    assert config.is_cookie_secure() is True
    assert config.get_cookie_samesite() == "none"

    # Root endpoint health-style metadata returns 200
    assert client.get("/").status_code == 200


def test_settings_key_allowlist_and_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "settings_val.db"))
    db.init_db()
    client = TestClient(app)
    reg = _register(client, "Settings User", "settings@example.com")
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Unknown top-level key rejected (422)
    r_bad_top = client.put("/settings", json={"arbitrary_key": "evil"}, headers=headers)
    assert r_bad_top.status_code == 422

    # Unknown nested key in `extra` rejected (422)
    r_bad_extra = client.put("/settings", json={"extra": {"secret_flag": True}}, headers=headers)
    assert r_bad_extra.status_code == 422

    # Valid allowlisted keys and emoji category normalization succeed
    r_ok = client.put(
        "/settings",
        json={
            "default_savings_goal": 4500,
            "import_mode": "append",
            "essential_categories": ["🛒 Groceries", "🏥 Medical", "Groceries"],
            "currency_symbol": "₹",
        },
        headers=headers,
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["default_savings_goal"] == 4500.0
    assert body["import_mode"] == "append"
    assert body["essential_categories"] == ["Groceries", "Medical"]
