from io import BytesIO
import json
import openpyxl
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from backend.analysis import (
    StatementFormatError,
    load_statement_file,
    normalize_transactions,
    normalize_transactions_with_report,
    parse_pdf_transactions,
    investigate,
)
import backend.database as db
from backend.main import app


def _build_simple_pdf(lines):
    escaped = []
    y = 760
    for line in lines:
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        escaped.append(f"BT /F1 10 Tf 40 {y} Td ({safe}) Tj ET")
        y -= 16
    stream = "\n".join(escaped).encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1"))
    return bytes(out)


def _build_xlsx(sheets, merge_first_sheet_banner=False):
    wb = openpyxl.Workbook()
    first = True
    for sheet_name, rows in sheets.items():
        ws = wb.active if first else wb.create_sheet(title=sheet_name)
        if first:
            ws.title = sheet_name
            first = False
        for r in rows:
            ws.append(r)
        if merge_first_sheet_banner and ws.max_row >= 1 and ws.max_column >= 2:
            ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ws.max_column)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _auth_headers(client: TestClient, email: str = "tester@example.com") -> tuple[dict[str, str], int]:
    resp = client.post(
        "/auth/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": "StrongPass@123",
            "confirm_password": "StrongPass@123",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, int(data["user"]["id"])


def test_csv_negative_and_positive_amounts(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "csv.db"))
    db.init_db()
    csv_bytes = (
        "Date,Description,Amount\n"
        "2025-01-02,Swiggy Food Order,-450.50\n"
        "03-01-2025,Monthly Salary,45000\n"
    ).encode("utf-8")
    client = TestClient(app)
    headers, uid = _auth_headers(client, "csvuser@example.com")
    resp = client.post("/transactions/upload", files={"file": ("stmt.csv", csv_bytes, "text/csv")}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 2
    assert body["total_expense"] == 450.5
    assert body["total_income"] == 45000.0
    txns = db.get_transactions(uid)
    assert len(txns) == 2
    by_desc = {t["description"]: t for t in txns}
    assert by_desc["Swiggy Food Order"]["date"] == "2025-01-02"
    assert by_desc["Swiggy Food Order"]["direction"] == "expense"
    assert by_desc["Monthly Salary"]["date"] == "2025-01-03"
    assert by_desc["Monthly Salary"]["direction"] == "income"


def test_normalize():
    df=pd.DataFrame([{"Date":"01-01-2025","Description":"Swiggy order","Amount":"-250"},{"Date":"02-01-2025","Description":"Salary","Amount":"30000"}])
    rows=normalize_transactions(df)
    assert len(rows)==2 and rows[0]["direction"]=="expense" and rows[1]["direction"]=="income"


def test_excel_single_amount_and_type():
    xlsx = _build_xlsx({
        "Transactions": [
            ["Date", "Description", "Amount", "Type"],
            ["05-01-2025", "Netflix Subscription", "₹ 649.00", "Debit"],
            ["06-01-2025", "Salary Credit", "₹45,000", "Credit"],
        ]
    })
    df, kind, _, sheet = load_statement_file(xlsx, "single.xlsx")
    rep = normalize_transactions_with_report(df, file_kind=kind, selected_sheet=sheet)
    assert rep["imported_count"] == 2
    assert rep["total_expense"] == 649.0
    assert rep["total_income"] == 45000.0
    assert rep["transactions"][0]["direction"] == "expense"
    assert rep["transactions"][1]["direction"] == "income"


def test_excel_separate_debit_credit_columns():
    xlsx = _build_xlsx({
        "Statement": [
            ["Txn Date", "Narration", "Withdrawal", "Deposit"],
            ["01/02/2025", "Uber Ride", "₹ 220.00", ""],
            ["02/02/2025", "Cashback Refund", "", "₹ 150.00"],
            ["03/02/2025", "Zero Entry", "0", "0"],
        ]
    })
    df, kind, _, sheet = load_statement_file(xlsx, "dc.xlsx")
    rep = normalize_transactions_with_report(df, file_kind=kind, selected_sheet=sheet)
    assert rep["imported_count"] == 2
    assert rep["skipped_rows"] == 1
    assert rep["total_expense"] == 220.0
    assert rep["total_income"] == 150.0
    assert "Separate Debit/Credit" in rep["detected_format"]


def test_excel_paytm_style_columns_and_currency():
    xlsx = _build_xlsx({
        "Passbook": [
            ["Transaction Time", "Transaction Details", "UPI Details", "Remarks", "Amount", "Dr/Cr"],
            ["12-03-2025 14:22:10 IST", "Paid to Swiggy", "swiggy@icici", "Lunch", "₹ 1,250.50", "Dr"],
            ["13-03-2025, 09:00 AM", "Received from Employer", "payroll@corp", "March", "₹ 50,000.00", "Cr"],
        ]
    })
    df, kind, _, sheet = load_statement_file(xlsx, "paytm.xlsx")
    rep = normalize_transactions_with_report(df, file_kind=kind, selected_sheet=sheet)
    assert rep["imported_count"] == 2
    assert rep["transactions"][0]["date"] == "2025-03-12"
    assert rep["transactions"][0]["direction"] == "expense"
    assert rep["transactions"][0]["amount"] == 1250.5
    assert rep["transactions"][1]["date"] == "2025-03-13"
    assert rep["transactions"][1]["direction"] == "income"
    assert rep["transactions"][1]["amount"] == 50000.0


def test_excel_extra_title_rows_and_merged_headers():
    xlsx = _build_xlsx(
        {
            "Passbook Payment History": [
                ["Paytm Payments Bank - Statement", None, None, None],
                ["Account Holder: Demo User", None, None, None],
                [None, None, None, None],
                ["Statement Period: 01 Jan 2025 to 31 Jan 2025", None, None, None],
                ["Transaction Date", "Transaction Details", "Debit", "Credit"],
                ["01-01-2025", "Opening Balance", None, "10,000.00"],
                ["02-01-2025", "Zomato Order", "380.00", None],
                ["05-01-2025", "Refund from Amazon", None, "999.00"],
                ["31-01-2025", "Closing Balance", None, "10,619.00"],
            ]
        },
        merge_first_sheet_banner=True,
    )
    df, kind, _, sheet = load_statement_file(xlsx, "paytm_banner.xlsx")
    rep = normalize_transactions_with_report(df, file_kind=kind, selected_sheet=sheet)
    assert rep["imported_count"] == 2
    assert rep["skipped_rows"] == 2  # Opening Balance & Closing Balance skipped
    assert rep["total_expense"] == 380.0
    assert rep["total_income"] == 999.0


def test_excel_multiple_sheets_picks_transaction_sheet():
    xlsx = _build_xlsx({
        "Summary": [
            ["Account Summary"],
            ["Total Credits", "45000"],
            ["Total Debits", "649"],
        ],
        "Passbook Payment History": [
            ["Paytm Statement"],
            [None],
            ["Date", "Remarks", "Debit", "Credit"],
            ["10-01-2025", "Airtel Recharge", "299", ""],
            ["11-01-2025", "Salary", "", "45000"],
        ],
    })
    df, kind, sheets, selected = load_statement_file(xlsx, "multi.xlsx")
    assert sheets == ["Summary", "Passbook Payment History"]
    assert selected == "Passbook Payment History"
    rep = normalize_transactions_with_report(df, file_kind=kind, sheets=sheets, selected_sheet=selected)
    assert rep["imported_count"] == 2
    assert rep["sheet_name"] == "Passbook Payment History"


def test_empty_rows_invalid_values_and_summary_rows():
    df = pd.DataFrame([
        {"Date": "01-01-2025", "Description": "Swiggy", "Debit": "₹ 300", "Credit": ""},
        {"Date": "", "Description": "", "Debit": "", "Credit": ""},
        {"Date": "invalid-date", "Description": "Corrupt Row", "Debit": "100", "Credit": ""},
        {"Date": "02-01-2025", "Description": "Bad Amount", "Debit": "N/A", "Credit": ""},
        {"Date": "02-01-2025", "Description": "Zero Row", "Debit": "0", "Credit": "0"},
        {"Date": "31-01-2025", "Description": "Closing Balance", "Debit": "", "Credit": "15000"},
        {"Date": "03-01-2025", "Description": "Interest Credit", "Debit": "", "Credit": "250"},
    ])
    rep = normalize_transactions_with_report(df)
    assert rep["imported_count"] == 2
    assert rep["skipped_rows"] == 5  # empty, invalid date, N/A amount, zero row, and Closing Balance skipped
    assert rep["total_expense"] == 300.0
    assert rep["total_income"] == 250.0


def test_duplicate_detection():
    rows=[
      {"date":"2025-01-01","description":"Swiggy","merchant":"Swiggy","amount":200,"direction":"expense","category":"Food"},
      {"date":"2025-01-01","description":"Swiggy","merchant":"Swiggy","amount":200,"direction":"expense","category":"Food"},
      {"date":"2025-01-02","description":"Salary","merchant":"Salary","amount":30000,"direction":"income","category":"Income"}]
    assert len(investigate(rows,1000)["duplicate_candidates"])==1


def test_unrecognized_columns_error_and_manual_mapping_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "manual.db"))
    db.init_db()
    xlsx = _build_xlsx({
        "Custom": [
            ["ColA", "ColB", "ColC", "ColD"],
            ["01-01-2025", "Swiggy Order", "400", ""],
            ["02-01-2025", "Payroll", "", "30000"],
        ]
    })
    client = TestClient(app)
    headers, _ = _auth_headers(client, "manual@example.com")
    fail_resp = client.post("/transactions/upload", files={"file": ("custom.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=headers)
    assert fail_resp.status_code == 400
    err = fail_resp.json()
    assert "Could not identify required field(s)" in err["detail"]
    assert err["detected_columns"] == ["ColA", "ColB", "ColC", "ColD"]

    mapping = {"date": "ColA", "description": "ColB", "debit": "ColC", "credit": "ColD"}
    ok_resp = client.post(
        "/transactions/upload",
        files={"file": ("custom.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"mapping": json.dumps(mapping)},
        headers=headers,
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["count"] == 2
    assert ok_resp.json()["total_expense"] == 400.0
    assert ok_resp.json()["total_income"] == 30000.0


def test_end_to_end_paytm_excel_sqlite_and_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "e2e.db"))
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    db.init_db()
    xlsx = _build_xlsx({
        "Overview": [["User Profile", "Demo"]],
        "Passbook": [
            ["Paytm Wallet & UPI Statement"],
            [None],
            ["Transaction Time", "Transaction Details", "Withdrawal", "Deposit"],
            ["01-02-2025 10:00:00", "Monthly Salary", "", "45,000.00"],
            ["02-02-2025 13:10:00", "Swiggy Order", "500.00", ""],
            ["05-02-2025 19:45:00", "Swiggy Order", "600.00", ""],
            ["06-02-2025 09:00:00", "Duplicate Coffee", "250.00", ""],
            ["06-02-2025 09:00:00", "Duplicate Coffee", "250.00", ""],
        ],
    })
    client = TestClient(app)
    headers, uid = _auth_headers(client, "e2e@example.com")
    up = client.post("/transactions/upload", files={"file": ("paytm.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=headers)
    assert up.status_code == 200
    assert up.json()["count"] == 5
    assert len(db.get_transactions(uid)) == 5

    inv = client.post("/agent/investigate", json={"goal": "Help me save", "monthly_savings_goal": 1000}, headers=headers)
    assert inv.status_code == 200
    res = inv.json()
    assert res["verification"]["success"] is True
    assert res["report"]["total_income"] == 45000.0
    assert res["report"]["total_expense"] == 1600.0
    assert len(res["report"]["duplicate_candidates"]) == 1


def test_parse_pdf_text_statement():
    pdf_bytes = _build_simple_pdf([
        "Bank Statement Summary",
        "01-01-2025 Monthly Salary 45,000.00 Cr 45,000.00",
        "02-01-2025 Swiggy Food Order 420.00 Dr 44,580.00",
        "04-01-2025 Uber Ride -180.00",
    ])
    df, kind = parse_pdf_transactions(pdf_bytes)
    assert kind == "PDF (Text)"
    rows = normalize_transactions(df)
    assert len(rows) == 3
    assert rows[0]["direction"] == "income" and rows[0]["amount"] == 45000.0
    assert rows[1]["direction"] == "expense" and rows[1]["amount"] == 420.0
    assert rows[2]["direction"] == "expense" and rows[2]["amount"] == 180.0


def test_parse_pdf_empty_raises():
    pdf_bytes = _build_simple_pdf(["No transactions here"])
    with pytest.raises(ValueError):
        parse_pdf_transactions(pdf_bytes)


def test_upload_pdf_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    pdf_bytes = _build_simple_pdf([
        "2025-01-01 Monthly Salary 45000 credit",
        "2025-01-02 Swiggy Food Order 420 debit",
    ])
    client = TestClient(app)
    headers, _ = _auth_headers(client, "pdf@example.com")
    resp = client.post("/transactions/upload", files={"file": ("statement.pdf", pdf_bytes, "application/pdf")}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["count"] == 2
    txns = client.get("/transactions", headers=headers).json()
    assert len(txns) == 2


def test_emoji_category_normalization_on_import(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "emoji.db"))
    db.init_db()
    xlsx = _build_xlsx(
        {
            "Passbook": [
                ["Date", "Transaction Details", "Debit", "Credit", "Tags"],
                ["01-12-2026", "BigBasket Order", "1200", "", "🛒 Groceries"],
                ["02-12-2026", "Apollo Pharmacy", "450", "", "🏥 Medical"],
                ["03-12-2026", "Course Fee", "900", "", "📚 Education"],
                ["04-12-2026", "Amazon Purchase", "600", "", "#🛍 Shopping"],
            ]
        }
    )
    client = TestClient(app)
    headers, uid = _auth_headers(client, "emoji@example.com")
    resp = client.post(
        "/transactions/upload",
        files={
            "file": (
                "paytm_emoji.xlsx",
                xlsx,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers=headers,
    )
    assert resp.status_code == 200
    txns = db.get_transactions(uid)
    cats = sorted(t["category"] for t in txns)
    assert cats == ["Education", "Groceries", "Medical", "Shopping"]

    ov = client.get("/analytics/overview", headers=headers).json()
    by_cat = {c["category"]: c["category_type"] for c in ov["category_spending"]}
    assert by_cat["Groceries"] == "Essential"
    assert by_cat["Medical"] == "Essential"
    assert by_cat["Education"] == "Essential"
    assert by_cat["Shopping"] == "Discretionary"


def test_upload_size_limits_and_content_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "upload_sec.db"))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    db.init_db()
    client = TestClient(app)
    headers, _ = _auth_headers(client, "uploadsec@example.com")

    # Empty file rejected
    r_empty = client.post(
        "/transactions/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
        headers=headers,
    )
    assert r_empty.status_code == 400

    # Oversized file (> 1 MB) rejected with 413
    oversized = b"Date,Description,Amount\n" + (b"2025-01-01,Test,-10\n" * 70000)
    assert len(oversized) > 1024 * 1024
    r_big = client.post(
        "/transactions/upload",
        files={"file": ("big.csv", oversized, "text/csv")},
        headers=headers,
    )
    assert r_big.status_code == 413

    # Fake PDF without %PDF- signature rejected
    r_fake_pdf = client.post(
        "/transactions/upload",
        files={"file": ("fake.pdf", b"not a real pdf binary", "application/pdf")},
        headers=headers,
    )
    assert r_fake_pdf.status_code == 400
    assert "pdf" in r_fake_pdf.json()["detail"].lower()

    # Fake .xlsx without OpenXML ZIP signature rejected
    r_fake_xlsx = client.post(
        "/transactions/upload",
        files={
            "file": (
                "fake.xlsx",
                b"plain text disguised as xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        headers=headers,
    )
    assert r_fake_xlsx.status_code == 400

    # Binary/PDF disguised as .csv rejected
    r_fake_csv = client.post(
        "/transactions/upload",
        files={"file": ("disguised.csv", b"%PDF-1.4\nfake", "text/csv")},
        headers=headers,
    )
    assert r_fake_csv.status_code == 400
