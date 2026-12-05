from __future__ import annotations

import pandas as pd
import streamlit as st

from components.ui import format_inr, render_card_header, render_empty_state
from services import api_client

st.caption(
    "Separates likely subscriptions, recurring bills, repeated P2P transfers, and uncertain patterns "
    "using interval cadence, amount consistency, and confidence scores."
)

try:
    txns = api_client.get_transactions()
    recurring = api_client.get_recurring()
except api_client.ApiError as exc:
    st.error(str(exc), title="Unable to load recurring analysis")
    st.stop()

if not txns:
    render_empty_state()
    st.stop()

if not recurring:
    st.info("No repeated payment patterns (2+ occurrences) were found in the uploaded transactions.")
    st.stop()

df = pd.DataFrame(recurring)
subs = df[df["classification"] == "Likely Subscription"]
bills = df[df["classification"] == "Recurring Bill"]
p2p = df[df["classification"] == "Repeated P2P Transfer"]

sub_monthly = float(subs["average_amount"].sum()) if not subs.empty else 0.0
bill_monthly = float(bills["average_amount"].sum()) if not bills.empty else 0.0

with st.grid(4, gap="medium"):
    st.metric("Likely subscriptions", f"{len(subs)}", delta=f"{format_inr(sub_monthly)}/cycle", border=True, height="stretch")
    st.metric("Recurring bills", f"{len(bills)}", delta=f"{format_inr(bill_monthly)}/cycle", border=True, height="stretch")
    st.metric("Repeated P2P transfers", f"{len(p2p)}", border=True, height="stretch")
    st.metric("Est. annual subs", format_inr(sub_monthly * 12), border=True, height="stretch")

classes = ["All"] + sorted(df["classification"].unique().tolist())
picked_class = st.segmented_control(
    "Classification filter",
    classes,
    default="All",
    required=True,
    key="rec_class_filter",
)
view_df = df if picked_class == "All" else df[df["classification"] == picked_class]

with st.container(border=True):
    render_card_header("Detected recurring payment patterns", "Ordered by confidence score and total spend")
    show_cols = [
        "merchant",
        "classification",
        "cadence",
        "payments",
        "average_amount",
        "total_spent",
        "confidence_score",
        "last_paid",
        "next_expected",
        "reason",
    ]
    st.dataframe(
        view_df[show_cols],
        hide_index=True,
        width="stretch",
        column_config={
            "average_amount": st.column_config.NumberColumn("Avg (₹)", format="₹%.2f"),
            "total_spent": st.column_config.NumberColumn("Total (₹)", format="₹%.2f"),
            "confidence_score": st.column_config.ProgressColumn("Confidence", min_value=0.0, max_value=1.0, format="%.2f"),
        },
        alt="Recurring payments and subscriptions table",
    )

with st.container(border=True):
    render_card_header("Create a review reminder", "Track a subscription or recurring bill cancellation/review")
    c1, c2, c3 = st.columns([2, 1.2, 1], vertical_alignment="bottom")
    with c1:
        picked_merchant = st.selectbox(
            "Merchant to review",
            df["merchant"].tolist(),
            key="rec_rem_merchant",
        )
    with c2:
        due = st.text_input("Due date / timeframe", value="In 7 days", key="rec_rem_due")
    with c3:
        if st.button("Add reminder", type="primary", icon=":material/alarm_add:", width="stretch", key="rec_rem_btn"):
            row = df[df["merchant"] == picked_merchant].iloc[0]
            try:
                api_client.save_reminder(
                    f"Review {picked_merchant} ({row['classification']})",
                    due,
                    f"Avg ₹{row['average_amount']:,.2f} ({row['cadence']}, confidence {row['confidence_score']:.2f}).",
                )
                st.success(f"Reminder saved for {picked_merchant}.")
                st.rerun()
            except api_client.ApiError as exc:
                st.error(str(exc))
