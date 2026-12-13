import sqlite3

from src.migrations import apply_migrations


def test_migrations_create_tables_and_are_idempotent() -> None:
    with sqlite3.connect(":memory:") as db:
        apply_migrations(db)
        apply_migrations(db)

        tables = {
            row[0]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        versions = db.execute(
            "SELECT version FROM schema_migrations"
        ).fetchall()
        fx_columns = {
            row[1] for row in db.execute("PRAGMA table_info(fx_rates)")
        }

    assert {
        "customers",
        "orders",
        "fx_rates",
        "customers_current",
        "orders_current",
        "rejected_records",
        "daily_revenue",
        "customer_summary",
    }.issubset(tables)
    assert versions == [("001",), ("002",)]
    assert "updated_at" in fx_columns
