import argparse
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


LOGGER = logging.getLogger(__name__)
DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"


def apply_migrations(
    db: sqlite3.Connection, migrations_dir: Path = DEFAULT_MIGRATIONS_DIR
) -> None:
    db.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
               version VARCHAR PRIMARY KEY,
               applied_at VARCHAR NOT NULL
           )"""
    )
    db.commit()

    for migration in sorted(migrations_dir.glob("*.sql")):
        version = migration.stem.split("_", maxsplit=1)[0]
        if db.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?", (version,)
        ).fetchone():
            continue
        try:
            db.executescript("BEGIN IMMEDIATE;\n" + migration.read_text(encoding="utf-8"))
            db.execute(
                "INSERT INTO schema_migrations VALUES (?, ?)",
                (version, datetime.now(timezone.utc).isoformat()),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        LOGGER.info("Applied schema migration %s", migration.name)


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply SQLite schema migrations")
    parser.add_argument("--database", type=Path, default=Path("output/orders.db"))
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(args.database)) as db:
        apply_migrations(db)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
