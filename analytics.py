"""Data access (SQL) + analytics logic (pandas). No Streamlit code here, so it is easy to test."""
import sqlite3

import numpy as np
import pandas as pd

SALES_SQL = """
SELECT s.sale_id,
       s.sale_date,
       s.product_id,
       p.product_name,
       p.category,
       s.quantity,
       s.unit_price,
       s.discount,
       p.cost_price,
       ROUND(s.quantity * s.unit_price * (1 - s.discount), 2) AS revenue,
       ROUND(s.quantity * p.cost_price, 2)                    AS cost
FROM sales s
JOIN products p ON p.product_id = s.product_id
"""

PRODUCTS_SQL = """
SELECT p.product_id, p.product_name, p.category, p.cost_price, p.sell_price,
       p.reorder_level, COALESCE(i.stock_qty, 0) AS stock_qty
FROM products p
LEFT JOIN inventory i ON i.product_id = p.product_id
"""


def load_data(db_path="retail.db"):
    """Read sales and products from SQLite into DataFrames."""
    conn = sqlite3.connect(db_path)
    try:
        sales = pd.read_sql(SALES_SQL, conn, parse_dates=["sale_date"])
        products = pd.read_sql(PRODUCTS_SQL, conn)
    finally:
        conn.close()
    sales["profit"] = sales["revenue"] - sales["cost"]
    return sales, products


def kpis(sales):
    revenue = sales["revenue"].sum()
    profit = sales["profit"].sum()
    return {
        "revenue": revenue,
        "profit": profit,
        "margin_pct": (profit / revenue * 100) if revenue else 0.0,
        "units": int(sales["quantity"].sum()),
        "transactions": int(sales["sale_id"].nunique()),
    }


def sales_trend(sales, freq="W"):
    data = sales.set_index("sale_date")[["revenue", "profit"]]
    try:
        return data.resample(freq).sum()
    except ValueError:                      # older pandas: month-end is "M", not "ME"
        return data.resample(freq[0]).sum()


def category_summary(sales):
    g = sales.groupby("category").agg(revenue=("revenue", "sum"),
                                      profit=("profit", "sum"),
                                      units=("quantity", "sum"))
    g["margin_pct"] = (g["profit"] / g["revenue"] * 100).round(1)
    return g.sort_values("revenue", ascending=False)


def product_summary(sales):
    g = sales.groupby(["product_id", "product_name", "category"]).agg(
        revenue=("revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum")
    ).reset_index()
    g["margin_pct"] = (g["profit"] / g["revenue"] * 100).round(1)
    return g.sort_values("revenue", ascending=False)


def product_movement(all_sales, products, as_of=None):
    """Classify every product as Fast / Medium / Slow / Dead using recent sales.

    Dead   = no units sold in last 60 days
    Slow   = bottom 25% of 30-day units (among products that still sell)
    Fast   = top 25% of 30-day units
    Medium = everything else
    """
    as_of = pd.Timestamp(as_of) if as_of is not None else all_sales["sale_date"].max()
    d30 = all_sales[all_sales["sale_date"] > as_of - pd.Timedelta(days=30)]
    d60 = all_sales[all_sales["sale_date"] > as_of - pd.Timedelta(days=60)]

    m = products.copy()
    m["units_30d"] = m["product_id"].map(d30.groupby("product_id")["quantity"].sum()).fillna(0).astype(int)
    m["units_60d"] = m["product_id"].map(d60.groupby("product_id")["quantity"].sum()).fillna(0).astype(int)

    active = m[m["units_60d"] > 0]["units_30d"]
    q25, q75 = (active.quantile(0.25), active.quantile(0.75)) if len(active) else (0, 0)

    def label(row):
        if row["units_60d"] == 0:
            return "Dead"
        if row["units_30d"] >= q75:
            return "Fast"
        if row["units_30d"] <= q25:
            return "Slow"
        return "Medium"

    m["movement"] = m.apply(label, axis=1)
    m["daily_rate"] = m["units_30d"] / 30
    m["days_of_cover"] = np.where(m["daily_rate"] > 0, m["stock_qty"] / m["daily_rate"], np.inf)
    m["stock_value"] = m["stock_qty"] * m["cost_price"]
    return m


def inventory_alerts(movement, low_cover_days=7, overstock_days=90):
    """Return rows that need action, with an alert type and priority."""
    rows = []
    for _, r in movement.iterrows():
        if r["stock_qty"] <= r["reorder_level"] or r["days_of_cover"] < low_cover_days:
            rows.append((r, "Low stock - reorder now", 1))
        elif r["movement"] == "Dead" and r["stock_qty"] > 0:
            rows.append((r, "Dead stock - no sale in 60 days", 2))
        elif r["days_of_cover"] > overstock_days:
            rows.append((r, "Overstock / slow-moving", 3))
    if not rows:
        return pd.DataFrame(columns=["alert", "priority", "product_name", "category",
                                     "stock_qty", "reorder_level", "units_30d",
                                     "days_of_cover", "stock_value"])
    out = pd.DataFrame([{**r.to_dict(), "alert": a, "priority": p} for r, a, p in rows])
    cols = ["alert", "priority", "product_name", "category", "stock_qty",
            "reorder_level", "units_30d", "days_of_cover", "stock_value"]
    out = out[cols].sort_values(["priority", "days_of_cover"]).reset_index(drop=True)
    out["days_of_cover"] = out["days_of_cover"].replace(np.inf, np.nan).round(1)
    return out


def save_product_edits(changed, db_path="retail.db"):
    """Save edited product rows (name, prices, reorder level, stock) back to retail.db."""
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        for r in changed.itertuples(index=False):
            cur.execute(
                "UPDATE products SET product_name=?, cost_price=?, sell_price=?, reorder_level=? "
                "WHERE product_id=?",
                (str(r.product_name).strip(), float(r.cost_price), float(r.sell_price),
                 int(r.reorder_level), int(r.product_id)))
            cur.execute("UPDATE inventory SET stock_qty=? WHERE product_id=?",
                        (int(r.stock_qty), int(r.product_id)))
            if cur.rowcount == 0:            # product had no inventory row yet
                cur.execute("INSERT INTO inventory (product_id, stock_qty) VALUES (?, ?)",
                            (int(r.product_id), int(r.stock_qty)))
        conn.commit()
    finally:
        conn.close()
