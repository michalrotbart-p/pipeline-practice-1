import json
import logging
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from src import data_writer, pipeline
from src.migrations import apply_migrations


def _prepare_database(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        apply_migrations(connection)


def _write_batch(
    batch_dir: Path,
    *,
    order_amount: object = 10.0,
    order_updated_at: str = "2026-11-30T12:00:00Z",
    order_status: str = "completed",
    customer_email: str = "customer@example.com",
    customer_country: str = "United States",
    customer_updated_at: str = "2026-11-30T10:00:00Z",
    rate: float = 1.1,
    rate_updated_at: str = "2026-11-30T12:00:00Z",
) -> None:
    batch_dir.mkdir(parents=True)
    (batch_dir / "customers.csv").write_text(
        "customer_id,email,country,updated_at\n"
        f"C1,{customer_email},{customer_country},{customer_updated_at}\n",
        encoding="utf-8",
    )
    (batch_dir / "fx_rates.csv").write_text(
        "date,currency,usd_per_unit,updated_at\n"
        f"2026-11-30,EUR,{rate},{rate_updated_at}\n",
        encoding="utf-8",
    )
    order = {
        "order_id": "O1",
        "customer_id": "C1",
        "amount": order_amount,
        "currency": "EUR",
        "status": order_status,
        "created_at": "2026-11-30T11:00:00Z",
        "updated_at": order_updated_at,
    }
    (batch_dir / "orders.jsonl").write_text(
        json.dumps(order) + "\n", encoding="utf-8"
    )


def test_pipeline_processes_one_batch_and_keeps_newer_state(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data_dir = tmp_path / "raw"
    first_batch = data_dir / "2026-11-30"
    second_batch = data_dir / "2026-12-01"
    _write_batch(first_batch)
    _write_batch(
        second_batch,
        order_amount=20.0,
        order_updated_at="2026-12-01T12:00:00Z",
        customer_email="new@example.com",
        customer_country="France",
        customer_updated_at="2026-12-01T10:00:00Z",
        rate=1.2,
        rate_updated_at="2026-12-01T12:00:00Z",
    )
    database = tmp_path / "orders.db"
    _prepare_database(database)

    with caplog.at_level(logging.INFO, logger="src.pipeline"):
        pipeline.run_pipeline(data_dir, "2026-11-30", database)
    assert "orders_current: inserted=1 updated=0 unchanged=0 skipped=0" in caplog.text
    caplog.clear()

    with sqlite3.connect(database) as connection:
        first_result = connection.execute(
            "SELECT country, order_count, revenue_usd FROM daily_revenue"
        ).fetchall()
    with caplog.at_level(logging.INFO, logger="src.pipeline"):
        pipeline.run_pipeline(data_dir, "2026-12-01", database)
    assert "customers_current: inserted=0 updated=1 unchanged=0 skipped=0" in caplog.text
    assert "orders_current: inserted=0 updated=1 unchanged=0 skipped=0" in caplog.text
    assert "fx_rates: inserted=0 updated=1 unchanged=0 skipped=0" in caplog.text
    caplog.clear()

    with sqlite3.connect(database) as connection:
        second_result = connection.execute(
            "SELECT country, order_count, revenue_usd FROM daily_revenue"
        ).fetchall()
        current_order = connection.execute(
            "SELECT amount FROM orders_current WHERE order_id='O1'"
        ).fetchone()
        current_customer = connection.execute(
            "SELECT email, country FROM customers_current WHERE customer_id='C1'"
        ).fetchone()

    with caplog.at_level(logging.INFO, logger="src.pipeline"):
        pipeline.run_pipeline(data_dir, "2026-11-30", database)
    assert "orders_current: inserted=0 updated=0 unchanged=1 skipped=0" in caplog.text
    with sqlite3.connect(database) as connection:
        after_old_batch = connection.execute(
            "SELECT country, order_count, revenue_usd FROM daily_revenue"
        ).fetchall()

    assert first_result == [("US", 1, 11.0)]
    assert second_result == after_old_batch == [("FR", 1, 24.0)]
    assert current_order == (20.0,)
    assert current_customer == ("new@example.com", "FR")


def test_pipeline_removes_stale_summary_keys_after_upsert(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    batch_dir = data_dir / "2026-11-30"
    _write_batch(batch_dir)
    database = tmp_path / "orders.db"
    _prepare_database(database)

    pipeline.run_pipeline(data_dir, "2026-11-30", database)
    order = json.loads((batch_dir / "orders.jsonl").read_text(encoding="utf-8"))
    order["status"] = "cancelled"
    order["updated_at"] = "2026-12-01T12:00:00Z"
    (batch_dir / "orders.jsonl").write_text(
        json.dumps(order) + "\n", encoding="utf-8"
    )
    pipeline.run_pipeline(data_dir, "2026-11-30", database)

    with sqlite3.connect(database) as connection:
        daily_revenue = connection.execute("SELECT * FROM daily_revenue").fetchall()
        customer_summary = connection.execute(
            "SELECT total_orders, lifetime_revenue_usd FROM customer_summary"
        ).fetchall()

    assert daily_revenue == []
    assert customer_summary == [(0, 0.0)]


@pytest.mark.parametrize(
    ("amount", "expected"), [("10.0", 10.0), ("1,234.56", 1234.56)]
)
def test_numeric_string_order_amount_is_converted(
    tmp_path: Path, amount: str, expected: float
) -> None:
    data_dir = tmp_path / "raw"
    _write_batch(data_dir / "2026-11-30", order_amount=amount)
    database = tmp_path / "orders.db"
    _prepare_database(database)

    pipeline.run_pipeline(data_dir, "2026-11-30", database)
    with sqlite3.connect(database) as connection:
        saved_amount = connection.execute(
            "SELECT amount, typeof(amount) FROM orders_current"
        ).fetchone()

    assert saved_amount == (expected, "real")


def test_unparseable_order_amount_raises_with_row_context(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    _write_batch(data_dir / "2026-11-30", order_amount="not-a-number")
    database = tmp_path / "orders.db"
    _prepare_database(database)

    with pytest.raises(
        ValueError, match=r"orders\.jsonl:1: amount must be a number or numeric string"
    ):
        pipeline.run_pipeline(data_dir, "2026-11-30", database)


@pytest.mark.parametrize(
    ("filename", "contents", "message"),
    [
        (
            "customers.csv",
            "customer_id,email,country,updated_at\n"
            "C1,customer@example.com,United States\n",
            r"customers\.csv:2: updated_at must be a timestamp string",
        ),
        (
            "fx_rates.csv",
            "date,currency,usd_per_unit,updated_at\n"
            "2026-11-30,EUR,1.1\n",
            r"fx_rates\.csv:2: updated_at must be a timestamp string",
        ),
    ],
)
def test_csv_rows_with_wrong_field_types_raise_with_row_context(
    tmp_path: Path, filename: str, contents: str, message: str
) -> None:
    data_dir = tmp_path / "raw"
    batch_dir = data_dir / "2026-11-30"
    _write_batch(batch_dir)
    (batch_dir / filename).write_text(contents, encoding="utf-8")
    database = tmp_path / "orders.db"
    _prepare_database(database)

    with pytest.raises(ValueError, match=message):
        pipeline.run_pipeline(data_dir, "2026-11-30", database)


def test_pipeline_fails_when_database_schema_is_missing(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    _write_batch(data_dir / "2026-11-30")

    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        pipeline.run_pipeline(data_dir, "2026-11-30", tmp_path / "orders.db")


def test_cli_processes_only_the_selected_batch(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    _write_batch(data_dir / "2026-11-30")
    (data_dir / "2026-12-01").mkdir(parents=True)
    database = tmp_path / "orders.db"
    _prepare_database(database)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "src.pipeline",
            "--data-dir",
            str(data_dir),
            "--batch",
            "2026-11-30",
            "--database",
            str(database),
        ],
        check=True,
    )

    with sqlite3.connect(database) as connection:
        orders = connection.execute(
            "SELECT order_id FROM orders_current"
        ).fetchall()
    assert orders == [("O1",)]


def test_pipeline_closes_its_database_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "raw"
    _write_batch(data_dir / "2026-11-30")
    database = tmp_path / "orders.db"
    _prepare_database(database)
    real_connect = sqlite3.connect
    opened_connections: list[sqlite3.Connection] = []

    def tracking_connect(*args: object, **kwargs: object) -> sqlite3.Connection:
        connection = real_connect(*args, **kwargs)
        opened_connections.append(connection)
        return connection

    monkeypatch.setattr(pipeline.sqlite3, "connect", tracking_connect)
    pipeline.run_pipeline(data_dir, "2026-11-30", database)

    assert len(opened_connections) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed database"):
        opened_connections[0].execute("SELECT 1")


def test_file_rows_are_buffered_in_batches_of_5000() -> None:
    assert [len(batch) for batch in data_writer._batches(range(10_001))] == [
        5000,
        5000,
        1,
    ]
