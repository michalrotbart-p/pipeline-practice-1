CREATE TABLE customers (
    customer_id VARCHAR PRIMARY KEY,
    email VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    updated_at VARCHAR NOT NULL
);

CREATE TABLE orders (
    order_id VARCHAR PRIMARY KEY,
    customer_id VARCHAR NOT NULL,
    amount REAL NOT NULL,
    currency VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    created_at VARCHAR NOT NULL,
    updated_at VARCHAR NOT NULL,
    source_batch VARCHAR NOT NULL
);

CREATE TABLE fx_rates (
    rate_date VARCHAR NOT NULL,
    currency VARCHAR NOT NULL,
    usd_per_unit REAL NOT NULL,
    PRIMARY KEY (rate_date, currency)
);

CREATE TABLE rejected_records (
    batch_date VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    record_locator VARCHAR NOT NULL,
    reason VARCHAR NOT NULL,
    raw_record VARCHAR,
    UNIQUE (batch_date, source_file, record_locator, reason)
);

CREATE TABLE daily_revenue (
    order_date VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    order_count INTEGER NOT NULL,
    revenue_usd REAL NOT NULL,
    PRIMARY KEY (order_date, country)
);

CREATE TABLE customer_summary (
    customer_id VARCHAR PRIMARY KEY,
    email VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    first_order_at VARCHAR,
    total_orders INTEGER NOT NULL,
    lifetime_revenue_usd REAL NOT NULL
);
