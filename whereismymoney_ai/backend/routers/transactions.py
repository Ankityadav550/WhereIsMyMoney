from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from backend import config, database as db
from backend.deps import get_current_user
from backend.ingestion import (
    StatementFormatError,
    inspect_statement_file,
    load_statement_file,
    normalize_transactions_with_report,
)
from backend.schemas import TransactionCategoryUpdate

logger = config.get_logger("whereismymoney.transactions")
router = APIRouter(tags=["Transactions"])


async def _read_bounded_upload(file: UploadFile) -> bytes:
    max_bytes = config.get_max_upload_bytes()
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        max_mb = max(1, max_bytes // (1024 * 1024))
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds the {max_mb} MB size limit.",
        )
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    return raw


@router.post("/transactions/inspect")
async def inspect_upload(
    file: UploadFile = File(...),
    sheet_name: str | None = Form(None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _ = current_user
    try:
        raw = await _read_bounded_upload(file)
        return inspect_statement_file(raw, file.filename or "", sheet_name=sheet_name or None)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/transactions/upload")
async def upload(
    file: UploadFile = File(...),
    mapping: str | None = Form(None),
    sheet_name: str | None = Form(None),
    mode: str | None = Form(None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Any:
    uid = int(current_user["id"])
    try:
        raw = await _read_bounded_upload(file)
        parsed_mapping = json.loads(mapping) if mapping else None
        df, file_kind, sheets, selected_sheet = load_statement_file(
            raw, file.filename or "", sheet_name=sheet_name or None
        )
        result = normalize_transactions_with_report(
            df,
            column_mapping=parsed_mapping,
            file_kind=file_kind,
            sheets=sheets,
            selected_sheet=selected_sheet,
        )

        import_mode = (mode or db.get_settings(uid).get("import_mode") or "replace").lower()
        duplicate_skipped = 0
        if import_mode == "append":
            inserted_count, duplicate_skipped = db.append_transactions(result["transactions"], uid)
        else:
            inserted_count = db.replace_transactions(result["transactions"], uid)

        db.record_import_history(
            user_id=uid,
            filename=file.filename or "statement",
            detected_format=result["detected_format"],
            sheet_name=result["sheet_name"],
            imported_count=inserted_count,
            skipped_rows=result["skipped_rows"],
            duplicate_skipped=duplicate_skipped,
            total_income=result["total_income"],
            total_expense=result["total_expense"],
        )
        db.add_action(
            "import",
            f"Imported {inserted_count} transaction(s) from {file.filename or 'statement'} ({result['detected_format']})",
            user_id=uid,
        )
        logger.info(
            "User %s imported %s transactions (skipped=%s, dup_skipped=%s) from %s",
            uid,
            inserted_count,
            result["skipped_rows"],
            duplicate_skipped,
            file.filename,
        )

        return {
            "message": "Transactions imported successfully",
            "count": inserted_count,
            "imported_count": inserted_count,
            "parsed_count": result["imported_count"],
            "skipped_rows": result["skipped_rows"],
            "duplicate_skipped": duplicate_skipped,
            "import_mode": import_mode,
            "total_income": result["total_income"],
            "total_expense": result["total_expense"],
            "detected_format": result["detected_format"],
            "detected_columns": result["detected_columns"],
            "column_mapping": result["column_mapping"],
            "sheets": result["sheets"],
            "sheet_name": result["sheet_name"],
        }
    except StatementFormatError as exc:
        return JSONResponse(
            status_code=400,
            content={
                "detail": exc.message,
                "missing_fields": exc.missing_fields,
                "detected_columns": exc.detected_columns,
                "detected_mapping": exc.detected_mapping,
                "sheets": exc.sheets,
                "selected_sheet": exc.selected_sheet,
                "preview_rows": exc.preview_rows,
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Statement upload failed for user %s: %s", uid, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/transactions")
def transactions(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_transactions(int(current_user["id"]))


@router.patch("/transactions/{tx_id}/category")
def patch_transaction_category(
    tx_id: int,
    req: TransactionCategoryUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    if not db.update_transaction_category(tx_id, req.category, int(current_user["id"])):
        raise HTTPException(status_code=404, detail=f"Transaction #{tx_id} not found.")
    return {"id": tx_id, "category": req.category, "status": "updated"}


@router.get("/transactions/imports")
def import_history(current_user: dict[str, Any] = Depends(get_current_user)) -> list[dict[str, Any]]:
    return db.get_table("import_history", int(current_user["id"]))
