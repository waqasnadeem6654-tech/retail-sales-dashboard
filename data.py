"""Creates a sample retail SQLite database (retail.db) for the dashboard.

Run:  python generate_data.py
Tables: products, sales, inventory
(Replace this with your real shop data later - the dashboard only needs these 3 tables.)
"""
import sqlite3
import random
from datetime import date, timedelta

import numpy as np

random.seed(42)
np.random.seed(42)

DB_PATH = "retail.db"
END_DATE = date(2026, 11, 6)
START_DATE = END_DATE - timedelta(days=364)

CATEGORIES = {
    "Beverages": ["Cola 1.5L", "Orange Juice 1L", "Mineral Water 6pk", "Energy Drink", "Green Tea Box", "Mango Drink"],
    "Snacks": ["Potato Chips", "Chocolate Bar", "Biscuits Family Pack", "Salted Nuts", "Cream Wafers", "Popcorn"],
    "Dairy": ["Milk 1L", "Yogurt 500g", "Butter 200g", "Cheese Slices", "Cream 250ml", "Flavoured Milk"],
    "Grocery": ["Rice 5kg", "Cooking Oil 3L", "Sugar 1kg", "Flour 10kg", "Tea 500g", "Lentils 1kg", "Salt 800g"],
    "Personal Care": ["Shampoo 400ml", "Soap 3pk", "Toothpaste", "Face Wash", "Hand Wash", "Body Lotion"],
    "Household": ["Detergent 2kg", "Dish Wash Liquid", "Floor Cleaner", "Tissue Box", "Garbage Bags", "Air Freshener"],
}

price_ranges = {
    "Beverages": (60, 250), "Snacks": (30, 220), "Dairy": (90, 450),
    "Grocery": (150, 2500), "Personal Care": (120, 600), "Household": (100, 900),
}


def build():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS sales;
        DROP TABLE IF EXISTS inventory;
        DROP TABLE IF EXISTS products;
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            cost_price REAL NOT NULL,
            sell_price REAL NOT NULL,
            reorder_level INTEGER NOT NULL
        );
        CREATE TABLE sales (
            sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            product_id INTEGER NOT NULL REFERENCES products(product_id),
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            discount REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE inventory (
            product_id INTEGER PRIMARY KEY REFERENCES products(product_id),
            stock_qty INTEGER NOT NULL
        );
        CREATE INDEX idx_sales_date ON sales(sale_date);
        CREATE INDEX idx_sales_product ON sales(product_id);
        """
    )

    products = []
    pid = 1
    for cat, names in CATEGORIES.items():
        lo, hi = price_ranges[cat]
        for name in names:
            sell = round(random.uniform(lo, hi), 0)
            margin = random.uniform(0.08, 0.35)
            cost = round(sell * (1 - margin), 0)
            popularity = random.choice([0.3, 0.6, 1.0, 1.0, 1.6, 2.4])
            products.append((pid, name, cat, cost, sell, popularity))
            pid += 1

    # a few products that stopped selling recently (dead / slow-moving stock demo)
    dead_ids = set(random.sample([p[0] for p in products], 4))
    # a few that are fast and likely to run low
    hot_ids = set(random.sample([p[0] for p in products if p[0] not in dead_ids], 5))

    cur.executemany(
        "INSERT INTO products VALUES (?,?,?,?,?,?)",
        [(p[0], p[1], p[2], p[3], p[4], int(10 + p[5] * 12)) for p in products],
    )

    sales_rows = []
    day = START_DATE
    while day <= END_DATE:
        weekend_boost = 1.25 if day.weekday() in (4, 5) else 1.0
        month_boost = 1.3 if day.month in (11, 12) else 1.0
        for (p_id, _, _, _, sell, pop) in products:
            if p_id in dead_ids and day > END_DATE - timedelta(days=75):
                continue
            rate = pop * weekend_boost * month_boost * (2.2 if p_id in hot_ids else 1.0)
            n_orders = np.random.poisson(rate * 0.9)
            for _ in range(n_orders):
                qty = int(np.random.choice([1, 1, 2, 2, 3, 5]))
                disc = float(np.random.choice([0, 0, 0, 0.05, 0.1]))
                sales_rows.append((day.isoformat(), p_id, qty, sell, disc))
        day += timedelta(days=1)

    cur.executemany(
        "INSERT INTO sales (sale_date, product_id, quantity, unit_price, discount) VALUES (?,?,?,?,?)",
        sales_rows,
    )

    inv_rows = []
    for (p_id, _, _, _, _, pop) in products:
        if p_id in dead_ids:
            stock = random.randint(150, 400)        # overstock on dead items
        elif p_id in hot_ids:
            stock = random.randint(2, 15)           # running low
        else:
            stock = random.randint(20, 160)
        inv_rows.append((p_id, stock))
    cur.executemany("INSERT INTO inventory VALUES (?,?)", inv_rows)

    conn.commit()
    conn.close()
    print(f"Created {DB_PATH}: {len(products)} products, {len(sales_rows)} sales rows")


if __name__ == "__main__":
    build()
