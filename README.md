# Take-home style exercise: Orders pipeline

**Time:** 1h45m. You are not expected to finish everything — prioritize, and tell us what you'd do next.
**Language / tools:** your choice. An AI assistant is available; use it the way you normally would.

## Context

You've joined the data team of a small online retailer. Three upstream systems drop files into
`data/raw/<batch_date>/` once a day:

| File | Description |
|---|---|
| `customers.csv` | Customer records from the CRM |
| `orders.jsonl` | One JSON order event per line from the checkout service |
| `fx_rates.csv` | Daily FX rates (`usd_per_unit` = how many USD one unit of `currency` is worth) |

Two batches are available: `2026-11-30` (the initial load) and `2026-12-01` (the next day's delivery).

Upstream data is **not** guaranteed to be clean.

## Part 1 — Core pipeline (batch `2026-11-30`)

Build a pipeline that reads the raw batch and produces, in a queryable store of your choice
(SQLite, DuckDB, Parquet files, …):

1. **`daily_revenue`** — one row per `(order_date, country)`:
   `order_date`, `country`, `order_count`, `revenue_usd`
2. **`customer_summary`** — one row per customer:
   `customer_id`, `email`, `country`, `first_order_at`, `total_orders`, `lifetime_revenue_usd`
3. **`rejected_records`** — records you could not process, with a reason, so someone can follow up.

Revenue should only include orders that actually brought in money.

## Part 2 — Next day's batch (`2026-12-01`)

Run the pipeline again with the `2026-12-01` batch. Each new batch only contains new or changed records.
Your outputs should reflect everything received so far, and running the same batch twice must not
change the result.

## Part 3 — Stretch: FX from an API

The finance team is moving FX rates to an internal API. Start it with:

```bash
python mock_api/server.py
```

Then fetch rates from `http://localhost:8000` instead of the CSV. See `mock_api/README.md`.
The API is not very reliable.

## Python pipeline

Run migrations before processing a new database. Each pipeline run processes
one batch folder:

```bash
python -m src.migrations --database output/orders.db
python -m src.pipeline --batch 2026-11-30
python -m src.pipeline --batch 2026-12-01
```

The pipeline writes `output/orders.db` and logs when it finishes. It keeps one
SQLite connection open for the run and closes it on success or failure. State
records are replaced only by newer `updated_at` values. Summary tables are
rebuilt from current state after each batch.

Database tables are created by numbered SQL files in `migrations/`. Add a new
numbered migration for future schema changes; do not edit an already-applied
migration. CI applies migrations before running the pipeline and tests. The
pipeline expects an existing compatible schema and fails if it is missing or
incompatible. Fixed country codes and supported FX currencies are in
`src/fixtures.py`.

SQL statements are kept in `src/sql_queries.py`. Input files are streamed and
written to SQLite in batches of up to 5,000 records. Row type checks are in
`src/schemas.py`. State tables are upserted; `daily_revenue` and
`customer_summary` are rebuilt from current state after each run.

Rows with unexpected field types or malformed timestamps fail with file and
row context. Numeric amount strings are converted to floats; only positive,
completed orders contribute to revenue. FX uses the latest available rate on
or before the order date (including weekends); country labels are normalized
to ISO-style country codes, with unknown countries recorded as `UNKNOWN`.

FX rate rows include an `updated_at` timestamp so revised rates can replace
older values for the same date and currency.

## What we'll talk about at the end

- The assumptions you made and why
- How you know your numbers are right
- What would change if this ran every day in production, with 1000× the data
