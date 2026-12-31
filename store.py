"""Saves and loads everything. The data lives outside this repo, in ~/FinanceTrackerData."""

import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

DATA_DIR = Path(os.environ.get("FINANCE_DATA_DIR", Path.home() / "FinanceTrackerData"))
DB_FILE = DATA_DIR / "finance.db"

TABLES = """
CREATE TABLE IF NOT EXISTS accounts (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    type     TEXT NOT NULL,
    currency TEXT NOT NULL,
    website  TEXT NOT NULL DEFAULT '',
    closed   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS balances (
    month      TEXT NOT NULL,                 -- like 2026-12
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    amount     REAL NOT NULL,
    PRIMARY KEY (month, account_id)
);
CREATE TABLE IF NOT EXISTS rates (
    month    TEXT NOT NULL,
    currency TEXT NOT NULL,
    per_usd  REAL NOT NULL,                   -- how much of the currency 1 USD buys
    as_of    TEXT NOT NULL,                   -- the day the rate is from, or 'manual'
    final    INTEGER NOT NULL,                -- 1 once it will no longer be updated
    PRIMARY KEY (month, currency)
);
CREATE TABLE IF NOT EXISTS settings (
    name  TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_FILE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(TABLES)
    return db


def read(sql, values=()):
    with closing(connect()) as db:
        return [dict(row) for row in db.execute(sql, values)]


def write(steps):
    """Run several (sql, values) steps together: either all of them happen or none do."""
    with closing(connect()) as db, db:
        for sql, values in steps:
            db.execute(sql, values)


def back_up():
    """Keep one copy of the data per day, taken before that day's first save."""
    folder = DATA_DIR / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / f"finance-{date.today()}.db"
    if DB_FILE.exists() and not copy.exists():
        with closing(connect()) as db, closing(sqlite3.connect(copy)) as target:
            db.backup(target)


# ---- settings ----

def setting(name, default):
    rows = read("SELECT value FROM settings WHERE name = ?", (name,))
    return rows[0]["value"] if rows else default


def save_setting(name, value):
    write([("INSERT OR REPLACE INTO settings VALUES (?,?)", (name, value))])


# ---- accounts ----

def accounts():
    return read("SELECT * FROM accounts ORDER BY id")


def months_saved_per_account():
    rows = read("SELECT account_id, COUNT(*) AS n FROM balances GROUP BY account_id")
    return {row["account_id"]: row["n"] for row in rows}


def add_account(details):
    back_up()
    write([("INSERT INTO accounts (name, type, currency, website) "
            "VALUES (:name, :type, :currency, :website)", details)])


def update_account(account_id, details):
    back_up()
    write([("UPDATE accounts SET name=:name, type=:type, currency=:currency, website=:website, "
            "closed=:closed WHERE id=:id", details | {"id": account_id})])


def delete_account(account_id):
    back_up()
    write([("DELETE FROM accounts WHERE id = ?", (account_id,))])


# ---- monthly balances ----

def saved_months():
    return [r["month"] for r in read("SELECT DISTINCT month FROM balances ORDER BY month")]


def balances(month):
    """Each account's balance for a month, along with the account's details."""
    return read(
        "SELECT a.*, b.amount FROM balances b JOIN accounts a ON a.id = b.account_id "
        "WHERE b.month = ? ORDER BY a.id", (month,))


def save_balances(month, amounts):
    """amounts maps account id to a number, or to None where the box was left blank."""
    back_up()
    steps = []
    for account_id, amount in amounts.items():
        if amount is None:
            steps.append(("DELETE FROM balances WHERE month=? AND account_id=?", (month, account_id)))
        else:
            steps.append(("INSERT OR REPLACE INTO balances VALUES (?,?,?)", (month, account_id, amount)))
    write(steps)


def everything():
    """Every balance ever saved, for the CSV download."""
    return read(
        "SELECT b.month, a.name, a.type, a.currency, b.amount, r.per_usd AS rate_per_usd "
        "FROM balances b JOIN accounts a ON a.id = b.account_id "
        "LEFT JOIN rates r ON r.month = b.month AND r.currency = a.currency "
        "ORDER BY b.month, a.id")


# ---- exchange rates ----

def rates(month):
    return {r["currency"]: r for r in read("SELECT * FROM rates WHERE month = ?", (month,))}


def save_rates(month, per_usd, as_of, final):
    write([("INSERT OR REPLACE INTO rates VALUES (?,?,?,?,?)",
            (month, currency, rate, as_of, int(final))) for currency, rate in per_usd.items()])


def clear_rates(month):
    write([("DELETE FROM rates WHERE month = ?", (month,))])
