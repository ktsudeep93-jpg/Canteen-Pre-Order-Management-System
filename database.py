"""SQLite persistence and business rules for the canteen pre-order app."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator


DB_PATH = Path(__file__).resolve().parent / "canteen.db"
CATEGORIES = ("Meals", "Snacks", "Beverages", "Desserts")
ORDER_STATUSES = ("Placed", "Preparing", "Ready", "Completed", "Cancelled")
SEED_ITEMS = (
    ("Masala Dosa", "Meals", 55.0),
    ("Veg Pulao", "Meals", 70.0),
    ("Samosa", "Snacks", 20.0),
    ("Filter Coffee", "Beverages", 18.0),
    ("Fresh Lime Soda", "Beverages", 35.0),
    ("Gulab Jamun", "Desserts", 30.0),
)


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database() -> None:
    """Create the required tables and add a starter menu on first launch."""
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS menu_items (
                item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                category TEXT NOT NULL,
                price REAL NOT NULL CHECK(price > 0),
                availability INTEGER NOT NULL DEFAULT 1 CHECK(availability IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                usn TEXT NOT NULL,
                order_date TEXT NOT NULL,
                total_amount REAL NOT NULL CHECK(total_amount >= 0),
                status TEXT NOT NULL DEFAULT 'Placed'
                    CHECK(status IN ('Placed', 'Preparing', 'Ready', 'Completed', 'Cancelled'))
            );

            CREATE TABLE IF NOT EXISTS order_items (
                order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
                item_id INTEGER NOT NULL REFERENCES menu_items(item_id),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                item_price REAL NOT NULL CHECK(item_price > 0)
            );
            """
        )
        existing_count = connection.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0]
        if existing_count == 0:
            connection.executemany(
                "INSERT INTO menu_items (item_name, category, price, availability) VALUES (?, ?, ?, 1)",
                SEED_ITEMS,
            )


def get_menu_items(available_only: bool = False) -> list[dict[str, Any]]:
    sql = "SELECT item_id, item_name, category, price, availability FROM menu_items"
    if available_only:
        sql += " WHERE availability = 1"
    sql += " ORDER BY category, item_name"
    with connect() as connection:
        return [dict(row) for row in connection.execute(sql).fetchall()]


