import json
from pathlib import Path
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl — CFO Dashboard", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "zippto_clean.duckdb"
COST_PATH = ROOT / "data" / "cost_sheet.json"

cost = json.loads(COST_PATH.read_text(encoding="utf-8")) if COST_PATH.exists() else {
    "gross_margin_on_goods": 0.22,
    "packaging_cost_per_order": 7.0,
    "night_store_cost_per_store_per_night_inr": 2300.0,
}
GM = float(cost["gross_margin_on_goods"])
PKG = float(cost["packaging_cost_per_order"])
STORE_NIGHT_COST = float(cost["night_store_cost_per_store_per_night_inr"])

st.title("Zippto Night Owl — Unit Economics & Experiment Readout")
st.caption("Post-launch window: 2026-09-28+ IST | Night window: 00:00–03:59 IST | Refunds linked via -R parent_order_id")

if not DB_PATH.exists():
    st.error(f"Missing DuckDB file at {DB_PATH}. Run notebooks/clean_m1.py first.")
    st.stop()

con = duckdb.connect(str(DB_PATH), read_only=True)

cities = ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
selected_city = st.sidebar.selectbox("City filter", cities)
window_mode = st.sidebar.radio("Time window", ["Since Launch (2026-09-28+)", "All 16 Weeks"], index=0)

where_city = "" if selected_city == "All" else f"AND city_clean = '{selected_city}'"
where_win = "AND since_launch" if window_mode.startswith("Since Launch") else ""

# KPI queries
kpi = con.execute(f"""
    SELECT
        COUNT(*) AS orders,
        SUM(net_gmv) AS net_gmv,
        100.0 * COUNT(*) FILTER (WHERE is_night) / NULLIF(COUNT(*), 0) AS night_share_pct,
        AVG(gmv) FILTER (WHERE NOT is_night) AS day_aov,
        AVG(gmv) FILTER (WHERE is_night) AS night_aov,
        100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) FILTER (WHERE NOT is_night) AS day_ontime,
        100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) FILTER (WHERE is_night) AS night_ontime,
        100.0 * SUM(refunded_gmv) FILTER (WHERE is_night) / NULLIF(SUM(gmv) FILTER (WHERE is_night), 0) AS night_refund_pct
    FROM orders_clean_delivered
    WHERE 1=1 {where_city} {where_win}
""").df().iloc[0]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Delivered Orders", f"{int(kpi['orders']):,}")
c2.metric("Net GMV (INR)", f"{kpi['net_gmv']/1e6:.2f}M")
c3.metric("Night Share", f"{kpi['night_share_pct']:.2f}%")
c4.metric("Night AOV", f"INR {kpi['night_aov']:.0f}", f"vs Day {kpi['day_aov']:.0f}")
c5.metric("Night Refund Rate", f"{kpi['night_refund_pct']:.2f}%", f"On-time {kpi['night_ontime']:.1f}%")

# CM including zero-order store-nights (since launch)
store_filter = "" if selected_city == "All" else f"WHERE city = '{selected_city}'"
store_where_city = "" if selected_city == "All" else f"AND store_city = '{selected_city}'"

night_store_sql = f"""
    WITH dates AS (
        SELECT DISTINCT date_ist FROM orders_clean_delivered WHERE since_launch
    ),
    night_stores AS (
        SELECT store_id, city AS store_city
        FROM stores
        WHERE COALESCE(night_enabled, FALSE) = TRUE
        {("AND city = '" + selected_city + "'") if selected_city != "All" else ""}
    ),
    spine AS (
        SELECT d.date_ist, s.store_id, s.store_city
        FROM dates d CROSS JOIN night_stores s
    ),
    night_orders_sn AS (
        SELECT date_ist, store_id, COUNT(*) AS night_orders
        FROM orders_clean_delivered
        WHERE since_launch AND is_night
        GROUP BY 1, 2
    )
    SELECT
        sp.date_ist,
        sp.store_id,
        sp.store_city,
        COALESCE(n.night_orders, 0) AS night_orders,
        {STORE_NIGHT_COST} AS store_night_cost
    FROM spine sp LEFT JOIN night_orders_sn n USING (date_ist, store_id)
"""

