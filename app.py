import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date, datetime
import io

import db

# ── Page config ───────────────────────────────────────────

st.set_page_config(
    page_title="Expense Tracker",
    page_icon="💰",
    layout="wide"
)

db.init_db()

CATEGORIES = ["Food", "Transport", "Shopping", "Entertainment", "Health", "Utilities", "Education", "Other"]

# ── Helpers ───────────────────────────────────────────────

def current_month() -> str:
    return date.today().strftime("%Y-%m")

def format_month_label(ym: str) -> str:
    return datetime.strptime(ym, "%Y-%m").strftime("%B %Y")

def check_budget_alerts(month: str):
    spending = db.get_spending_by_category(month)
    budgets  = db.get_budgets()
    if spending.empty or budgets.empty:
        return
    merged = spending.merge(budgets, on="category", how="inner")
    for _, row in merged.iterrows():
        pct = row["total"] / row["monthly_limit"]
        if pct >= 1.0:
            st.error(f"🚨 **{row['category']}**: Budget exceeded! "
                     f"Spent ₹{row['total']:,.0f} of ₹{row['monthly_limit']:,.0f}")
        elif pct >= 0.8:
            st.warning(f"⚠️ **{row['category']}**: {pct*100:.0f}% of budget used "
                       f"(₹{row['total']:,.0f} / ₹{row['monthly_limit']:,.0f})")

# ── Sidebar ───────────────────────────────────────────────

with st.sidebar:
    st.title("💰 Expense Tracker")
    st.markdown("---")
    selected_month = st.selectbox(
        "View month",
        options=[current_month()],          # extend later with history
        format_func=format_month_label
    )
    st.markdown("---")
    page = st.radio("Navigate", ["📊 Dashboard", "➕ Add Expense", "📋 All Expenses", "🎯 Budgets"])

# ── Budget alerts (always visible) ───────────────────────

check_budget_alerts(selected_month)

# ══════════════════════════════════════════════════════════
# PAGE: Dashboard
# ══════════════════════════════════════════════════════════

if page == "📊 Dashboard":
    st.header(f"Dashboard -- {format_month_label(selected_month)}")

    spending_by_cat = db.get_spending_by_category(selected_month)
    daily_spending  = db.get_daily_spending(selected_month)
    all_expenses    = db.get_expenses(month=selected_month)

    total_spent = all_expenses["amount"].sum() if not all_expenses.empty else 0
    budgets_df  = db.get_budgets()
    total_budget = budgets_df["monthly_limit"].sum() if not budgets_df.empty else 0

    # ── Metric cards
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Spent", f"₹{total_spent:,.0f}")
    c2.metric("Total Budget", f"₹{total_budget:,.0f}" if total_budget else "Not set")
    c3.metric("Remaining", f"₹{total_budget - total_spent:,.0f}" if total_budget else "—")
    c4.metric("Transactions", len(all_expenses))

    st.markdown("---")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Spending by category")
        if not spending_by_cat.empty:
            fig = px.bar(
                spending_by_cat, x="category", y="total",
                color="category",
                labels={"total": "Amount (₹)", "category": ""},
                color_discrete_sequence=px.colors.qualitative.Pastel
            )
            fig.update_layout(showlegend=False, margin=dict(t=20, b=0))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No expenses this month yet.")

    with col2:
        st.subheader("Daily spending trend")
        if not daily_spending.empty:
            fig2 = px.line(
                daily_spending, x="date", y="total",
                markers=True,
                labels={"total": "Amount (₹)", "date": "Date"},
                color_discrete_sequence=["#7F77DD"]
            )
            fig2.update_layout(margin=dict(t=20, b=0))
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No daily data yet.")

    # ── Budget progress bars
    if not budgets_df.empty and not spending_by_cat.empty:
        st.markdown("---")
        st.subheader("Budget progress")
        merged = spending_by_cat.merge(budgets_df, on="category", how="right").fillna(0)
        for _, row in merged.iterrows():
            pct = min(row["total"] / row["monthly_limit"], 1.0)
            color = "normal" if pct < 0.8 else ("off" if pct < 1.0 else "inverse")
            st.markdown(f"**{row['category']}** — ₹{row['total']:,.0f} / ₹{row['monthly_limit']:,.0f}")
            st.progress(pct)

# ══════════════════════════════════════════════════════════
# PAGE: Add Expense
# ══════════════════════════════════════════════════════════

elif page == "➕ Add Expense":
    st.header("Add New Expense")

    with st.form("add_expense_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            amount   = st.number_input("Amount (₹)", min_value=0.01, step=1.0, format="%.2f")
            category = st.selectbox("Category", CATEGORIES)
        with col2:
            exp_date = st.date_input("Date", value=date.today())
            desc     = st.text_input("Description (optional)", placeholder="e.g. Lunch at Dominos")

        submitted = st.form_submit_button("➕ Add Expense", use_container_width=True)
        if submitted:
            db.add_expense(amount, category, desc, str(exp_date))
            st.success(f"✅ Added ₹{amount:,.2f} under **{category}** on {exp_date}")

# ══════════════════════════════════════════════════════════
# PAGE: All Expenses
# ══════════════════════════════════════════════════════════

elif page == "📋 All Expenses":
    st.header("All Expenses")

    col1, col2 = st.columns([2, 1])
    with col1:
        filter_cat = st.selectbox("Filter by category", ["All"] + CATEGORIES)
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)

    df = db.get_expenses(month=selected_month, category=filter_cat)

    if df.empty:
        st.info("No expenses found for the selected filters.")
    else:
        # CSV export
        csv_bytes = df.to_csv(index=False).encode()
        st.download_button(
            "⬇️ Export to CSV",
            data=csv_bytes,
            file_name=f"expenses_{selected_month}.csv",
            mime="text/csv"
        )

        st.dataframe(
            df[["id", "date", "category", "description", "amount"]],
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")
        st.subheader("Delete an expense")
        del_id = st.number_input("Enter Expense ID to delete", min_value=1, step=1)
        if st.button("🗑️ Delete", type="secondary"):
            db.delete_expense(int(del_id))
            st.success(f"Deleted expense ID {del_id}")
            st.rerun()

# ══════════════════════════════════════════════════════════
# PAGE: Budgets
# ══════════════════════════════════════════════════════════

elif page == "🎯 Budgets":
    st.header("Set Monthly Budgets")
    st.caption("Budgets apply to the current and all future months.")

    budgets_df = db.get_budgets()

    with st.form("budget_form", clear_on_submit=True):
        cat    = st.selectbox("Category", CATEGORIES)
        limit  = st.number_input("Monthly limit (₹)", min_value=1.0, step=100.0, format="%.0f")
        if st.form_submit_button("💾 Save Budget", use_container_width=True):
            db.set_budget(cat, limit)
            st.success(f"Budget for **{cat}** set to ₹{limit:,.0f}/month")

    if not budgets_df.empty:
        st.markdown("---")
        st.subheader("Current budgets")
        st.dataframe(budgets_df, use_container_width=True, hide_index=True)
