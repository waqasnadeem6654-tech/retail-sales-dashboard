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

try:
    import altair as alt
except Exception:   # altair normally ships with streamlit
    alt = None

import analytics as an

st.set_page_config(page_title="Retail Sales Dashboard", page_icon="🛒", layout="wide")

st.markdown("""
<style>
:root { color-scheme: light; }
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] { background-color: #FFFFFF; color: #1B2430; }
[data-testid="stHeader"] { background-color: #FFFFFF; }
[data-testid="stSidebar"], [data-testid="stSidebar"] > div { background-color: #F2F5FA; }
[data-testid="stSidebar"] * { color: #1B2430; }
h1, h2, h3, h4, label, p, li { color: #1B2430; }
div[data-testid="stMetric"] { background: #F2F5FA; border: 1px solid #E1E8F2;
                              padding: 12px 16px; border-radius: 12px; }
[data-testid="stMetricValue"] { color: #1E6FD9; }
[data-baseweb="select"] > div, [data-baseweb="input"] > div, input, textarea {
    background-color: #FFFFFF !important; color: #1B2430 !important; }
[data-baseweb="popover"] * { background-color: #FFFFFF; color: #1B2430; }
span[data-baseweb="tag"] { background-color: #1E6FD9 !important; }
span[data-baseweb="tag"] * { color: #FFFFFF !important; background: transparent !important; }
button[data-baseweb="tab"] { font-weight: 600; font-size: 0.95rem; }
div[data-testid="stMetric"] { border-left: 5px solid #1E6FD9; box-shadow: 0 2px 8px rgba(30,111,217,.08); }
[data-testid="stColumn"]:nth-child(2) div[data-testid="stMetric"], [data-testid="column"]:nth-child(2) div[data-testid="stMetric"] { border-left-color: #00A88F; }
[data-testid="stColumn"]:nth-child(3) div[data-testid="stMetric"], [data-testid="column"]:nth-child(3) div[data-testid="stMetric"] { border-left-color: #F28C28; }
[data-testid="stColumn"]:nth-child(4) div[data-testid="stMetric"], [data-testid="column"]:nth-child(4) div[data-testid="stMetric"] { border-left-color: #7B4FD6; }
[data-testid="stColumn"]:nth-child(5) div[data-testid="stMetric"], [data-testid="column"]:nth-child(5) div[data-testid="stMetric"] { border-left-color: #E0533D; }
[data-testid="stAppDeployButton"], footer { display: none !important; visibility: hidden; }
h2 { border-bottom: 3px solid #1E6FD9; padding-bottom: 6px; display: inline-block; font-size: 1.35rem !important; }
[data-testid="stSidebar"] h2 { border-bottom: none; font-size: 1.5rem !important; }
[data-testid="stDataFrame"] { border: 1px solid #E1E8F2; border-radius: 10px; overflow: hidden; }
.foot { text-align: center; color: #8793A5; font-size: .8rem; margin-top: 28px; padding-top: 12px; border-top: 1px solid #E1E8F2; }
.banner { background: linear-gradient(100deg, #0F3D91 0%, #1E6FD9 55%, #00A88F 100%); color: #fff;
          padding: 22px 28px; border-radius: 16px; margin-bottom: 14px; box-shadow: 0 6px 18px rgba(15,61,145,.25); }
.banner h1 { color: #fff !important; margin: 0; font-size: 2rem; padding: 0; }
.banner p { color: #DCE9FF !important; margin: 4px 0 0 0; font-size: .92rem; }
.ticker { overflow: hidden; background: #F2F5FA; border: 1px solid #E1E8F2; border-radius: 10px;
          padding: 9px 0; margin-bottom: 16px; }
.ticker-track { display: inline-block; white-space: nowrap; animation: scroll 38s linear infinite; }
.ticker:hover .ticker-track { animation-play-state: paused; }
.ticker-item { display: inline-block; margin: 0 26px; font-size: .9rem; font-weight: 600; color: #1B2430; }
.ticker-item b { color: #00A88F; }
@keyframes scroll { from { transform: translateX(0); } to { transform: translateX(-50%); } }
.mp { margin: 7px 0 10px 0; }
.mp-name { font-size: .85rem; font-weight: 600; color: #1B2430; }
.mp-bar { background: #E1E8F2; border-radius: 6px; height: 7px; margin: 4px 0 2px 0; overflow: hidden; }
.mp-bar span { display: block; height: 100%; border-radius: 6px; background: linear-gradient(90deg, #1E6FD9, #00A88F); }
.mp-bar.warn span { background: linear-gradient(90deg, #F28C28, #E0533D); }
.mp-val { font-size: .75rem; color: #5B6778; }
[data-testid="stMetricValue"] { font-size: 1.55rem; }
[data-testid="stMetricValue"] > div { overflow: visible !important; text-overflow: clip !important;
                                      white-space: nowrap !important; }
[data-testid="stMetricLabel"] p { font-size: 0.85rem; color: #5B6778; }
.block-container { padding-top: 2.2rem; max-width: 1250px; }
.sec { font-size: 0.8rem; font-weight: 700; letter-spacing: .06em; color: #5B6778; text-transform: uppercase;
       margin: 14px 0 4px 0; }
</style>
""", unsafe_allow_html=True)

