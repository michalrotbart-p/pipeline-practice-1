import argparse
import logging
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from . import sql_queries
from .data_writer import load_customers, load_orders, load_rates, refresh_summaries


LOGGER = logging.getLogger(__name__)


def run_pipeline(data_dir: Path, batch: str, database_path: Path) -> None:
    try:
        date.fromisoformat(batch)
    except ValueError as error:
        raise ValueError(f"Batch must be an ISO date: {batch}") from error
    batch_dir = data_dir / batch
    if not batch_dir.is_dir():
        raise FileNotFoundError(f"Batch directory does not exist: {batch_dir}")
    database_path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(database_path)) as db:
        with db:
            db.execute(sql_queries.DELETE_BATCH_REJECTIONS, (batch,))
            customers = load_customers(db, batch, batch_dir / "customers.csv")
            orders = load_orders(db, batch, batch_dir / "orders.jsonl")
            rates = load_rates(db, batch, batch_dir / "fx_rates.csv")
            daily_count, customer_count = refresh_summaries(db)

    for table, counts in (
        ("customers_current", customers),
        ("orders_current", orders),
        ("fx_rates", rates),
    ):
        LOGGER.info(
            "%s: inserted=%d updated=%d unchanged=%d skipped=%d",
            table,
            counts.inserted,
            counts.updated,
            counts.unchanged,
            counts.skipped,
        )
    LOGGER.info(
        "Batch %s complete: daily_revenue=%d rows, customer_summary=%d rows",
        batch,
        daily_count,
        customer_count,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Load order batches into SQLite")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--batch", required=True, help="ISO date of one batch folder")
    parser.add_argument("--database", type=Path, default=Path("output/orders.db"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run_pipeline(args.data_dir, args.batch, args.database)


if __name__ == "__main__":
    main()
