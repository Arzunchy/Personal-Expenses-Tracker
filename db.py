import sqlite3
import pandas as pd
from datetime import date

DB_PATH = "expenses.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    """Create tables if they don't exist."""
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            amount      REAL    NOT NULL,
            category    TEXT    NOT NULL,
            description TEXT,
            date        TEXT    NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            category    TEXT PRIMARY KEY,
            monthly_limit REAL NOT NULL
        )
    """)

    conn.commit()
    conn.close()

# ── Expenses ──────────────────────────────────────────────

def add_expense(amount: float, category: str, description: str, exp_date: str):
    conn = get_connection()
    conn.execute(
        "INSERT INTO expenses (amount, category, description, date) VALUES (?, ?, ?, ?)",
        (amount, category, description, exp_date)
    )
    conn.commit()
    conn.close()

def get_expenses(month: str = None, category: str = None) -> pd.DataFrame:
    """Return expenses filtered by optional month (YYYY-MM) and/or category."""
    conn = get_connection()
    query = "SELECT * FROM expenses WHERE 1=1"
    params = []

    if month:
        query += " AND strftime('%Y-%m', date) = ?"
        params.append(month)
    if category and category != "All":
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY date DESC"
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

def delete_expense(expense_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()

def get_spending_by_category(month: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT category, SUM(amount) as total
           FROM expenses
           WHERE strftime('%Y-%m', date) = ?
           GROUP BY category""",
        conn, params=[month]
    )
    conn.close()
    return df

def get_daily_spending(month: str) -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        """SELECT date, SUM(amount) as total
           FROM expenses
           WHERE strftime('%Y-%m', date) = ?
           GROUP BY date
           ORDER BY date""",
        conn, params=[month]
    )
    conn.close()
    return df

# ── Budgets ───────────────────────────────────────────────

def set_budget(category: str, limit: float):
    conn = get_connection()
    conn.execute(
        "INSERT INTO budgets (category, monthly_limit) VALUES (?, ?) "
        "ON CONFLICT(category) DO UPDATE SET monthly_limit = excluded.monthly_limit",
        (category, limit)
    )
    conn.commit()
    conn.close()

def get_budgets() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM budgets", conn)
    conn.close()
    return df
