"""Retail Sales Analytics Dashboard (Streamlit).

Run:
    pip install -r requirements.txt
    python generate_data.py
    streamlit run app.py
"""
import os
import sqlite3

import pandas as pd
import streamlit as st

import analytics as an

st.set_page_config(page_title="Retail Sales Dashboard", page_icon="🛒", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #FFFFFF; color: #1B2430; }
[data-testid="stSidebar"] { background-color: #F2F5FA; }
[data-testid="stHeader"] { background-color: #FFFFFF; }
div[data-testid="stMetric"] { background: #F2F5FA; border: 1px solid #E1E8F2;
                              padding: 12px 16px; border-radius: 12px; }
h1, h2, h3, h4, label, p { color: #1B2430; }
</style>
""", unsafe_allow_html=True)

DB_PATH = "retail.db"
if not os.path.exists(DB_PATH):
    st.error("retail.db not found. Run `python generate_data.py` first.")
    st.stop()


def add_product(db, name, category, cost, sell, stock, reorder):
    """Insert a new product. Works with the existing retail.db columns."""
    con = sqlite3.connect(db)
    cur = con.cursor()
    cols = [r[1] for r in cur.execute("PRAGMA table_info(products)")]
    vals = {"product_name": name, "category": category, "cost_price": cost,
            "sell_price": sell, "reorder_level": reorder, "stock_qty": stock}
    use = {k: v for k, v in vals.items() if k in cols}
    new_id = cur.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM products").fetchone()[0]
    if "product_id" in cols:
        use["product_id"] = new_id
    cur.execute(f"INSERT INTO products ({', '.join(use)}) VALUES ({', '.join('?' * len(use))})",
                list(use.values()))
    # some databases keep stock in a separate inventory table
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    if "stock_qty" not in cols and "inventory" in tables:
        icols = [r[1] for r in cur.execute("PRAGMA table_info(inventory)")]
        ivals = {"product_id": new_id, "stock_qty": stock, "stock": stock, "quantity": stock,
                 "reorder_level": reorder}
        iuse = {k: v for k, v in ivals.items() if k in icols}
        cur.execute(f"INSERT INTO inventory ({', '.join(iuse)}) VALUES ({', '.join('?' * len(iuse))})",
                    list(iuse.values()))
    con.commit()
    con.close()


@st.cache_data
def get_data():
    return an.load_data(DB_PATH)


all_sales, products = get_data()

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")
min_d, max_d = all_sales["sale_date"].min().date(), all_sales["sale_date"].max().date()
default_start = max(min_d, (all_sales["sale_date"].max() - pd.Timedelta(days=90)).date())
date_range = st.sidebar.date_input("Date range", (default_start, max_d), min_value=min_d, max_value=max_d)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
else:
    start, end = min_d, max_d

cats = sorted(all_sales["category"].unique())
sel_cats = st.sidebar.multiselect("Category", cats, default=cats)
freq_label = st.sidebar.radio("Trend granularity", ["Daily", "Weekly", "Monthly"], index=1)
freq = {"Daily": "D", "Weekly": "W", "Monthly": "ME"}[freq_label]
low_days = st.sidebar.slider("Low-stock alert (days of cover)", 3, 21, 7)
over_days = st.sidebar.slider("Overstock alert (days of cover)", 45, 240, 90)
st.sidebar.markdown("---")
search = st.sidebar.text_input("Product search")
move_sel = st.sidebar.multiselect("Product movement", ["Fast", "Medium", "Slow", "Dead"],
                                  default=["Fast", "Medium", "Slow", "Dead"])
low_only = st.sidebar.checkbox("Sirf low-stock items")
top_n = st.sidebar.slider("Top N products", 5, 20, 10)

mask = (
    (all_sales["sale_date"].dt.date >= start)
    & (all_sales["sale_date"].dt.date <= end)
    & (all_sales["category"].isin(sel_cats))
)
sales = all_sales[mask]

# --- extra product filters (search / movement / low stock) ---
_move_all = an.product_movement(all_sales, products)
_allowed = _move_all[_move_all["movement"].isin(move_sel)]["product_name"]
if search:
    _allowed = _allowed[_allowed.str.contains(search, case=False, na=False)]
if low_only:
    _low = products[products["stock_qty"] <= products["reorder_level"]]["product_name"]
    _allowed = _allowed[_allowed.isin(_low)]
if "product_name" in sales.columns:
    sales = sales[sales["product_name"].isin(set(_allowed))]

st.title("🛒 Retail Sales Analytics Dashboard")
st.caption(f"Showing {start} to {end}  |  Categories: {len(sel_cats)} selected")

if sales.empty:
    st.warning("No sales for this filter selection.")
    st.stop()

# ---------------- KPIs ----------------
k = an.kpis(sales)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Revenue", f"Rs {k['revenue']:,.0f}")
c2.metric("Gross profit", f"Rs {k['profit']:,.0f}")
c3.metric("Margin", f"{k['margin_pct']:.1f}%")
c4.metric("Units sold", f"{k['units']:,}")
c5.metric("Transactions", f"{k['transactions']:,}")

tab_sales, tab_products, tab_move, tab_inv, tab_edit, tab_add = st.tabs(
    ["📈 Sales & Margin", "🏆 Products", "🔄 Product Movement", "⚠️ Inventory Alerts",
     "✏️ Edit Products", "➕ Add Product"]
)

# ---------------- Sales & margin ----------------
with tab_sales:
    st.subheader("Revenue and profit trend")
    st.line_chart(an.sales_trend(sales, freq))
    left, right = st.columns(2)
    cat = an.category_summary(sales)
    with left:
        st.subheader("Revenue by category")
        st.bar_chart(cat["revenue"])
    with right:
        st.subheader("Margin % by category")
        st.bar_chart(cat["margin_pct"])
    st.dataframe(cat.style.format({"revenue": "{:,.0f}", "profit": "{:,.0f}", "margin_pct": "{:.1f}%"}),
                 use_container_width=True)

# ---------------- Products ----------------
with tab_products:
    ps = an.product_summary(sales)
    left, right = st.columns(2)
    with left:
        st.subheader(f"Top {top_n} by revenue")
        st.bar_chart(ps.head(top_n).set_index("product_name")["revenue"])
    with right:
        st.subheader(f"Top {top_n} by margin % (min 20 units)")
        best = ps[ps["units"] >= 20].sort_values("margin_pct", ascending=False).head(top_n)
        st.bar_chart(best.set_index("product_name")["margin_pct"])
    st.subheader("All products")
    st.dataframe(ps, hide_index=True)
    st.download_button("Download product report (CSV)", ps.to_csv(index=False), "product_report.csv")

# ---------------- Movement ----------------
movement = an.product_movement(all_sales, products)
with tab_move:
    st.caption("Based on the last 30 / 60 days of sales (independent of the date filter).")
    counts = movement["movement"].value_counts().reindex(["Fast", "Medium", "Slow", "Dead"]).fillna(0).astype(int)
    cols = st.columns(4)
    for col, name in zip(cols, counts.index):
        col.metric(name, int(counts[name]))
    choice = st.multiselect("Show movement type", list(counts.index), default=["Slow", "Dead"])
    view = movement[movement["movement"].isin(choice)].sort_values("units_30d")
    st.dataframe(
        view[["product_name", "category", "movement", "units_30d", "units_60d", "stock_qty", "stock_value"]],
        use_container_width=True, hide_index=True,
    )
    tied = movement[movement["movement"].isin(["Slow", "Dead"])]["stock_value"].sum()
    st.info(f"Money tied up in slow + dead stock: **Rs {tied:,.0f}**")

# ---------------- Inventory alerts ----------------
with tab_inv:
    alerts = an.inventory_alerts(movement, low_days, over_days)
    a1, a2, a3 = st.columns(3)
    a1.metric("Low stock", int((alerts["priority"] == 1).sum()))
    a2.metric("Dead stock", int((alerts["priority"] == 2).sum()))
    a3.metric("Overstock", int((alerts["priority"] == 3).sum()))
    if alerts.empty:
        st.success("No inventory alerts. 🎉")
    else:
        st.dataframe(alerts, hide_index=True)
        st.download_button("Download alerts (CSV)", alerts.to_csv(index=False), "inventory_alerts.csv")

    st.subheader("Reorder list (supplier ko bhejne ke liye)")
    reorder = products[products["stock_qty"] <= products["reorder_level"]].copy()
    reorder["suggested_order_qty"] = (reorder["reorder_level"] * 2 - reorder["stock_qty"]).clip(lower=1)
    reorder["order_cost"] = reorder["suggested_order_qty"] * reorder["cost_price"]
    reorder = reorder[["product_name", "category", "stock_qty", "reorder_level",
                       "suggested_order_qty", "order_cost"]]
    if reorder.empty:
        st.success("Abhi kisi item ko reorder ki zaroorat nahi.")
    else:
        st.dataframe(reorder, hide_index=True, use_container_width=True)
        st.download_button("Download reorder list (CSV)", reorder.to_csv(index=False), "reorder_list.csv")

# ---------------- Edit products ----------------
with tab_edit:
    st.subheader("Edit product name, prices and stock")
    st.caption("Double-click a cell, change the value, then press **Save changes**. "
               "Cost price changes also change profit/margin of past sales.")
    if st.session_state.pop("saved_msg", None):
        st.success("Changes saved. Dashboard numbers are updated.")

    edit_cols = ["product_id", "product_name", "category", "cost_price", "sell_price",
                 "reorder_level", "stock_qty"]
    original = products[edit_cols].reset_index(drop=True)
    edited = st.data_editor(
        original,
        hide_index=True,
        disabled=["product_id", "category"],
        column_config={
            "product_id": "ID",
            "product_name": "Product name",
            "category": "Category",
            "cost_price": st.column_config.NumberColumn("Cost price", min_value=0.0, format="%.0f"),
            "sell_price": st.column_config.NumberColumn("Sell price", min_value=0.0, format="%.0f"),
            "reorder_level": st.column_config.NumberColumn("Reorder level", min_value=0, step=1),
            "stock_qty": st.column_config.NumberColumn("Stock", min_value=0, step=1),
        },
        key="product_editor",
    )

    if st.button("💾 Save changes", type="primary"):
        if edited.isna().any().any() or (edited["product_name"].astype(str).str.strip() == "").any():
            st.error("Please fill every cell (name and numbers) before saving.")
        else:
            changed = edited[(edited != original).any(axis=1)]
            if changed.empty:
                st.info("Nothing changed.")
            else:
                an.save_product_edits(changed, DB_PATH)
                st.cache_data.clear()
                st.session_state["saved_msg"] = True
                st.rerun()


# ---------------- Add product ----------------
with tab_add:
    st.subheader("Naya product add karein")
    if st.session_state.pop("added_msg", None):
        st.success("Product add ho gaya. Dashboard update ho gaya hai.")
    with st.form("add_product_form", clear_on_submit=True):
        new_name = st.text_input("Product ka naam")
        cat_choice = st.selectbox("Category", sorted(products["category"].unique()) + ["+ Nayi category"])
        new_cat = st.text_input("Nayi category (sirf tab likhein jab upar '+ Nayi category' chuni ho)")
        f1, f2 = st.columns(2)
        new_cost = f1.number_input("Cost price", min_value=0.0, step=1.0)
        new_sell = f2.number_input("Sell price", min_value=0.0, step=1.0)
        f3, f4 = st.columns(2)
        new_stock = f3.number_input("Stock", min_value=0, step=1)
        new_reorder = f4.number_input("Reorder level", min_value=0, step=1, value=20)
        submitted = st.form_submit_button("Save product")
    if submitted:
        final_cat = new_cat.strip() if cat_choice == "+ Nayi category" else cat_choice
        if not new_name.strip() or not final_cat:
            st.error("Naam aur category zaroori hain.")
        elif new_sell <= new_cost:
            st.error("Sell price, cost price se zyada hona chahiye.")
        elif new_name.strip().lower() in products["product_name"].str.lower().values:
            st.error("Is naam ka product pehle se maujood hai.")
        else:
            try:
                add_product(DB_PATH, new_name.strip(), final_cat, float(new_cost), float(new_sell),
                            int(new_stock), int(new_reorder))
                st.cache_data.clear()
                st.session_state["added_msg"] = True
                st.rerun()
            except Exception as e:
                st.error(f"Save nahi hua: {e}")
