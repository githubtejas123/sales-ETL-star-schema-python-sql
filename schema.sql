-- Star schema for the sales warehouse (SQLite)
DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;

CREATE TABLE dim_date (
    date_key     INTEGER PRIMARY KEY,   -- yyyymmdd
    full_date    TEXT NOT NULL,
    year         INTEGER NOT NULL,
    quarter      INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    weekday_name TEXT NOT NULL,
    is_weekend   INTEGER NOT NULL
);

CREATE TABLE dim_customer (
    customer_key INTEGER PRIMARY KEY,
    customer_id  TEXT NOT NULL UNIQUE,
    city         TEXT NOT NULL,
    segment      TEXT NOT NULL,
    signup_date  TEXT
);

CREATE TABLE dim_product (
    product_key  INTEGER PRIMARY KEY,
    product_id   TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    unit_price   REAL NOT NULL
);

CREATE TABLE fact_sales (
    sale_id        INTEGER PRIMARY KEY,
    order_id       TEXT NOT NULL UNIQUE,
    date_key       INTEGER NOT NULL REFERENCES dim_date(date_key),
    customer_key   INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    product_key    INTEGER NOT NULL REFERENCES dim_product(product_key),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    discount_pct   REAL NOT NULL CHECK (discount_pct BETWEEN 0 AND 100),
    gross_amount   REAL NOT NULL,
    net_revenue    REAL NOT NULL,
    payment_method TEXT NOT NULL,
    status         TEXT NOT NULL
);
CREATE INDEX idx_fact_date ON fact_sales(date_key);
CREATE INDEX idx_fact_customer ON fact_sales(customer_key);
CREATE INDEX idx_fact_product ON fact_sales(product_key);
