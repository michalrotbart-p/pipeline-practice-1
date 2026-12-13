INSERT_REJECTED_RECORD = """INSERT INTO rejected_records
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(batch_date, source_file, record_locator, reason)
    DO UPDATE SET raw_record=excluded.raw_record"""

DELETE_BATCH_REJECTIONS = """DELETE FROM rejected_records
    WHERE batch_date=?"""

UPSERT_CUSTOMERS = """INSERT INTO customers_current VALUES (?, ?, ?, ?)
    ON CONFLICT(customer_id) DO UPDATE SET
      email=excluded.email, country=excluded.country,
      updated_at=excluded.updated_at
    WHERE excluded.updated_at > customers_current.updated_at"""

UPSERT_ORDERS = """INSERT INTO orders_current VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(order_id) DO UPDATE SET
      customer_id=excluded.customer_id, amount=excluded.amount,
      currency=excluded.currency, status=excluded.status,
      created_at=excluded.created_at, updated_at=excluded.updated_at,
      source_batch=excluded.source_batch
    WHERE excluded.updated_at > orders_current.updated_at"""

UPSERT_FX_RATES = """INSERT INTO fx_rates VALUES (?, ?, ?, ?)
    ON CONFLICT(rate_date, currency)
    DO UPDATE SET
      usd_per_unit=excluded.usd_per_unit,
      updated_at=excluded.updated_at
    WHERE excluded.updated_at > fx_rates.updated_at"""

SELECT_CUSTOMER_UPDATES = """SELECT customer_id, updated_at
    FROM customers_current
    WHERE customer_id IN ({placeholders})"""

SELECT_ORDER_UPDATES = """SELECT order_id, updated_at
    FROM orders_current
    WHERE order_id IN ({placeholders})"""

SELECT_FX_RATE_UPDATES = """SELECT rate_date, currency, updated_at
    FROM fx_rates
    WHERE (rate_date, currency) IN ({placeholders})"""

DELETE_DERIVED_REJECTIONS = """DELETE FROM rejected_records
    WHERE reason IN ('Unknown customer; country set to UNKNOWN',
                     'Missing FX rate')"""

UPSERT_UNKNOWN_CUSTOMER_REJECTIONS = """INSERT INTO rejected_records
    SELECT o.source_batch, 'orders.jsonl', o.order_id,
           'Unknown customer; country set to UNKNOWN', NULL
    FROM orders_current o
    LEFT JOIN customers_current c ON c.customer_id=o.customer_id
    WHERE o.customer_id != ''
      AND c.customer_id IS NULL
    ON CONFLICT(batch_date, source_file, record_locator, reason)
    DO UPDATE SET raw_record=excluded.raw_record"""

UPSERT_MISSING_FX_REJECTIONS = """INSERT INTO rejected_records
    SELECT o.source_batch, 'orders.jsonl', o.order_id, 'Missing FX rate', NULL
    FROM orders_current o
    WHERE o.status='completed' AND o.amount > 0
      AND o.currency IN ('EUR', 'GBP', 'ILS', 'JPY')
      AND NOT EXISTS (
        SELECT 1 FROM fx_rates f
        WHERE f.currency=o.currency
          AND f.rate_date <= substr(o.created_at, 1, 10)
      )
    ON CONFLICT(batch_date, source_file, record_locator, reason)
    DO UPDATE SET raw_record=excluded.raw_record"""

CREATE_CONVERTED_ORDERS_VIEW = """CREATE TEMP VIEW converted_orders AS
    SELECT o.customer_id, substr(o.created_at, 1, 10) AS order_date,
           COALESCE(c.country, 'UNKNOWN') AS country,
           o.created_at,
           o.amount * CASE WHEN o.currency='USD' THEN 1.0 ELSE f.usd_per_unit END
             AS revenue_usd
    FROM orders_current o
    LEFT JOIN customers_current c ON c.customer_id=o.customer_id
    LEFT JOIN fx_rates f
      ON f.currency=o.currency
     AND f.rate_date=(
       SELECT MAX(rate_date) FROM fx_rates
       WHERE currency=o.currency AND rate_date <= substr(o.created_at, 1, 10)
     )
    WHERE o.status='completed' AND o.amount > 0
      AND (o.currency='USD' OR f.usd_per_unit IS NOT NULL)"""

DROP_CONVERTED_ORDERS_VIEW = "DROP VIEW IF EXISTS converted_orders"
DELETE_DAILY_REVENUE = "DELETE FROM daily_revenue"
DELETE_CUSTOMER_SUMMARY = "DELETE FROM customer_summary"

REBUILD_DAILY_REVENUE = """INSERT INTO daily_revenue
    SELECT order_date, country, COUNT(*), ROUND(SUM(revenue_usd), 2)
    FROM converted_orders
    WHERE 1
    GROUP BY order_date, country
"""

REBUILD_CUSTOMER_SUMMARY = """INSERT INTO customer_summary
    SELECT c.customer_id, c.email, c.country, MIN(o.created_at),
           COUNT(o.order_date), COALESCE(ROUND(SUM(o.revenue_usd), 2), 0.0)
    FROM customers_current c
    LEFT JOIN converted_orders o ON o.customer_id=c.customer_id
    WHERE 1
    GROUP BY c.customer_id
"""

COUNT_DAILY_REVENUE = "SELECT COUNT(*) FROM daily_revenue"
COUNT_CUSTOMER_SUMMARY = "SELECT COUNT(*) FROM customer_summary"
