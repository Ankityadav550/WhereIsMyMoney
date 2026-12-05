from __future__ import annotations

import csv
from io import BytesIO
import re
from typing import Any

import numpy as np
import pandas as pd

from backend.intelligence import normalize_category_name

RULES: dict[str, list[str]] = {
    "Food & Dining": ["swiggy", "zomato", "restaurant", "cafe", "food", "pizza", "domino", "blinkit", "zepto", "instamart"],
    "Transport": ["uber", "ola", "metro", "petrol", "fuel", "rapido", "irctc", "fastag"],
    "Shopping": ["amazon", "flipkart", "myntra", "shopping", "ajio", "meesho", "nykaa"],
    "Bills & Utilities": ["electricity", "water", "internet", "wifi", "airtel", "jio", "gas bill", "broadband", "recharge", "postpaid", "dth", "bescom", "tata power"],
    "Entertainment": ["netflix", "spotify", "prime video", "cinema", "hotstar", "bookmyshow", "youtube", "sony"],
    "Health": ["pharmacy", "hospital", "clinic", "medicine", "doctor", "apollo", "pharmeasy", "1mg"],
    "Income": ["salary", "payroll", "refund", "interest", "dividend", "cashback"],
}

DATE_COL_NAMES = [
    "date",
    "transaction date",
    "txn date",
    "value date",
    "transaction time",
    "txn time",
    "date & time",
    "date time",
    "payment date",
    "posting date",
]
DESC_COL_NAMES = [
    "description",
    "transaction details",
    "narration",
    "particulars",
    "upi details",
    "remarks",
    "merchant",
    "details",
    "name",
    "activity",
    "paid to",
    "notes",
]
AMT_COL_NAMES = ["amount", "transaction amount", "txn amount", "amt"]
TYPE_COL_NAMES = ["type", "transaction type", "txn type", "debit credit", "debit/credit", "dr/cr", "cr/dr"]
DEBIT_COL_NAMES = [
    "debit",
    "debit amount",
    "withdrawal",
    "withdrawal amt",
    "withdrawal amount",
    "dr",
    "dr amount",
    "paid out",
    "amount debited",
    "money sent",
    "debits",
]
CREDIT_COL_NAMES = [
    "credit",
    "credit amount",
    "deposit",
    "deposit amt",
    "deposit amount",
    "cr",
    "cr amount",
    "paid in",
    "amount credited",
    "money received",
    "credits",
]
CATEGORY_COL_NAMES = ["category", "tags"]
STATUS_COL_NAMES = ["status", "transaction status", "txn status"]
REF_COL_NAMES = [
    "reference number",
    "reference no",
    "ref no",
    "reference",
    "utr",
    "utr no",
    "upi ref",
    "upi ref no",
    "transaction id",
    "txn id",
    "other transaction details",
]

_SUMMARY_EXACT_RE = re.compile(
    r"^(?:opening|closing|available|ledger|net|statement)?\s*"
    r"(?:balance|bal\.?|total|grand\s*total|sub\s*-?\s*total|brought\s+forward|carried\s+forward|b/f|c/f)"
    r"(?:\s+(?:debit|credit|amount|balance|summary))?\s*:?\s*$",
    re.IGNORECASE,
)
_SUMMARY_PREFIXES = (
    "opening balance",
    "closing balance",
    "available balance",
    "brought forward",
    "carried forward",
    "grand total",
    "sub total",
    "subtotal",
    "total debit",
    "total credit",
    "statement summary",
)
_FAILED_STATUSES = {"failed", "failure", "cancelled", "canceled", "declined", "rejected"}
_ISO_DATE_RE = re.compile(r"^\s*\d{4}[-/]\d{1,2}[-/]\d{1,2}")
_EMBEDDED_REF_RE = re.compile(r"\b(?:utr|ref|txn|upi)?[:#/\-\s]*(\d{10,18})\b", re.IGNORECASE)

