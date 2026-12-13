import csv
import json
import sqlite3
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, TypeVar

from . import schemas, sql_queries


RECORDS_PER_BATCH = 5000
T = TypeVar("T")
SourceRow = tuple[int, str, dict[str, Any]]
Rejection = tuple[str, str, str, str, str | None]
Parser = Callable[[dict[str, Any], Path, int], schemas.ParsedRow]


@dataclass
class WriteCounts:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped: int = 0

    def add(self, other: "WriteCounts") -> None:
        self.inserted += other.inserted
        self.updated += other.updated
        self.unchanged += other.unchanged
        self.skipped += other.skipped


def _batches(records: Iterable[T]) -> Iterator[list[T]]:
    iterator = iter(records)
    while batch := list(islice(iterator, RECORDS_PER_BATCH)):
        yield batch


def _csv_records(rows: csv.DictReader) -> Iterator[SourceRow]:
    for line, row in enumerate(rows, start=2):
        yield line, str(row), row


def _json_records(file: Any, path: Path) -> Iterator[SourceRow]:
    for line, raw in enumerate(file, start=1):
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path}:{line}: invalid JSON") from error
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line}: order must be a JSON object")
        yield line, raw.rstrip(), row


def _existing_timestamps(
    db: sqlite3.Connection,
    query: str,
    keys: list[tuple[Any, ...]],
) -> dict[tuple[Any, ...], str]:
    existing = {}
    for offset in range(0, len(keys), 400):
        key_batch = keys[offset : offset + 400]
        if len(key_batch[0]) == 1:
            placeholders = ", ".join("?" for _ in key_batch)
        else:
            key_width = len(key_batch[0])
            placeholders = ", ".join(
                f"({', '.join('?' for _ in range(key_width))})"
                for _ in key_batch
            )
        parameters = tuple(value for key in key_batch for value in key)
        for row in db.execute(
            query.format(placeholders=placeholders), parameters
        ):
            existing[tuple(row[:-1])] = row[-1]
    return existing


def _count_upsert_outcomes(
    db: sqlite3.Connection,
    values: list[tuple[Any, ...]],
    existing_query: str,
    key_indexes: tuple[int, ...],
    updated_at_index: int,
) -> WriteCounts:
    keys = list(
        dict.fromkeys(tuple(row[index] for index in key_indexes) for row in values)
    )
    current = _existing_timestamps(db, existing_query, keys)
    counts = WriteCounts()
    for row in values:
        key = tuple(row[index] for index in key_indexes)
        updated_at = row[updated_at_index]
        if key not in current:
            counts.inserted += 1
            current[key] = updated_at
        elif updated_at > current[key]:
            counts.updated += 1
            current[key] = updated_at
        else:
            counts.unchanged += 1
    return counts


def _load_records(
    db: sqlite3.Connection,
    batch: str,
    path: Path,
    records: Iterable[SourceRow],
    parse: Parser,
    query: str,
    existing_query: str,
    key_indexes: tuple[int, ...],
    updated_at_index: int,
) -> WriteCounts:
    totals = WriteCounts()
    for records_batch in _batches(records):
        values: list[tuple[Any, ...]] = []
        rejections: list[Rejection] = []
        for line, raw, row in records_batch:
            parsed = parse(row, path, line)
            if parsed.values is not None:
                values.append(parsed.values)
            else:
                totals.skipped += 1
            rejections.extend(
                (batch, path.name, str(line), reason, raw)
                for reason in parsed.rejections
            )
        if values:
            totals.add(
                _count_upsert_outcomes(
                    db, values, existing_query, key_indexes, updated_at_index
                )
            )
        db.executemany(query, values)
        db.executemany(sql_queries.INSERT_REJECTED_RECORD, rejections)
    return totals


def _load_csv(
    db: sqlite3.Connection,
    batch: str,
    path: Path,
    required: set[str],
    parse: Parser,
    query: str,
    existing_query: str,
    key_indexes: tuple[int, ...],
    updated_at_index: int,
) -> WriteCounts:
    with path.open(newline="", encoding="utf-8") as file:
        rows = csv.DictReader(file)
        if rows.fieldnames is None or not required.issubset(rows.fieldnames):
            raise ValueError(f"{path} is missing required columns")
        return _load_records(
            db, batch, path, _csv_records(rows), parse, query, existing_query,
            key_indexes, updated_at_index
        )


def load_customers(db: sqlite3.Connection, batch: str, path: Path) -> WriteCounts:
    return _load_csv(
        db, batch, path, {"customer_id", "email", "country", "updated_at"},
        schemas.customer, sql_queries.UPSERT_CUSTOMERS,
        sql_queries.SELECT_CUSTOMER_UPDATES, (0,), 3
    )


def load_orders(db: sqlite3.Connection, batch: str, path: Path) -> WriteCounts:
    parser = lambda row, source, line: schemas.order(row, source, line, batch)
    with path.open(encoding="utf-8") as file:
        return _load_records(
            db, batch, path, _json_records(file, path),
            parser, sql_queries.UPSERT_ORDERS, sql_queries.SELECT_ORDER_UPDATES,
            (0,), 6
        )


def load_rates(db: sqlite3.Connection, batch: str, path: Path) -> WriteCounts:
    return _load_csv(
        db, batch, path, {"date", "currency", "usd_per_unit", "updated_at"},
        schemas.rate, sql_queries.UPSERT_FX_RATES, sql_queries.SELECT_FX_RATE_UPDATES,
        (0, 1), 3
    )


def refresh_summaries(db: sqlite3.Connection) -> tuple[int, int]:
    db.execute(sql_queries.DELETE_DERIVED_REJECTIONS)
    db.execute(sql_queries.UPSERT_UNKNOWN_CUSTOMER_REJECTIONS)
    db.execute(sql_queries.UPSERT_MISSING_FX_REJECTIONS)
    db.execute(sql_queries.DROP_CONVERTED_ORDERS_VIEW)
    db.execute(sql_queries.CREATE_CONVERTED_ORDERS_VIEW)
    db.execute(sql_queries.DELETE_DAILY_REVENUE)
    db.execute(sql_queries.REBUILD_DAILY_REVENUE)
    db.execute(sql_queries.DELETE_CUSTOMER_SUMMARY)
    db.execute(sql_queries.REBUILD_CUSTOMER_SUMMARY)
    daily_count = db.execute(sql_queries.COUNT_DAILY_REVENUE).fetchone()[0]
    customer_count = db.execute(sql_queries.COUNT_CUSTOMER_SUMMARY).fetchone()[0]
    return daily_count, customer_count
