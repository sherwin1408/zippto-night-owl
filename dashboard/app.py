import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl — CFO Dashboard", layout="wide")

ROOT = Path(__file__).resolve().parent.parent
SNAP_PATH = ROOT / "data" / "dashboard_snapshot.json"

if not SNAP_PATH.exists():
    st.error("Missing data/dashboard_snapshot.json. Run notebooks/build_submission_extras.py first.")
    st.stop()

snap = json.loads(SNAP_PATH.read_text(encoding="utf-8"))
df = pd.DataFrame(snap["agg"])
weekly_exp = pd.DataFrame(snap["weekly_exp"])
repeat_by_city = snap["repeat_by_city"]

st.title("Zippto Night Owl — Unit Economics & Experiment Readout")
st.caption("Post-launch: 2026-09-28+ IST | Night window: 00:00–03:59 IST | Refunds linked via -R parent_order_id")

# M5 Filters
cities = sorted(df["city"].unique().tolist())
bands = sorted(df["hour_band"].unique().tolist())
weeks = sorted(df["week_start"].unique().tolist())
groups = sorted(df["experiment_group"].unique().tolist())

sel_cities = st.sidebar.multiselect("City", cities, default=cities)
sel_bands = st.sidebar.multiselect("Hour Band", bands, default=bands)
sel_weeks = st.sidebar.multiselect("Week", weeks, default=weeks)
sel_groups = st.sidebar.multiselect("Experiment Group", groups, default=groups)

fdf = df[
    df["city"].isin(sel_cities)
    & df["hour_band"].isin(sel_bands)
    & df["week_start"].isin(sel_weeks)
    & df["experiment_group"].isin(sel_groups)
]

if fdf.empty:
    st.warning("No data matches the current filters.")
    st.stop()

orders = int(fdf["orders"].sum())
gmv = float(fdf["gmv"].sum())
net_gmv = float(fdf["net_gmv"].sum())
aov = gmv / orders
cm_order = float(fdf["cm_ex_store"].sum()) / orders
ontime_pct = 100.0 * float(fdf["ontime_orders"].sum()) / orders
refund_pct = 100.0 * float(fdf["refunded_gmv"].sum()) / gmv if gmv else 0.0
night_repeat = sum(repeat_by_city.get(c, 0.0) for c in sel_cities) / len(sel_cities) if sel_cities else 0.0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Orders", f"{orders:,}")
c2.metric("Net GMV (INR)", f"{net_gmv/1e6:.2f}M")
c3.metric("AOV (INR)", f"{aov:.0f}")
c4.metric("CM ex-store / Order", f"INR {cm_order:.2f}")
c5.metric("On-Time %", f"{ontime_pct:.1f}%")
c6.metric("Night Repeat %", f"{night_repeat:.1f}%", f"Refund {refund_pct:.2f}%")

col1, col2 = st.columns(2)
with col1:
    by_city = fdf.groupby("city", as_index=False).agg(orders=("orders", "sum"), cm=("cm_ex_store", "sum"))
    by_city["cm_per_order"] = by_city["cm"] / by_city["orders"]
    fig1 = px.bar(by_city, x="city", y="cm_per_order", title="CM ex-store / Order by City (INR)")
    fig1.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig1, width="stretch")

with col2:
    by_band = fdf.groupby("hour_band", as_index=False).agg(orders=("orders", "sum"), cm=("cm_ex_store", "sum"))
    by_band["cm_per_order"] = by_band["cm"] / by_band["orders"]
    fig2 = px.bar(by_band, x="hour_band", y="cm_per_order", title="CM ex-store / Order by Hour Band (INR)")
    fig2.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig2, width="stretch")

st.subheader("M4 Experiment: Weekly Novelty Check (free_delivery vs. control)")
fig3 = px.line(
    weekly_exp, x="week_start", y="orders_per_user", color="experiment_group", markers=True,
    title="Night Orders / User by Week",
)
st.plotly_chart(fig3, width="stretch")

st.info(
    "Full fixed-cost Night CM/order (incl. ₹2,300/store-night across zero-order store-nights): **−₹21.52** vs. Day **+₹97.17**. "
    "M4 SRM: PASS (p=0.3389). Lift: +14.85% orders/user, but CM ex-store/user drops −30.96% (p=5.50e-48). Recommendation: Do NOT roll out free_delivery."
)