_DATE_LINE_RE = re.compile(
    r"^\s*(?P<date>(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{1,2}[-\s]+[A-Za-z]{3,9}[-\s,]+\d{2,4}))\s+(?P<rest>.+?)\s*$"
)
_AMT_WITH_TAG_AND_BAL_RE = re.compile(
    r"^(?P<desc>.+?)\s+(?P<amt>[-+]?\s*[₹$]?\s*\d[\d,]*(?:\.\d{1,2})?)\s*(?P<tag>cr|dr|credit|debit)\b(?:\s+[₹$]?\s*\d[\d,]*\.\d{2})?\s*$",
    re.IGNORECASE,
)
_TWO_DEC_AMTS_RE = re.compile(
    r"^(?P<desc>.+?)\s+(?P<amt>[-+]?\s*[₹$]?\s*\d[\d,]*\.\d{2})\s+[₹$]?\s*\d[\d,]*\.\d{2}\s*$"
)
_TRAILING_AMT_RE = re.compile(
    r"^(?P<desc>.+?)\s+(?P<amt>[-+]?\s*[₹$]?\s*\d[\d,]*(?:\.\d{1,2})?)\s*(?P<tag>cr|dr|credit|debit)?\s*$",
    re.IGNORECASE,
)


class StatementFormatError(ValueError):
    """Raised when required statement columns cannot be confidently identified."""

    def __init__(
        self,
        message: str,
        *,
        missing_fields: list[str] | None = None,
        detected_columns: list[str] | None = None,
        detected_mapping: dict[str, str] | None = None,
        sheets: list[str] | None = None,
        selected_sheet: str | None = None,
        preview_rows: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.missing_fields = missing_fields or []
        self.detected_columns = detected_columns or []
        self.detected_mapping = detected_mapping or {}
        self.sheets = sheets or []
        self.selected_sheet = selected_sheet
        self.preview_rows = preview_rows or []


def categorize(desc: str) -> str:
    """Assign a rule-based category from transaction description keywords."""
    s = str(desc).lower()
    return next((cat for cat, words in RULES.items() if any(w in s for w in words)), "Other")


def find_col(cols: list[Any], names: list[str], exclude: set[Any] | None = None) -> Any:
    """Find the best-matching column name using exact then word-boundary matching."""
    excluded = set(exclude or ())
    candidates = [c for c in cols if c not in excluded]
    low: dict[str, Any] = {}
    for c in candidates:
        key = re.sub(r"\s+", " ", str(c).strip().lower())
        low.setdefault(key, c)
    for n in names:
        if n in low:
            return low[n]
    for n in names:
        pattern = re.compile(rf"\b{re.escape(n)}\b")
        for c in candidates:
            norm = re.sub(r"[_/\-]+", " ", str(c).lower())
            if pattern.search(norm):
                return c
    return None


def _clean_numeric(series: pd.Series) -> np.ndarray:
    s = series.where(series.notna(), "").astype(str).str.replace("\xa0", " ", regex=False).str.strip()
    is_paren = s.str.match(r"^\(.*\)$")
    s = s.str.strip("()")
    s = (
        s.str.replace(",", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace("€", "", regex=False)
        .str.replace("£", "", regex=False)
        .str.replace(r"\b(?:rs\.?|inr|cr|dr|credit|debit)\b", "", case=False, regex=True)
        .str.replace(r"\s+", "", regex=True)
    )
    nums = pd.to_numeric(s, errors="coerce")
    return np.where(is_paren & nums.notna(), -nums.abs(), nums)


def _parse_dates(series: pd.Series) -> pd.Series:
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if series.empty:
        return result
    is_dt = series.apply(lambda v: isinstance(v, pd.Timestamp) or hasattr(v, "year"))
    if is_dt.any():
        result.loc[is_dt] = pd.to_datetime(series.loc[is_dt], errors="coerce")
    rem = series.loc[~is_dt]
    if rem.empty:
        return result
    cleaned = (
        rem.fillna("")
        .astype(str)
        .str.replace("\xa0", " ", regex=False)
        .str.replace(r"\bIST\b", "", case=False, regex=True)
        .str.replace(r"\s+at\s+", " ", case=False, regex=True)
        .str.replace(",", " ", regex=False)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    iso_mask = cleaned.str.match(_ISO_DATE_RE)
    if iso_mask.any():
        result.loc[cleaned.index[iso_mask]] = pd.to_datetime(
            cleaned.loc[iso_mask], errors="coerce", dayfirst=False, format="mixed"
        )
    non_iso = cleaned.loc[~iso_mask]
    if not non_iso.empty:
        result.loc[non_iso.index] = pd.to_datetime(
            non_iso, errors="coerce", dayfirst=True, format="mixed"
        )
    return result


def _is_summary_row(desc_text: str, date_text: str = "") -> bool:
    d_low = re.sub(r"\s+", " ", str(desc_text or "").strip().lower())
    dt_low = re.sub(r"\s+", " ", str(date_text or "").strip().lower())
    for txt in (d_low, dt_low):
        if not txt:
            continue
        if _SUMMARY_EXACT_RE.match(txt) or txt.startswith(_SUMMARY_PREFIXES):
            return True
    return False


def _make_unique_headers(raw_headers: list[Any]) -> list[str]:
    seen: dict[str, int] = {}
    headers: list[str] = []
    for idx, cell in enumerate(raw_headers):
        label = " ".join(str(cell).split()) if pd.notna(cell) and str(cell).strip() else ""
        if not label:
            label = f"Column_{idx + 1}"
        count = seen.get(label, 0) + 1
        seen[label] = count
        headers.append(label if count == 1 else f"{label}_{count}")
    return headers


def _detect_columns_raw(cols: list[Any], column_mapping: dict[str, str] | None = None) -> dict[str, Any]:
    mapping_in = {k: v for k, v in (column_mapping or {}).items() if v and v in cols}
    used: set[Any] = set(mapping_in.values())

    dc = mapping_in.get("date") or find_col(cols, DATE_COL_NAMES, exclude=used)
    if dc:
        used.add(dc)
    xc = mapping_in.get("description") or find_col(cols, DESC_COL_NAMES, exclude=used)
    if xc:
        used.add(xc)
    tc = mapping_in.get("type") or find_col(cols, TYPE_COL_NAMES, exclude=used)
    if tc:
        used.add(tc)
    ac = mapping_in.get("amount") or find_col(cols, AMT_COL_NAMES, exclude=used)
    if ac:
        used.add(ac)
    dbc = mapping_in.get("debit") or find_col(cols, DEBIT_COL_NAMES, exclude=used)
    if dbc:
        used.add(dbc)
    crc = mapping_in.get("credit") or find_col(cols, CREDIT_COL_NAMES, exclude=used)
    if crc:
        used.add(crc)
    cc = mapping_in.get("category") or find_col(cols, CATEGORY_COL_NAMES, exclude=used)
    if cc:
        used.add(cc)
    sc = find_col(cols, STATUS_COL_NAMES, exclude=used)
    if sc:
        used.add(sc)
    rc = mapping_in.get("reference") or find_col(cols, REF_COL_NAMES, exclude=used)

    return {
        "date": dc,
        "description": xc,
        "amount": ac,
        "debit": dbc,
        "credit": crc,
        "type": tc,
        "category": cc,
        "status": sc,
        "reference": rc,
    }


def _score_header_row(row_cells: list[Any]) -> tuple[float, dict[str, Any]]:
    cleaned = [" ".join(str(v).split()) if pd.notna(v) and str(v).strip() else "" for v in row_cells]
    if sum(1 for c in cleaned if c) < 2:
        return -1.0, {}
    cols = _make_unique_headers(cleaned)
    m = _detect_columns_raw(cols)
    score = 0.0
    if m["date"]:
        score += 1.0
    if m["description"]:
        score += 1.0
    if m["amount"]:
        score += 1.0
    if m["debit"] or m["credit"]:
        score += 1.0
    if m["debit"] and m["credit"]:
        score += 0.25
    if m["type"]:
        score += 0.5
    if m["category"]:
        score += 0.1
    return score, m


def _extract_sheet_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    if raw_df.empty:
        return pd.DataFrame(), -1.0
    raw_df = raw_df.dropna(how="all").reset_index(drop=True)
    if raw_df.empty:
        return pd.DataFrame(), -1.0

    scan_limit = min(len(raw_df), 60)
    best_idx = 0
    best_score = -1.0
    fallback_idx = 0
    best_non_empty = 0

    for idx in range(scan_limit):
        row_vals = raw_df.iloc[idx].tolist()
        non_empty_count = sum(1 for v in row_vals if pd.notna(v) and str(v).strip())
        if non_empty_count > best_non_empty:
            best_non_empty = non_empty_count
            fallback_idx = idx
        score, _ = _score_header_row(row_vals)
        if score > best_score:
            best_score = score
            best_idx = idx

    header_idx = best_idx if best_score > 0 else fallback_idx
    headers = _make_unique_headers(raw_df.iloc[header_idx].tolist())
    data_df = raw_df.iloc[header_idx + 1 :].copy()
    data_df.columns = headers
    data_df = data_df.dropna(how="all")
    keep_cols = [
        c
        for c in data_df.columns
        if not (str(c).startswith("Column_") and data_df[c].dropna().astype(str).str.strip().eq("").all())
    ]
    if keep_cols:
        data_df = data_df[keep_cols]
    return data_df.reset_index(drop=True), best_score


def _read_excel_workbook(raw: bytes, sheet_name: str | None = None) -> tuple[pd.DataFrame, list[str], str]:
    engine = "openpyxl" if raw[:4] == b"PK\x03\x04" else None
    try:
        sheets_dict = pd.read_excel(BytesIO(raw), sheet_name=None, header=None, dtype=object, engine=engine)
    except ImportError as exc:
        raise ValueError(
            "Legacy .xls files require the 'xlrd' package. Please save/export the file as .xlsx or .csv."
        ) from exc
    except Exception as exc:
        raise ValueError(f"Could not read Excel file: {exc}") from exc

    sheet_names = list(sheets_dict.keys())
    if not sheet_names:
        raise ValueError("The Excel workbook contains no sheets.")

    if sheet_name is not None:
        if sheet_name not in sheets_dict:
            raise ValueError(f"Sheet '{sheet_name}' was not found. Available sheets: {', '.join(sheet_names)}")
        df, _ = _extract_sheet_dataframe(sheets_dict[sheet_name])
        return df, sheet_names, sheet_name

    best_sheet = sheet_names[0]
    best_df = pd.DataFrame()
    best_rank = (-2.0, -1)
    for sname, raw_df in sheets_dict.items():
        candidate_df, score = _extract_sheet_dataframe(raw_df)
        rank = (round(score, 2), len(candidate_df))
        if rank > best_rank:
            best_rank = rank
            best_sheet = sname
            best_df = candidate_df
    return best_df, sheet_names, best_sheet


def _has_transaction_headers(cols: list[Any]) -> bool:
    m = _detect_columns_raw(cols)
    return bool(m["date"] and m["description"] and (m["amount"] or m["debit"] or m["credit"]))


def _extract_pdf_tables(pdf: Any) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    active_headers: list[str] | None = None
    for page in pdf.pages:
        for table in page.extract_tables() or []:
            cleaned_rows = [
                [" ".join(str(cell or "").split()) for cell in row]
                for row in table
                if row and any(str(cell or "").strip() for cell in row)
            ]
            if not cleaned_rows:
                continue
            header_idx = next(
                (i for i, r in enumerate(cleaned_rows) if _has_transaction_headers(r)),
                None,
            )
            if header_idx is not None:
                active_headers = _make_unique_headers(cleaned_rows[header_idx])
                data_rows = cleaned_rows[header_idx + 1 :]
            elif active_headers is not None and len(cleaned_rows[0]) == len(active_headers):
                data_rows = cleaned_rows
            else:
                continue
            valid_rows = [r for r in data_rows if len(r) == len(active_headers) and r != active_headers]
            if valid_rows:
                frames.append(pd.DataFrame(valid_rows, columns=active_headers))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _parse_text_line(line: str) -> dict[str, str] | None:
    m = _DATE_LINE_RE.match(line)
    if not m:
        return None
    date_str, rest = m.group("date"), m.group("rest")
    tag = ""
    match = _AMT_WITH_TAG_AND_BAL_RE.match(rest)
    if match:
        desc, amt, tag = match.group("desc"), match.group("amt"), match.group("tag")
    else:
        match = _TWO_DEC_AMTS_RE.match(rest)
        if match:
            desc, amt = match.group("desc"), match.group("amt")
        else:
            match = _TRAILING_AMT_RE.match(rest)
            if not match:
                return None
            desc, amt = match.group("desc"), match.group("amt")
            tag = match.group("tag") or ""
    row = {"date": date_str.strip(), "description": desc.strip(), "amount": amt.strip()}
    if tag:
        t = tag.lower()
        row["type"] = "debit" if t in {"dr", "debit"} else "credit"
    elif amt.strip().startswith("-"):
        row["type"] = "debit"
    return row


def parse_pdf_transactions(raw: bytes) -> tuple[pd.DataFrame, str]:
    import pdfplumber

    if not raw.lstrip().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file content: missing PDF header signature.")

    try:
        with pdfplumber.open(BytesIO(raw)) as pdf:
            if len(pdf.pages) > 100:
                raise ValueError("PDF exceeds the 100-page upload limit.")
            table_df = _extract_pdf_tables(pdf)
            if not table_df.empty:
                return table_df, "PDF (Table)"
            text_rows = []
            for page in pdf.pages:
                text = page.extract_text() or ""
                for line in text.splitlines():
                    parsed = _parse_text_line(line)
                    if parsed:
                        text_rows.append(parsed)
    except Exception as exc:
        raise ValueError(f"Could not read PDF file: {exc}") from exc
    if not text_rows:
        raise ValueError(
            "Could not extract transaction rows from the PDF. Upload a text-based PDF statement with date, description, and amount columns."
        )
    return pd.DataFrame(text_rows), "PDF (Text)"


def _read_csv_with_header_detection(raw: bytes) -> pd.DataFrame:
    try:
        df = pd.read_csv(BytesIO(raw))
        if not df.empty and _has_transaction_headers(list(df.columns)):
            return df
    except Exception:
        df = None

    text = raw.decode("utf-8-sig", errors="replace")
    rows = [r for r in csv.reader(text.splitlines()) if any(c.strip() for c in r)]
    if not rows:
        return pd.DataFrame()
    max_cols = max(len(r) for r in rows)
    padded = [r + [""] * (max_cols - len(r)) for r in rows]
    extracted, _ = _extract_sheet_dataframe(pd.DataFrame(padded))
    if df is not None and not _has_transaction_headers(list(extracted.columns)) and len(df.columns) >= len(extracted.columns):
        return df
    return extracted


def validate_statement_content(raw: bytes, filename: str) -> str:
    """Validate file extension and inspect magic bytes/payload integrity before parsing."""
    if not raw:
        raise ValueError("Uploaded file is empty.")
    name = (filename or "").lower().strip()
    if name.endswith(".csv"):
        if raw.startswith(b"%PDF-") or raw[:4] == b"PK\x03\x04" or b"\x00" in raw[:8192]:
            raise ValueError("Invalid CSV file content: binary or non-CSV signature detected.")
        return "csv"
    if name.endswith(".xlsx"):
        if raw[:4] != b"PK\x03\x04":
            raise ValueError("Invalid .xlsx file content: expected OpenXML ZIP signature.")
        return "excel"
    if name.endswith(".xls"):
        is_ole2 = raw[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
        is_zip = raw[:4] == b"PK\x03\x04"
        if not (is_ole2 or is_zip):
            raise ValueError("Invalid .xls file content: unrecognized Excel binary header.")
        return "excel"
    if name.endswith(".pdf"):
        if not raw.lstrip().startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file content: missing PDF header signature.")
        return "pdf"
    raise ValueError("Upload a CSV, Excel (.xlsx/.xls), or PDF file.")


def load_statement_file(
    raw: bytes, filename: str, sheet_name: str | None = None
) -> tuple[pd.DataFrame, str, list[str], str | None]:
    kind = validate_statement_content(raw, filename)
    if kind == "csv":
        try:
            df = _read_csv_with_header_detection(raw)
        except Exception as exc:
            raise ValueError(f"Could not read CSV file: {exc}") from exc
        return df, "CSV", [], None
    if kind == "excel":
        df, sheets, selected_sheet = _read_excel_workbook(raw, sheet_name=sheet_name)
        return df, "Excel", sheets, selected_sheet
    df, pdf_kind = parse_pdf_transactions(raw)
    return df, pdf_kind, [], None


def _preview_rows(df: pd.DataFrame, limit: int = 5) -> list[dict[str, str]]:
    if df.empty:
        return []
    return df.head(limit).fillna("").astype(str).to_dict("records")


def inspect_statement_file(raw: bytes, filename: str, sheet_name: str | None = None) -> dict[str, Any]:
    df, file_kind, sheets, selected_sheet = load_statement_file(raw, filename, sheet_name=sheet_name)
    cols = [str(c) for c in df.columns]
    mapping = _detect_columns_raw(cols)
    return {
        "file_kind": file_kind,
        "sheets": sheets,
        "selected_sheet": selected_sheet,
        "detected_columns": cols,
        "detected_mapping": {k: v for k, v in mapping.items() if v is not None},
        "preview_rows": _preview_rows(df),
    }


def _describe_format(file_kind: str, mapping: dict[str, Any]) -> str:
    if mapping.get("debit") or mapping.get("credit"):
        amt_kind = "Separate Debit/Credit Columns"
    elif mapping.get("type"):
        amt_kind = "Single Amount + Type Column"
    else:
        amt_kind = "Single Signed Amount Column"
    return f"{file_kind} - {amt_kind}" if file_kind else amt_kind


def _extract_reference(explicit_val: Any, desc_text: str) -> str:
    if explicit_val is not None and pd.notna(explicit_val):
        s = str(explicit_val).strip()
        if s and s.lower() not in {"nan", "none", "-", "--"}:
            m = _EMBEDDED_REF_RE.search(s)
            return m.group(1) if m else s[:40]
    m = _EMBEDDED_REF_RE.search(desc_text or "")
    return m.group(1) if m else ""


def normalize_transactions_with_report(
    df: pd.DataFrame,
    *,
    column_mapping: dict[str, str] | None = None,
    file_kind: str = "",
    sheets: list[str] | None = None,
    selected_sheet: str | None = None,
) -> dict[str, Any]:
    if df.empty:
        raise StatementFormatError(
            "The uploaded statement contains no transaction rows.",
            missing_fields=["Transaction rows"],
            detected_columns=[str(c) for c in df.columns],
            sheets=sheets,
            selected_sheet=selected_sheet,
        )

    cols = list(df.columns)
    mapping = _detect_columns_raw(cols, column_mapping=column_mapping)
    dc = mapping["date"]
    xc = mapping["description"]
    ac = mapping["amount"]
    dbc = mapping["debit"]
    crc = mapping["credit"]
    tc = mapping["type"]
    cc = mapping["category"]
    sc = mapping["status"]
    rc = mapping["reference"]

    missing: list[str] = []
    if not dc:
        missing.append("Date column")
    if not xc:
        missing.append("Description column")
    if not ac and not dbc and not crc:
        missing.append("Amount or Debit/Credit columns")

    if missing:
        col_list = ", ".join(str(c) for c in cols) or "(none)"
        raise StatementFormatError(
            f"Could not identify required field(s): {', '.join(missing)}. "
            f"Detected columns: {col_list}. Please map the columns manually or check the file format.",
            missing_fields=missing,
            detected_columns=[str(c) for c in cols],
            detected_mapping={k: v for k, v in mapping.items() if v is not None},
            sheets=sheets,
            selected_sheet=selected_sheet,
            preview_rows=_preview_rows(df),
        )

    work = df.dropna(how="all").copy()
    total_non_empty = len(work)
    if total_non_empty == 0:
        raise ValueError("The uploaded file has no transaction rows.")

    parsed_dates = _parse_dates(work[dc])
    descriptions = work[xc].fillna("").astype(str).str.strip()
    date_raw_text = work[dc].fillna("").astype(str).str.strip()

    is_repeated_header = date_raw_text.str.lower().isin(DATE_COL_NAMES)
    is_summary = pd.Series(
        [_is_summary_row(d, dt) for d, dt in zip(descriptions, date_raw_text)],
        index=work.index,
    )
    if sc:
        status_vals = work[sc].fillna("").astype(str).str.strip().str.lower()
        is_failed = status_vals.isin(_FAILED_STATUSES)
    else:
        is_failed = pd.Series(False, index=work.index)

    out = pd.DataFrame(index=work.index)
    out["date"] = parsed_dates
    out["description"] = descriptions.replace("", "Unknown transaction")

    use_dc = bool(
        (dbc or crc)
        and (
            not ac
            or (
                column_mapping
                and (column_mapping.get("debit") or column_mapping.get("credit"))
                and not column_mapping.get("amount")
            )
        )
    )
    if not use_dc and ac:
        raw_series = pd.Series(_clean_numeric(work[ac]), index=work.index, dtype="float64")
        out["raw"] = raw_series
        out.loc[out["raw"] == 0, "raw"] = np.nan
    else:
        deb = pd.Series(_clean_numeric(work[dbc]), index=work.index, dtype="float64").fillna(0.0) if dbc else pd.Series(0.0, index=work.index)
        crd = pd.Series(_clean_numeric(work[crc]), index=work.index, dtype="float64").fillna(0.0) if crc else pd.Series(0.0, index=work.index)
        has_val = (deb.abs() > 0) | (crd.abs() > 0)
        out["raw"] = np.where(deb.abs() > 0, -deb.abs(), crd.abs())
        out.loc[~has_val, "raw"] = np.nan

    valid_mask = out["date"].notna() & out["raw"].notna() & ~is_repeated_header & ~is_summary & ~is_failed
    out = out.loc[valid_mask].copy()
    if out.empty:
        raise StatementFormatError(
            "Found the column headers, but no valid transaction rows with recognizable dates and non-zero amounts.",
            missing_fields=["Valid date/amount rows"],
            detected_columns=[str(c) for c in cols],
            detected_mapping={k: v for k, v in mapping.items() if v is not None},
            sheets=sheets,
            selected_sheet=selected_sheet,
            preview_rows=_preview_rows(df),
        )

    if use_dc:
        out["direction"] = np.where(out["raw"] < 0, "expense", "income")
        out["amount"] = out["raw"].abs()
    elif tc:
        typ = work.loc[out.index, tc].fillna("").astype(str).str.lower()

        def _dir_from_type(val: str, raw_amt: float) -> str:
            if any(w in val for w in ["debit", "expense", "withdraw", "dr", "paid", "sent"]):
                return "expense"
            if any(w in val for w in ["credit", "income", "deposit", "cr", "received", "refund"]):
                return "income"
            return "expense" if raw_amt < 0 else "income"

        out["direction"] = [_dir_from_type(t, r) for t, r in zip(typ, out["raw"])]
        out["amount"] = out["raw"].abs()
    elif ac:
        raw_txt = work.loc[out.index, ac].fillna("").astype(str).str.lower()
        has_dr = raw_txt.str.contains(r"\b(?:dr|debit)\b", regex=True)
        has_cr = raw_txt.str.contains(r"\b(?:cr|credit)\b", regex=True)
        out["direction"] = np.where(
            has_dr,
            "expense",
            np.where(has_cr, "income", np.where(out["raw"] < 0, "expense", "income")),
        )
        out["amount"] = out["raw"].abs()
    else:
        out["direction"] = np.where(out["raw"] < 0, "expense", "income")
        out["amount"] = out["raw"].abs()

    out["merchant"] = (
        out["description"]
        .str.replace(r"\b(ref|upi|txn|paid|payment)\b", "", case=False, regex=True)
        .str.replace(r"\d{6,}", "", regex=True)
        .str.replace(r"[^a-zA-Z ]", " ", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.title()
        .replace("", "Unknown")
    )
    if cc:
        given = work.loc[out.index, cc].fillna("").astype(str).tolist()
        out["category"] = [
            normalize_category_name(v) if any(ch.isalnum() for ch in v) else categorize(d)
            for v, d in zip(given, out["description"])
        ]
    else:
        out["category"] = out["description"].apply(categorize)

    ref_vals = work.loc[out.index, rc] if rc else [None] * len(out)
    out["reference_number"] = [
        _extract_reference(rv, desc) for rv, desc in zip(ref_vals, out["description"])
    ]
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")

    records = out[
        ["date", "description", "merchant", "amount", "direction", "category", "reference_number"]
    ].to_dict("records")
    total_income = round(float(out.loc[out["direction"] == "income", "amount"].sum()), 2)
    total_expense = round(float(out.loc[out["direction"] == "expense", "amount"].sum()), 2)
    skipped_rows = max(0, total_non_empty - len(records))

    return {
        "transactions": records,
        "imported_count": len(records),
        "skipped_rows": skipped_rows,
        "total_income": total_income,
        "total_expense": total_expense,
        "detected_format": _describe_format(file_kind, mapping),
        "detected_columns": [str(c) for c in cols],
        "column_mapping": {k: v for k, v in mapping.items() if v is not None},
        "sheets": sheets or [],
        "sheet_name": selected_sheet,
    }


def normalize_transactions(df: pd.DataFrame) -> list[dict[str, Any]]:
    return normalize_transactions_with_report(df)["transactions"]
