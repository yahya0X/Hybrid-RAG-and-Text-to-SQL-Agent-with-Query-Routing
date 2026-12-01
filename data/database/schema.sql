CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    email        TEXT NOT NULL,
    country      TEXT NOT NULL,
    signup_date  TEXT NOT NULL
);

CREATE TABLE products (
    product_id  INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,
    price       REAL NOT NULL
);

CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id    INTEGER NOT NULL REFERENCES products(product_id),
    quantity      INTEGER NOT NULL,
    amount        REAL NOT NULL,
    ordered_at    TEXT NOT NULL,
    delivered_at  TEXT NOT NULL
);

CREATE TABLE refunds (
    refund_id  TEXT PRIMARY KEY,
    order_id   INTEGER NOT NULL REFERENCES orders(order_id),
    amount     REAL NOT NULL,
    reason     TEXT NOT NULL CHECK (reason IN ('damaged', 'late', 'wrong_item', 'other')),
    issued_at  TEXT NOT NULL
);