total_store_night_cost = float(con.execute(f"SELECT COALESCE(SUM(store_night_cost), 0) FROM ({night_store_sql})").fetchone()[0])

cm_df = con.execute(f"""
    SELECT
        is_night,
        COUNT(*) AS orders,
        SUM({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) AS net_revenue,
        SUM(r.rider_cost_per_order) AS rider_cost,
        COUNT(*) * {PKG} AS packaging_cost
    FROM orders_clean_delivered o
    LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
    WHERE 1=1 {where_city} {where_win}
    GROUP BY 1
    ORDER BY 1
""").df()

day_row = cm_df[cm_df["is_night"] == False].iloc[0]
night_row = cm_df[cm_df["is_night"] == True].iloc[0]

day_cm_order = (day_row["net_revenue"] - day_row["rider_cost"] - day_row["packaging_cost"]) / day_row["orders"]
night_cm_order = (night_row["net_revenue"] - night_row["rider_cost"] - night_row["packaging_cost"] - total_store_night_cost) / night_row["orders"]

st.subheader("Contribution Margin per Order (incl. Zero-Order Store-Nights)")
m1, m2 = st.columns(2)
m1.metric("Day CM / Order (INR)", f"{day_cm_order:.2f}")
m2.metric("Night CM / Order (INR)", f"{night_cm_order:.2f}", f"{night_cm_order - day_cm_order:+.2f} vs Day")

# Q7 City-level Night CM/order
city_cm = con.execute(f"""
    WITH order_cm AS (
        SELECT
            o.city_clean AS city,
            COUNT(*) AS night_orders,
            SUM(({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {PKG}) AS cm_before_store
        FROM orders_clean_delivered o
        LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
        WHERE o.since_launch AND o.is_night
        GROUP BY 1
    ),
    store_costs AS (
        SELECT store_city AS city, SUM(store_night_cost) AS store_cost
        FROM ({night_store_sql})
        GROUP BY 1
    )
    SELECT
        oc.city,
        oc.night_orders,
        ROUND((oc.cm_before_store - COALESCE(sc.store_cost, 0)) / oc.night_orders, 2) AS cm_per_night_order
    FROM order_cm oc LEFT JOIN store_costs sc USING (city)
    ORDER BY cm_per_night_order ASC
""").df()

col_l, col_r = st.columns(2)
with col_l:
    fig_city = px.bar(
        city_cm, x="city", y="cm_per_night_order",
        title="Night Contribution Margin / Order by City (Q7)",
        labels={"cm_per_night_order": "CM / Night Order (INR)", "city": "City"},
    )
    fig_city.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig_city, width='stretch')

with col_r:
    hourly = con.execute(f"""
        SELECT hour_ist, COUNT(*) AS orders
        FROM orders_clean_delivered
        WHERE 1=1 {where_city} {where_win}
        GROUP BY 1 ORDER BY 1
    """).df()
    fig_hr = px.bar(hourly, x="hour_ist", y="orders", title="Orders by Hour (IST)")
    st.plotly_chart(fig_hr, width='stretch')

# M4 Experiment readout
st.subheader("M4 Experiment Readout: free_delivery vs. control")
exp_summary = pd.DataFrame([
    {"Group": "control", "Users": 20902, "Night Orders / User": 0.6501, "GMV / User (INR)": 308.51, "CM ex-store / User (INR)": 40.30, "Avg Fee (INR)": 25.00},
    {"Group": "free_delivery", "Users": 21098, "Night Orders / User": 0.7467, "GMV / User (INR)": 355.09, "CM ex-store / User (INR)": 27.82, "Avg Fee (INR)": 0.00},
])
st.dataframe(exp_summary, width='stretch', hide_index=True)
st.info("SRM check: PASS (chi2=0.9147, p=0.3389). Lift: +14.85% night orders/user (p=1.66e-10), but CM ex-store/user drops -30.96% (-INR 12.48/user, p=5.50e-48). Recommendation: Do not roll out free_delivery.")

con.close()

