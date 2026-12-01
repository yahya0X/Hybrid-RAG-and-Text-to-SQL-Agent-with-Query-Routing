"""Build the fake Brightcart database, with deliberate facts planted in it."""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

DB_PATH = Path("data/database/company.db")
SCHEMA_PATH = Path("data/database/schema.sql")

random.seed(42)      # same "random" data every run
Faker.seed(42)
fake = Faker()

COUNTRIES = ["US", "UK", "Germany", "France", "Canada", "Australia"]
REASONS = ["damaged", "late", "wrong_item", "other"]

PRODUCTS = [  # (name, category, price)
    ("Trail Backpack 30L", "bags", 89.00),
    ("Summit Down Jacket", "clothing", 219.00),
    ("Ridge Hiking Boots", "footwear", 149.00),
    ("Cascade Water Bottle", "accessories", 24.00),
    ("Nomad 2-Person Tent", "camping", 279.00),
    ("Ember Camp Stove", "camping", 64.00),
    ("Lumen Headlamp", "accessories", 39.00),
    ("Drift Sleeping Bag", "camping", 129.00),
    ("Harbor Rain Shell", "clothing", 119.00),
    ("Stride Trail Socks", "clothing", 18.00),
    ("Atlas Trekking Poles", "accessories", 59.00),
    ("Cairn Daypack 18L", "bags", 54.00),
]

# PLANTED FACTS: 12 refunds issued more than 30 days after delivery in Q3 2026.
# 9 are damaged items inside the 60-day exception. 3 have no exception.
# (refund_id, reason, days_after_delivery, amount)
PLANTED = [
    ("R-3611", "damaged", 58, 189.00),
    ("R-3290", "damaged", 55, 54.50),
    ("R-3517", "other",   52, 73.00),    # no exception
    ("R-3544", "damaged", 49, 129.00),
    ("R-3375", "damaged", 47, 96.00),
    ("R-3460", "damaged", 44, 148.00),
    ("R-3402", "late",    41, 75.00),    # no exception
    ("R-3233", "damaged", 40, 112.50),
    ("R-3501", "damaged", 38, 87.00),
    ("R-3198", "damaged", 35, 159.50),
    ("R-3318", "other",   34, 64.00),    # no exception
    ("R-3329", "damaged", 32, 97.00),
]


def iso(d: date) -> str:
    return d.isoformat()


def rand_date(start: date, end: date) -> date:
    return start + timedelta(days=random.randint(0, (end - start).days))


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)              # start fresh every run
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA_PATH.read_text())

    # --- customers and products ---
    customers = [
        (cid, fake.name(), fake.email(), random.choice(COUNTRIES),
         iso(rand_date(date(2024, 1, 1), date(2026, 6, 30))))
        for cid in range(1, 301)
    ]
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", customers)
    con.executemany(
        "INSERT INTO products VALUES (?,?,?,?)",
        [(i + 1, *p) for i, p in enumerate(PRODUCTS)],
    )

    orders, refunds = [], []

    def new_order(ordered, delivered, amount, product_id=None, quantity=1):
        order_id = len(orders) + 1
        product_id = product_id or random.randint(1, len(PRODUCTS))
        orders.append((order_id, random.randint(1, 300), product_id, quantity,
                       amount, iso(ordered), iso(delivered)))
        return order_id

    # --- 3,000 normal orders; about 6% get refunded within 30 days ---
    refund_n = 0
    for _ in range(3000):
        product_id = random.randint(1, len(PRODUCTS))
        quantity = random.randint(1, 3)
        amount = round(PRODUCTS[product_id - 1][2] * quantity, 2)
        ordered = rand_date(date(2026, 1, 1), date(2026, 10, 15))
        delivered = ordered + timedelta(days=random.randint(2, 7))
        order_id = new_order(ordered, delivered, amount, product_id, quantity)

        if random.random() < 0.06:
            refund_n += 1
            issued = delivered + timedelta(days=random.randint(1, 30))
            reason = random.choices(REASONS, weights=[5, 2, 2, 1])[0]
            refunds.append((f"R-{5000 + refund_n}", order_id, amount, reason, iso(issued)))

    # --- planted facts: the 12 late Q3 refunds ---
    for refund_id, reason, days, amount in PLANTED:
        issued = rand_date(date(2026, 7, 1), date(2026, 9, 30))
        delivered = issued - timedelta(days=days)
        order_id = new_order(delivered - timedelta(days=3), delivered, amount)
        refunds.append((refund_id, order_id, amount, reason, iso(issued)))

    # --- distractors: 5 late refunds in Q2, to test date filtering ---
    for n in range(5):
        issued = rand_date(date(2026, 4, 1), date(2026, 6, 30))
        delivered = issued - timedelta(days=random.randint(31, 45))
        amount = round(random.uniform(40, 150), 2)
        order_id = new_order(delivered - timedelta(days=3), delivered, amount)
        refunds.append((f"R-{2101 + n}", order_id, amount, "other", iso(issued)))

    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", orders)
    con.executemany("INSERT INTO refunds VALUES (?,?,?,?,?)", refunds)
    con.commit()

    # --- self-check: do the planted facts come out right? ---
    count, total = con.execute("""
        SELECT COUNT(*), ROUND(SUM(r.amount), 2)
        FROM refunds r JOIN orders o ON o.order_id = r.order_id
        WHERE r.issued_at BETWEEN '2026-07-01' AND '2026-09-30'
          AND julianday(r.issued_at) - julianday(o.delivered_at) > 30
    """).fetchone()
    assert (count, total) == (12, 1284.5), f"planted facts are wrong: {count}, {total}"

    print(f"Built {DB_PATH}: {len(customers)} customers, {len(orders)} orders, {len(refunds)} refunds")
    print("Planted check passed: 12 late Q3 refunds totalling $1,284.50")
    con.close()


if __name__ == "__main__":
    main()