PRESET_CATS = ["Bakery", "Frozen Food", "Tea & Coffee", "Spices & Masala", "Cooking Oil & Ghee",
               "Baby Products", "Stationery", "Pet Food", "Medicines (OTC)", "Cosmetics",
               "Fruits & Vegetables", "Meat & Eggs", "Rice & Pulses", "Cleaning Supplies"]

BLUE, TEAL, ORANGE = "#1E6FD9", "#00A88F", "#F28C28"


def trend_chart(tr):
    """Revenue and profit lines."""
    d = tr.reset_index()
    d = d.rename(columns={d.columns[0]: "Date"})
    d = d.rename(columns={"revenue": "Revenue", "profit": "Profit"})
    keep = [c for c in ["Revenue", "Profit"] if c in d.columns]
    if alt is None:
        st.line_chart(tr)
        return
    long = d.melt("Date", value_vars=keep, var_name="Measure", value_name="Rs")
    ch = (alt.Chart(long).mark_line(point=True, strokeWidth=2.5)
          .encode(x=alt.X("Date:T", title=None), y=alt.Y("Rs:Q", title="Rs"),
                  color=alt.Color("Measure:N", scale=alt.Scale(domain=keep, range=[BLUE, TEAL]),
                                  legend=alt.Legend(orient="top", title=None)),
                  tooltip=["Date:T", "Measure:N", alt.Tooltip("Rs:Q", format=",.0f")])
          .properties(height=320))
    st.altair_chart(ch, use_container_width=True)


def bar_chart(series, color=BLUE, pct=False, height=320):
    """Horizontal bar chart, largest on top, with value labels."""
    d = series.rename("value").rename_axis("label").reset_index()
    if alt is None:
        st.bar_chart(series)
        return
    fmt = ".1f" if pct else ",.0f"
    base = alt.Chart(d).encode(
        y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
        x=alt.X("value:Q", title=None, scale=alt.Scale(domain=[0, float(d["value"].max()) * 1.2 or 1])))
    bars = base.mark_bar(color=color, cornerRadiusEnd=4).encode(
        tooltip=["label:N", alt.Tooltip("value:Q", format=fmt)])
    text = base.mark_text(align="left", dx=4, color="#1B2430").encode(text=alt.Text("value:Q", format=fmt))
    st.altair_chart((bars + text).properties(height=max(height, 28 * len(d))), use_container_width=True)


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


