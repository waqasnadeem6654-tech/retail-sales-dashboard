"""Change a product's name / price / stock in retail.db.

HOW TO USE
1. Run this file once as-is: it prints all products with their ID.
2. Set PRODUCT_ID and the values you want to change below (leave others as None).
3. Save and run again.
"""
import sqlite3

# ---------------- EDIT ONLY THIS PART ----------------
PRODUCT_ID = None          # e.g. 5   (see the list printed when you run)
NEW_NAME = None            # e.g. "Pepsi 1.5L"
NEW_SELL_PRICE = None      # e.g. 180
NEW_COST_PRICE = None      # e.g. 150
NEW_STOCK = None           # e.g. 40
UPDATE_PAST_SALES = False  # True = also change the price in old sales (changes past revenue)
# ------------------------------------------------------

conn = sqlite3.connect("retail.db")
cur = conn.cursor()

if PRODUCT_ID is not None:
    row = cur.execute("SELECT product_name FROM products WHERE product_id=?", (PRODUCT_ID,)).fetchone()
    if row is None:
        print(f"Product ID {PRODUCT_ID} not found.")
    else:
        if NEW_NAME is not None:
            cur.execute("UPDATE products SET product_name=? WHERE product_id=?", (NEW_NAME, PRODUCT_ID))
        if NEW_SELL_PRICE is not None:
            cur.execute("UPDATE products SET sell_price=? WHERE product_id=?", (NEW_SELL_PRICE, PRODUCT_ID))
            if UPDATE_PAST_SALES:
                cur.execute("UPDATE sales SET unit_price=? WHERE product_id=?", (NEW_SELL_PRICE, PRODUCT_ID))
        if NEW_COST_PRICE is not None:
            cur.execute("UPDATE products SET cost_price=? WHERE product_id=?", (NEW_COST_PRICE, PRODUCT_ID))
        if NEW_STOCK is not None:
            cur.execute("UPDATE inventory SET stock_qty=? WHERE product_id=?", (NEW_STOCK, PRODUCT_ID))
        conn.commit()
        print(f"Product {PRODUCT_ID} ({row[0]}) updated.\n")

print(f"{'ID':<4}{'Name':<24}{'Category':<15}{'Sell':>7}{'Cost':>7}{'Stock':>7}")
print("-" * 64)
for r in cur.execute("""SELECT p.product_id, p.product_name, p.category, p.sell_price, p.cost_price,
                               COALESCE(i.stock_qty, 0)
                        FROM products p LEFT JOIN inventory i ON i.product_id = p.product_id
                        ORDER BY p.product_id"""):
    print(f"{r[0]:<4}{r[1]:<24}{r[2]:<15}{r[3]:>7.0f}{r[4]:>7.0f}{r[5]:>7}")
conn.close()