def add_menu_item(name: str, category: str, price: float, availability: bool = True) -> int:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Enter a name for the menu item.")
    if category not in CATEGORIES:
        raise ValueError("Choose one of the listed menu categories.")
    if price <= 0:
        raise ValueError("Price must be greater than zero.")
    try:
        with connect() as connection:
            cursor = connection.execute(
                "INSERT INTO menu_items (item_name, category, price, availability) VALUES (?, ?, ?, ?)",
                (clean_name, category, float(price), int(availability)),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError("A menu item with that name already exists.") from exc


def set_item_availability(item_id: int, available: bool) -> None:
    with connect() as connection:
        cursor = connection.execute(
            "UPDATE menu_items SET availability = ? WHERE item_id = ?",
            (int(available), item_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("Menu item was not found.")


def create_order(customer_name: str, usn: str, quantities: dict[int, int]) -> tuple[int, float]:
    clean_name = customer_name.strip()
    clean_usn = usn.strip().upper()
    if not clean_name:
        raise ValueError("Enter the student name.")
    if not clean_usn:
        raise ValueError("Enter the student USN.")
    selected = {int(item_id): int(qty) for item_id, qty in quantities.items() if int(qty) > 0}
    if not selected:
        raise ValueError("Choose at least one menu item.")

    with connect() as connection:
        item_rows: dict[int, sqlite3.Row] = {}
        for item_id in selected:
            row = connection.execute(
                "SELECT item_id, price FROM menu_items WHERE item_id = ? AND availability = 1",
                (item_id,),
            ).fetchone()
            if row is None:
                raise ValueError("One selected item is no longer available. Refresh the menu and try again.")
            item_rows[item_id] = row
        total = round(sum(float(item_rows[item_id]["price"]) * qty for item_id, qty in selected.items()), 2)
        order_date = datetime.now().astimezone().isoformat(timespec="seconds")
        cursor = connection.execute(
            "INSERT INTO orders (customer_name, usn, order_date, total_amount, status) VALUES (?, ?, ?, ?, 'Placed')",
            (clean_name, clean_usn, order_date, total),
        )
        order_id = int(cursor.lastrowid)
        connection.executemany(
            "INSERT INTO order_items (order_id, item_id, quantity, item_price) VALUES (?, ?, ?, ?)",
            [
                (order_id, item_id, qty, float(item_rows[item_id]["price"]))
                for item_id, qty in selected.items()
            ],
        )
    return order_id, total


def get_orders(day: str) -> list[dict[str, Any]]:
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT o.order_id, o.customer_name, o.usn, o.order_date, o.total_amount, o.status,
                   COALESCE(SUM(oi.quantity), 0) AS item_count
            FROM orders AS o
            LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
            WHERE date(o.order_date, 'localtime') = ?
            GROUP BY o.order_id
            ORDER BY o.order_date DESC, o.order_id DESC
            """,
            (day,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_order_export_rows(day: str) -> list[dict[str, Any]]:
    """Return one flat CSV-ready row per ordered menu item for a local date."""
    with connect() as connection:
        rows = connection.execute(
            """
            SELECT o.order_id, o.customer_name, o.usn, o.order_date, o.status,
                   o.total_amount, mi.item_name, oi.quantity, oi.item_price,
                   ROUND(oi.quantity * oi.item_price, 2) AS line_total
            FROM orders AS o
            JOIN order_items AS oi ON oi.order_id = o.order_id
            JOIN menu_items AS mi ON mi.item_id = oi.item_id
            WHERE date(o.order_date, 'localtime') = ?
            ORDER BY o.order_date, o.order_id, mi.item_name
            """,
            (day,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_order_details(order_id: int) -> dict[str, Any] | None:
    with connect() as connection:
        order = connection.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if order is None:
            return None
        items = connection.execute(
            """
            SELECT oi.item_id, mi.item_name, oi.quantity, oi.item_price
            FROM order_items AS oi JOIN menu_items AS mi ON mi.item_id = oi.item_id
            WHERE oi.order_id = ? ORDER BY mi.item_name
            """,
            (order_id,),
        ).fetchall()
        return {"order": dict(order), "items": [dict(row) for row in items]}


def update_order_status(order_id: int, status: str) -> None:
    if status not in ORDER_STATUSES:
        raise ValueError("Choose a valid order status.")
    with connect() as connection:
        cursor = connection.execute("UPDATE orders SET status = ? WHERE order_id = ?", (status, order_id))
        if cursor.rowcount == 0:
            raise ValueError("Order was not found.")


def get_daily_summary(day: str) -> dict[str, Any]:
    with connect() as connection:
        order_count = connection.execute(
            "SELECT COUNT(*) FROM orders WHERE date(order_date, 'localtime') = ?", (day,)
        ).fetchone()[0]
        sales_total = connection.execute(
            "SELECT COALESCE(SUM(total_amount), 0) FROM orders "
            "WHERE date(order_date, 'localtime') = ? AND status = 'Completed'",
            (day,),
        ).fetchone()[0]
        item_count = connection.execute(
            """
            SELECT COALESCE(SUM(oi.quantity), 0)
            FROM order_items AS oi JOIN orders AS o ON o.order_id = oi.order_id
            WHERE date(o.order_date, 'localtime') = ? AND o.status != 'Cancelled'
            """,
            (day,),
        ).fetchone()[0]
        status_rows = connection.execute(
            "SELECT status, COUNT(*) AS count FROM orders "
            "WHERE date(order_date, 'localtime') = ? GROUP BY status ORDER BY status",
            (day,),
        ).fetchall()
    return {
        "order_count": int(order_count),
        "sales_total": float(sales_total),
        "item_count": int(item_count),
        "status_counts": {row["status"]: int(row["count"]) for row in status_rows},
    }

