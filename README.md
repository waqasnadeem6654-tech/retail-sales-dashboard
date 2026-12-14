# Retail Sales Analytics Dashboard

![Profile Views](https://komarev.com/ghpvc/?username=waqasnadeem6654-tech&label=Profile%20Views&color=blue&style=flat)
**Customer:** Retail shop / FMCG distributor
**Stack:** Python, pandas, SQL (SQLite), Streamlit
[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](APNA-LINK)
## Problem
Shop owners usually make sales and stock reports by hand in Excel. This is slow,
and slow-moving stock or items about to run out are noticed too late.

## What the dashboard shows
1. **KPIs:** revenue, gross profit, margin %, units sold, transactions
2. **Sales and margin:** trend (daily/weekly/monthly), revenue and margin % by category
3. **Products:** top 10 by revenue, top 10 by margin %, full product report (CSV download)
4. **Product movement:** every product classified as Fast / Medium / Slow / Dead
   (based on last 30 and 60 days of sales), plus money tied up in slow/dead stock
5. **Inventory alerts:** low stock (reorder now), dead stock, overstock (adjustable thresholds), CSV download

## Project structure
| File | Purpose |
|------|---------|
| `generate_data.py` | Creates sample `retail.db` (products, sales, inventory tables) |
| `analytics.py` | SQL queries + pandas logic (KPIs, movement, alerts) |
| `app.py` | Streamlit dashboard (UI) |
| `requirements.txt` | Dependencies |

## How to run
```bash
pip install -r requirements.txt
python generate_data.py
streamlit run app.py
```

## SQL integration
Data is read from SQLite with `pandas.read_sql` using JOIN queries
(`sales` + `products` + `inventory`). To use a real shop database, keep the same
3 tables (or change the queries in `analytics.py`).

## Business logic
- Revenue = quantity x unit price x (1 - discount)
- Profit = revenue - quantity x cost price
- Days of cover = current stock / average daily sales (last 30 days)
- Dead stock = no sale in 60 days; Slow = bottom 25% of 30-day units; Fast = top 25%
- Low-stock alert = stock <= reorder level OR days of cover below threshold

## Measurable value
| Metric | Before (manual) | With dashboard |
|--------|-----------------|----------------|
| Weekly reporting time | 2-3 hours in Excel | Under 1 minute (auto-refresh) |
| Stock visibility | Checked by walking/counting | Live alerts for every product |
| Slow-moving stock detection | After months | Within 30-60 days, with Rs value |

*(Before-figures are estimates; replace them with real numbers from your customer if you have them.)*

## Future improvements
Demand forecasting, supplier-wise reorder suggestions, user login, PostgreSQL/MySQL support.