STARTER = {  # category: [(name, cost, sell, reorder_level, popularity)]
    "Bakery": [("Sliced Bread Large", 150, 175, 25, 4), ("Cake Rusk Pack", 190, 230, 20, 2),
               ("Tea Biscuits Family", 70, 90, 30, 3), ("Plain Bun (6 pc)", 90, 120, 20, 2), ("Fruit Cake Slice", 55, 80, 15, 1)],
    "Tea & Coffee": [("Tea Leaves 950g", 1350, 1560, 12, 3), ("Tea Bags (100)", 420, 520, 15, 2),
                     ("Instant Coffee 100g", 760, 920, 10, 1), ("Green Tea 25 Bags", 230, 290, 12, 1), ("Whitener 1kg", 880, 1040, 12, 2)],
    "Spices & Masala": [("Red Chilli Powder 200g", 210, 270, 15, 3), ("Turmeric Powder 100g", 120, 160, 15, 2),
                        ("Biryani Masala 50g", 90, 125, 20, 3), ("Garam Masala 50g", 100, 140, 15, 2), ("Salt Iodized 800g", 45, 60, 30, 4)],
    "Cooking Oil & Ghee": [("Cooking Oil 1L", 520, 575, 25, 4), ("Cooking Oil 5L Pouch", 2480, 2700, 10, 2),
                           ("Banaspati Ghee 1kg", 560, 625, 15, 2), ("Desi Ghee 500g", 1250, 1450, 8, 1)],
    "Pulses & Rice": [("Basmati Rice 5kg", 1650, 1850, 12, 3), ("Daal Chana 1kg", 280, 330, 20, 3),
                      ("Daal Masoor 1kg", 300, 350, 20, 2), ("Daal Moong 1kg", 310, 365, 15, 2), ("White Chana 1kg", 340, 395, 15, 1)],
    "Baby Products": [("Baby Diapers M (40)", 1650, 1950, 10, 2), ("Baby Wipes (72)", 280, 360, 12, 2),
                      ("Baby Milk Powder 400g", 1400, 1620, 8, 1), ("Baby Lotion 200ml", 360, 450, 8, 1), ("Feeding Bottle", 330, 430, 6, 0.3)],
    "Frozen Food": [("Chicken Nuggets 500g", 780, 940, 10, 2), ("Frozen Paratha (5)", 300, 380, 15, 3),
                    ("Seekh Kabab 12pc", 650, 790, 10, 2), ("Frozen Samosa (20)", 560, 690, 10, 2), ("Ice Cream Tub 1L", 520, 650, 8, 1)],
    "Stationery": [("Notebook 200 Pages", 110, 150, 25, 3), ("Ball Pen (Pack of 10)", 90, 130, 20, 2),
                   ("Marker Pen", 60, 90, 15, 1), ("A4 Paper Ream", 1050, 1250, 6, 1), ("Geometry Box", 140, 200, 8, 0.4)],
    "Cosmetics": [("Face Cream 50ml", 260, 360, 10, 1), ("Lipstick", 280, 420, 6, 0.7),
                  ("Hair Oil 200ml", 190, 260, 12, 2), ("Nail Polish", 120, 190, 8, 0.5), ("Perfume Body Spray", 380, 520, 8, 1)],
    "Medicines (OTC)": [("Paracetamol Strip", 18, 25, 40, 4), ("ORS Sachet", 20, 30, 30, 3),
                        ("Antiseptic Cream", 85, 120, 10, 1), ("Cough Syrup 120ml", 160, 215, 10, 1), ("Bandage Roll", 35, 55, 15, 1)],
}


def _find(cols, *words):
    for c in cols:
        if any(w in c.lower() for w in words):
            return c
    return None


def seed_starter_items(db):
    """Add the starter catalog (products + stock + sample sales). Skips names that already exist."""
    import random
    from datetime import timedelta
    random.seed(11)
    con = sqlite3.connect(db)
    cur = con.cursor()
    pcols = [r[1] for r in cur.execute("PRAGMA table_info(products)")]
    existing = {r[0].lower() for r in cur.execute("SELECT product_name FROM products")}
    new = []   # (id, cost, sell, popularity)
    next_id = cur.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM products").fetchone()[0]
    for cat, items in STARTER.items():
        for name, cost, sell, ro, pop in items:
            if name.lower() in existing:
                continue
            vals = {"product_id": next_id, "product_name": name, "category": cat, "cost_price": cost,
                    "sell_price": sell, "reorder_level": ro, "stock_qty": int(ro * random.choice([0.5, 1.5, 3, 5]))}
            use = {k: v for k, v in vals.items() if k in pcols}
            cur.execute(f"INSERT INTO products ({', '.join(use)}) VALUES ({', '.join('?' * len(use))})", list(use.values()))
            if "stock_qty" not in pcols:   # stock lives in the inventory table
                cur.execute("INSERT INTO inventory (product_id, stock_qty) VALUES (?, ?)", (next_id, vals["stock_qty"]))
            new.append((next_id, cost, sell, pop))
            next_id += 1
    n_sales = 0
    scols_info = list(cur.execute("PRAGMA table_info(sales)"))
    scols = [r[1] for r in scols_info]
    c_date, c_pid = _find(scols, "date"), "product_id" if "product_id" in scols else None
    c_qty = _find(scols, "qty", "quantity", "units")
    tmpl = cur.execute("SELECT * FROM sales LIMIT 1").fetchone()
    if new and c_date and c_pid and c_qty and tmpl:
        tmpl = dict(zip(scols, tmpl))
        pk = [r[1] for r in scols_info if r[5] == 1]
        lo, hi = cur.execute(f"SELECT MIN({c_date}), MAX({c_date}) FROM sales").fetchone()
        sample_date = str(tmpl[c_date])
        d0, d1 = pd.to_datetime(lo).date(), pd.to_datetime(hi).date()
        rows = []
        for pid, cost, sell, pop in new:
            d = d0
            while d <= d1:
                if pop > 0 and random.random() < min(0.9, 0.18 * pop + 0.08):
                    q = max(1, int(random.gauss(2 * pop + 1, 1.5)))
                    r = dict(tmpl)
                    r[c_date] = d.isoformat() if len(sample_date) <= 10 else d.isoformat() + sample_date[10:]
                    r[c_pid], r[c_qty] = pid, q
                    for c in scols:
                        lc = c.lower()
                        if c in (c_date, c_pid, c_qty) or c in pk:
                            continue
                        if "cost" in lc:
                            r[c] = cost
                        elif "price" in lc:
                            r[c] = sell
                        elif any(w in lc for w in ("revenue", "total", "amount", "sales")):
                            r[c] = q * sell
                        elif "profit" in lc:
                            r[c] = q * (sell - cost)
                    rows.append(r)
                d += timedelta(days=1)
        use_cols = [c for c in scols if c not in pk]
        cur.executemany(f"INSERT INTO sales ({', '.join(use_cols)}) VALUES ({', '.join('?' * len(use_cols))})",
                        [[r[c] for c in use_cols] for r in rows])
        n_sales = len(rows)
    con.commit()
    con.close()
    return len(new), n_sales


