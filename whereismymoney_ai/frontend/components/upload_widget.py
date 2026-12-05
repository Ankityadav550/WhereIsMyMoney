from __future__ import annotations

import streamlit as st

from components.ui import format_inr
from services import api_client


def _handle_upload(
    file_obj: st.runtime.uploaded_file_manager.UploadedFile,
    *,
    mapping: dict[str, str] | None = None,
    sheet_name: str | None = None,
    mode: str | None = None,
) -> None:
    try:
        res = api_client.upload_statement(
            file_obj.name,
            file_obj.getvalue(),
            mapping=mapping,
            sheet_name=sheet_name,
            mode=mode,
        )
        st.session_state["upload_summary"] = res
        st.session_state.pop("upload_error_info", None)
        st.session_state.pop("active_investigation", None)
        st.rerun()
    except api_client.ApiError as exc:
        if exc.payload:
            st.session_state["upload_error_info"] = exc.payload
        else:
            st.session_state["upload_error_info"] = {"detail": str(exc)}
        st.session_state.pop("upload_summary", None)


def render_sidebar_uploader() -> None:
    """Render statement upload, import summary, and column-mapping fallback in the sidebar."""
    st.markdown("**Statement import**")
    f = st.file_uploader(
        "Upload statement (CSV, Excel, PDF)",
        type=["csv", "xlsx", "xls", "pdf"],
        key="sidebar_statement_uploader",
    )
    import_mode = st.segmented_control(
        "Import mode",
        ["replace", "append"],
        default="replace",
        format_func=lambda x: "Replace" if x == "replace" else "Append (skip dupes)",
        key="sidebar_import_mode",
        help="Replace clears existing transactions; Append keeps existing data and skips duplicate rows.",
    )

    file_sig = (f.name, len(f.getvalue())) if f is not None else None
    if file_sig != st.session_state.get("last_file_sig"):
        st.session_state["last_file_sig"] = file_sig
        st.session_state.pop("upload_error_info", None)

    if st.button(
        "Import statement",
        icon=":material/upload:",
        type="primary",
        width="stretch",
        disabled=f is None,
        key="sidebar_import_btn",
    ):
        assert f is not None
        _handle_upload(f, mode=import_mode or "replace")

    summary = st.session_state.get("upload_summary")
    if summary:
        dup_note = (
            f"\n- **Duplicates skipped:** {summary.get('duplicate_skipped', 0)}"
            if summary.get("import_mode") == "append"
            else ""
        )
        sheet_note = f" ({summary['sheet_name']})" if summary.get("sheet_name") else ""
        st.success(
            f"Imported **{summary.get('imported_count', summary.get('count', 0))}** transactions "
            f"(skipped **{summary.get('skipped_rows', 0)}** rows)\n\n"
            f"- **Format:** {summary.get('detected_format', 'Unknown')}{sheet_note}\n"
            f"- **Income:** {format_inr(summary.get('total_income', 0), 2)}\n"
            f"- **Expenses:** {format_inr(summary.get('total_expense', 0), 2)}"
            f"{dup_note}",
            title="Statement imported",
        )

    err_info = st.session_state.get("upload_error_info")
    if err_info and f is not None:
        st.error(err_info.get("detail", "Import failed."), title="Format detection issue")
        sheets = err_info.get("sheets") or []
        selected_sheet = err_info.get("selected_sheet")
        if len(sheets) > 1:
            idx = sheets.index(selected_sheet) if selected_sheet in sheets else 0
            chosen_sheet = st.selectbox("Excel sheet", sheets, index=idx, key="sidebar_sheet_pick")
            if st.button("Load selected sheet", width="stretch", key="sidebar_sheet_btn"):
                try:
                    insp = api_client.inspect_statement(f.name, f.getvalue(), sheet_name=chosen_sheet)
                    err_info.update(
                        {
                            "detected_columns": insp.get("detected_columns", []),
                            "detected_mapping": insp.get("detected_mapping", {}),
                            "selected_sheet": insp.get("selected_sheet"),
                            "preview_rows": insp.get("preview_rows", []),
                        }
                    )
                    st.session_state["upload_error_info"] = err_info
                    st.rerun()
                except api_client.ApiError as exc:
                    st.error(str(exc))
        else:
            chosen_sheet = selected_sheet

        cols = err_info.get("detected_columns") or []
        if cols:
            st.caption("Detected columns: " + ", ".join(cols))
            auto_map = err_info.get("detected_mapping") or {}
            opts = ["(None)"] + cols

            def _pick(label: str, field_key: str) -> str | None:
                cur = auto_map.get(field_key)
                idx = opts.index(cur) if cur in opts else 0
                val = st.selectbox(label, opts, index=idx, key=f"map_{field_key}")
                return None if val == "(None)" else val

            with st.expander("Manual column mapping", expanded=True):
                m_date = _pick("Date column", "date")
                m_desc = _pick("Description column", "description")
                m_amt = _pick("Amount column (single)", "amount")
                m_deb = _pick("Debit column", "debit")
                m_crd = _pick("Credit column", "credit")
                m_type = _pick("Transaction type column", "type")
                if st.button(
                    "Import with mapped columns",
                    type="primary",
                    width="stretch",
                    key="sidebar_manual_import_btn",
                ):
                    manual_map = {
                        k: v
                        for k, v in {
                            "date": m_date,
                            "description": m_desc,
                            "amount": m_amt,
                            "debit": m_deb,
                            "credit": m_crd,
                            "type": m_type,
                        }.items()
                        if v
                    }
                    _handle_upload(
                        f,
                        mapping=manual_map,
                        sheet_name=chosen_sheet,
                        mode=import_mode or "replace",
                    )
