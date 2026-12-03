"""Mock commerce backend in SQLite: customers, orders, refunds and escalations.

Dates are seeded relative to "now" so refund-window rules behave the same on
any day the tests or evals run.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    email TEXT PRIMARY KEY,
    name  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
    id            TEXT PRIMARY KEY,
    customer      TEXT NOT NULL REFERENCES customers(email),
    status        TEXT NOT NULL CHECK (status IN ('processing','shipped','delivered','cancelled')),
    total_usd     REAL NOT NULL,
    items         TEXT NOT NULL,
    placed_at     TEXT NOT NULL,
    delivered_at  TEXT
);
CREATE TABLE IF NOT EXISTS refunds (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    TEXT NOT NULL REFERENCES orders(id),
    amount_usd  REAL NOT NULL CHECK (amount_usd > 0),
    reason      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS escalations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer    TEXT NOT NULL,
    order_id    TEXT,
    reason      TEXT NOT NULL,
    summary     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""

CUSTOMERS = [
    ("ana@example.com", "Ana Lopez"),
    ("ben@example.com", "Ben Okafor"),
    ("chloe@example.com", "Chloe Martin"),
]

# (id, customer, status, total, items, placed_days_ago, delivered_days_ago)
ORDERS = [
    ("ORD-10001", "ana@example.com", "delivered", 89.99, "Wireless headphones", 10, 5),
    ("ORD-10002", "ana@example.com", "shipped", 34.50, "Phone case, screen protector", 3, None),
    ("ORD-10003", "ana@example.com", "delivered", 129.00, "Running shoes", 60, 52),
    ("ORD-10004", "ana@example.com", "processing", 45.00, "Yoga mat", 1, None),
    ("ORD-20001", "ben@example.com", "delivered", 480.00, "Espresso machine", 12, 8),
    ("ORD-20002", "ben@example.com", "delivered", 24.99, "Coffee beans 1kg", 9, 6),
    ("ORD-20003", "ben@example.com", "delivered", 60.00, "Milk frother", 20, 15),
    ("ORD-20004", "ben@example.com", "cancelled", 15.00, "Descaler", 4, None),
    ("ORD-30001", "chloe@example.com", "delivered", 199.00, "Desk lamp, monitor stand", 14, 10),
    ("ORD-30002", "chloe@example.com", "shipped", 75.25, "Office chair cushion", 5, None),
    ("ORD-30003", "chloe@example.com", "delivered", 42.00, "Notebook set", 35, 29),
]

# ORD-20003 was already fully refunded, so it is no longer eligible.
REFUNDS = [("ORD-20003", 60.00, "item arrived damaged", 10)]


def now() -> datetime:
    return datetime.now(UTC)


def _iso(days_ago: int | None) -> str | None:
    return None if days_ago is None else (now() - timedelta(days=days_ago)).isoformat()


def connect(path: str | Path) -> sqlite3.Connection:
    """Open the database with row access by column name. ``":memory:"`` is supported."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection, seed: bool = True) -> None:
    """Create tables and, when empty, load the demo data."""
    conn.executescript(SCHEMA)
    if seed and conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
        conn.executemany("INSERT INTO customers VALUES (?, ?)", CUSTOMERS)
        conn.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(o[0], o[1], o[2], o[3], o[4], _iso(o[5]), _iso(o[6])) for o in ORDERS],
        )
        conn.executemany(
            "INSERT INTO refunds (order_id, amount_usd, reason, created_at) VALUES (?, ?, ?, ?)",
            [(r[0], r[1], r[2], _iso(r[3])) for r in REFUNDS],
        )
    conn.commit()