@st.cache_data
def get_data():
    return an.load_data(DB_PATH)


all_sales, products = get_data()

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")
st.sidebar.markdown('<div class="sec">Period & category</div>', unsafe_allow_html=True)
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
st.sidebar.markdown('<div class="sec">Stock alerts</div>', unsafe_allow_html=True)
low_days = st.sidebar.slider("Low-stock alert (days of cover)", 3, 21, 7)
over_days = st.sidebar.slider("Overstock alert (days of cover)", 45, 240, 90)
st.sidebar.markdown('<div class="sec">Product filters</div>', unsafe_allow_html=True)
search = st.sidebar.text_input("Product search")
move_sel = st.sidebar.multiselect("Product movement", ["Fast", "Medium", "Slow", "Dead"],
                                  default=["Fast", "Medium", "Slow", "Dead"])
low_only = st.sidebar.checkbox("Low-stock items only")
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

import html as _html

st.markdown(f"""
<div class="banner">
  <h1>🛒 Retail Sales Analytics Dashboard</h1>
  <p>{start} to {end} &nbsp;|&nbsp; {len(sel_cats)} categories selected &nbsp;|&nbsp; Version 4</p>
</div>""", unsafe_allow_html=True)

_fast = _move_all[_move_all["movement"] == "Fast"].sort_values("units_30d", ascending=False).head(8)
_slow = _move_all[_move_all["movement"].isin(["Slow", "Dead"])].sort_values("stock_value", ascending=False).head(5)

if not _fast.empty:
    _items = "".join(f'<span class="ticker-item">🔥 {_html.escape(str(r.product_name))} '
                     f'<b>{int(r.units_30d)} units</b> (30 days)</span>' for r in _fast.itertuples())
    st.markdown(f'<div class="ticker"><div class="ticker-track">{_items}{_items}</div></div>',
                unsafe_allow_html=True)


def _side_list(df, title, warn=False):
    if df.empty:
        return
    top = max(float(df["units_30d"].max()), 1.0)
    rows = "".join(
        f'<div class="mp"><div class="mp-name">{_html.escape(str(r.product_name))}</div>'
        f'<div class="mp-bar{" warn" if warn else ""}"><span style="width:{max(4, r.units_30d / top * 100):.0f}%"></span></div>'
        f'<div class="mp-val">{int(r.units_30d)} units (30 days) | stock {int(r.stock_qty)}</div></div>'
        for r in df.itertuples())
    st.sidebar.markdown(f'<div class="sec">{title}</div>{rows}', unsafe_allow_html=True)


st.sidebar.markdown("---")
_side_list(_fast.head(6), "🔥 Fast-moving products")
_side_list(_slow, "🐢 Slow / dead products", warn=True)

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

_m = _move_all
_low_n = int((products["stock_qty"] <= products["reorder_level"]).sum())
_dead_n = int((_m["movement"] == "Dead").sum())
_tied = _m[_m["movement"].isin(["Slow", "Dead"])]["stock_value"].sum()
d1, d2, d3, d4 = st.columns(4)
d1.metric("Low-stock items", _low_n)
d2.metric("Dead stock items", _dead_n)
d3.metric("Money in slow + dead stock", f"Rs {_tied:,.0f}")
d4.metric("Total products", len(products))

tab_sales, tab_products, tab_move, tab_inv, tab_edit, tab_add = st.tabs(
    ["📈 Sales & Margin", "🏆 Products", "🔄 Product Movement", "⚠️ Inventory Alerts",
     "✏️ Edit Products", "➕ Add Product"]
)

