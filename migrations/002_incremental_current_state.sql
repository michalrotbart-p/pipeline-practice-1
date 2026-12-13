ALTER TABLE fx_rates
ADD COLUMN updated_at VARCHAR NOT NULL DEFAULT '1970-01-01T00:00:00Z';

CREATE TABLE IF NOT EXISTS customers_current (
    customer_id VARCHAR PRIMARY KEY,
    email VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    updated_at VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS orders_current (
    order_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL,
    amount REAL NOT NULL,
    currency VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    created_at VARCHAR NOT NULL,
    updated_at VARCHAR NOT NULL,
    source_batch VARCHAR NOT NULL
);

INSERT INTO customers_current (customer_id, email, country, updated_at)
SELECT customer_id, email, country, updated_at FROM customers;

INSERT INTO orders_current (
    order_id, customer_id, amount, currency, status, created_at, updated_at,
    source_batch
)
SELECT
    order_id, customer_id, amount, currency, status, created_at, updated_at,
    source_batch
FROM orders;
