from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import format_inr, render_card_header, render_empty_state
from services import api_client

st.caption("Search, filter, inspect, and re-categorize imported transactions.")

try:
    rows = api_client.get_transactions()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load transactions")
    st.stop()

if not rows:
    render_empty_state()
    st.stop()

df = pd.DataFrame(rows)
df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")

with st.container(border=True):
    c1, c2, c3, c4 = st.columns([2, 1.2, 1.4, 1.2], vertical_alignment="bottom")
    with c1:
        query = st.text_input(
            "Search merchant, description, or reference",
            placeholder="e.g., Swiggy, Amazon, UPI...",
            key="tx_search",
        )
    with c2:
        dir_filter = st.segmented_control(
            "Direction",
            ["All", "Expense", "Income"],
            default="All",
            required=True,
            key="tx_dir_filter",
        )
    with c3:
        cats = sorted(df["category"].dropna().unique().tolist())
        selected_cats = st.multiselect(
            "Categories",
            cats,
            default=[],
            placeholder="All categories",
            key="tx_cat_filter",
        )
    with c4:
        csv_data = df[["date", "description", "merchant", "amount", "direction", "category"]].to_csv(index=False).encode("utf-8")
        st.download_button(
            "Export CSV",
            data=csv_data,
            file_name="whereismymoney_transactions.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

filtered = df.copy()
if query.strip():
    q = query.strip().lower()
    mask = (
        filtered["description"].fillna("").str.lower().str.contains(q, regex=False)
        | filtered["merchant"].fillna("").str.lower().str.contains(q, regex=False)
        | filtered.get("reference_number", pd.Series("", index=filtered.index)).fillna("").str.lower().str.contains(q, regex=False)
    )
    filtered = filtered.loc[mask]

if dir_filter == "Expense":
    filtered = filtered.loc[filtered["direction"] == "expense"]
elif dir_filter == "Income":
    filtered = filtered.loc[filtered["direction"] == "income"]

if selected_cats:
    filtered = filtered.loc[filtered["category"].isin(selected_cats)]

exp_sum = float(filtered.loc[filtered["direction"] == "expense", "amount"].sum())
inc_sum = float(filtered.loc[filtered["direction"] == "income", "amount"].sum())

with st.grid(4, gap="medium"):
    st.metric("Matching rows", f"{len(filtered):,}", border=True, height="stretch")
    st.metric("Filtered expenses", format_inr(exp_sum), border=True, height="stretch")
    st.metric("Filtered income", format_inr(inc_sum), border=True, height="stretch")
    st.metric("Filtered net", format_inr(inc_sum - exp_sum), border=True, height="stretch")

with st.container(border=True):
    render_card_header("Transactions ledger", "Sorted newest first")
    display_cols = [c for c in ["id", "date", "merchant", "category", "direction", "amount", "reference_number", "description"] if c in filtered.columns]
    st.dataframe(
        filtered[display_cols],
        hide_index=True,
        height=430,
        width="stretch",
        column_config={
            "id": st.column_config.NumberColumn("ID", width="small"),
            "amount": st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
            "direction": st.column_config.TextColumn("Type"),
            "reference_number": st.column_config.TextColumn("Ref / UTR"),
        },
        alt="Filtered transactions ledger",
    )

with st.expander("Update a transaction category", icon=":material/edit:"):
    if not filtered.empty:
        tx_options = {
            f"#{int(r['id'])} | {r['date']} | {r['merchant']} | ₹{float(r['amount']):,.2f}": int(r["id"])
            for _, r in filtered.head(100).iterrows()
        }
        c_left, c_mid, c_btn = st.columns([2.2, 1.4, 1], vertical_alignment="bottom")
        with c_left:
            picked_label = st.selectbox("Select transaction", list(tx_options.keys()), key="tx_edit_select")
        with c_mid:
            all_cat_choices = sorted(
                set(cats)
                | {"Food & Dining", "Transport", "Shopping", "Bills & Utilities", "Entertainment", "Health", "Income", "Groceries", "Rent", "Other"}
            )
            new_cat = st.selectbox("New category", all_cat_choices, key="tx_edit_cat")
        with c_btn:
            if st.button("Save category", type="primary", width="stretch", key="tx_edit_save"):
                try:
                    api_client.update_transaction_category(tx_options[picked_label], new_cat)
                    st.success("Category updated in SQLite.")
                    st.rerun()
                except api_client.ApiError as exc:
                    st.error(str(exc))