# ---------------- Sales & margin ----------------
with tab_sales:
    st.subheader("Revenue and profit trend")
    trend_chart(an.sales_trend(sales, freq))
    left, right = st.columns(2)
    cat = an.category_summary(sales)
    with left:
        st.subheader("Revenue by category")
        bar_chart(cat["revenue"], BLUE)
    with right:
        st.subheader("Margin % by category")
        bar_chart(cat["margin_pct"], TEAL, pct=True)
    st.dataframe(cat.style.format({"revenue": "{:,.0f}", "profit": "{:,.0f}", "margin_pct": "{:.1f}%"}),
                 use_container_width=True)

# ---------------- Products ----------------
with tab_products:
    ps = an.product_summary(sales)
    left, right = st.columns(2)
    with left:
        st.subheader(f"Top {top_n} by revenue")
        bar_chart(ps.head(top_n).set_index("product_name")["revenue"], BLUE)
    with right:
        st.subheader(f"Top {top_n} by margin % (min 20 units)")
        best = ps[ps["units"] >= 20].sort_values("margin_pct", ascending=False).head(top_n)
        bar_chart(best.set_index("product_name")["margin_pct"], TEAL, pct=True)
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

    st.subheader("Reorder list (ready to send to your supplier)")
    reorder = products[products["stock_qty"] <= products["reorder_level"]].copy()
    reorder["suggested_order_qty"] = (reorder["reorder_level"] * 2 - reorder["stock_qty"]).clip(lower=1)
    reorder["order_cost"] = reorder["suggested_order_qty"] * reorder["cost_price"]
    reorder = reorder[["product_name", "category", "stock_qty", "reorder_level",
                       "suggested_order_qty", "order_cost"]]
    if reorder.empty:
        st.success("No items need reordering right now.")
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
    st.subheader("Starter catalog for your shop")
    st.caption("Adds 49 common shop items in one click across Bakery, Tea & Coffee, Spices, Cooking Oil, "
               "Pulses & Rice, Baby Products, Frozen Food, Stationery, Cosmetics and Medicines (OTC). "
               "Items that already exist are skipped.")
    if st.session_state.pop("seed_msg", None):
        st.success(st.session_state.get("seed_info", "Items add ho gaye."))
    if st.button("➕ Load starter items"):
        try:
            n_p, n_s = seed_starter_items(DB_PATH)
            st.cache_data.clear()
            st.session_state["seed_msg"] = True
            st.session_state["seed_info"] = (f"{n_p} new items added with {n_s} sample sales rows."
                                             if n_p else "All starter items already exist.")
            st.rerun()
        except Exception as e:
            st.error(f"Could not add items: {e}")
    st.markdown("---")
    st.subheader("Add a new product")
    if st.session_state.pop("added_msg", None):
        st.success("Product added. The dashboard is updated.")
    with st.form("add_product_form", clear_on_submit=True):
        new_name = st.text_input("Product name")
        _cat_options = sorted(set(products["category"].unique()) | set(PRESET_CATS))
        cat_choice = st.selectbox("Category", _cat_options + ["+ New category"])
        new_cat = st.text_input("New category name (only if '+ New category' is selected above)")
        f1, f2 = st.columns(2)
        new_cost = f1.number_input("Cost price", min_value=0.0, step=1.0)
        new_sell = f2.number_input("Sell price", min_value=0.0, step=1.0)
        f3, f4 = st.columns(2)
        new_stock = f3.number_input("Stock", min_value=0, step=1)
        new_reorder = f4.number_input("Reorder level", min_value=0, step=1, value=20)
        submitted = st.form_submit_button("Save product")
    if submitted:
        final_cat = new_cat.strip() if cat_choice == "+ New category" else cat_choice
        if not new_name.strip() or not final_cat:
            st.error("Product name and category are required.")
        elif new_sell <= new_cost:
            st.error("Sell price must be higher than cost price.")
        elif new_name.strip().lower() in products["product_name"].str.lower().values:
            st.error("A product with this name already exists.")
        else:
            try:
                add_product(DB_PATH, new_name.strip(), final_cat, float(new_cost), float(new_sell),
                            int(new_stock), int(new_reorder))
                st.cache_data.clear()
                st.session_state["added_msg"] = True
                st.rerun()
            except Exception as e:
                st.error(f"Could not save: {e}")


st.markdown('<div class="foot">Retail Sales Analytics Dashboard &nbsp;|&nbsp; Data: retail.db &nbsp;|&nbsp; '
            'Movement is based on the last 30 days of sales</div>', unsafe_allow_html=True)
