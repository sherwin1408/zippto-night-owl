import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
COST = json.loads((ROOT / "data" / "cost_sheet.json").read_text(encoding="utf-8"))
GM = float(COST["gross_margin_on_goods"])
PKG = float(COST["packaging_cost_per_order"])
STORE_NIGHT_COST = float(COST["night_store_cost_per_store_per_night_inr"])

con = duckdb.connect(str(ROOT / "data" / "zippto_clean.duckdb"), read_only=True)

# 1. M4 Conversion, Frequency, AOV, CM + Weekly Novelty Check
exp_df = con.execute(f"""
    WITH night_orders AS (
        SELECT
            o.customer_id,
            COUNT(*) AS night_orders,
            SUM(o.gmv) AS night_gmv,
            SUM(({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {PKG}) AS night_cm_ex_store
        FROM orders_clean_delivered o
        LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
        WHERE o.since_launch AND o.is_night
        GROUP BY 1
    )
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders,
        CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1 ELSE 0 END AS converted,
        COALESCE(n.night_gmv, 0.0) AS night_gmv,
        COALESCE(n.night_cm_ex_store, 0.0) AS night_cm_ex_store
    FROM experiment_assignment ea
    LEFT JOIN night_orders n USING (customer_id)
""").df()

ctrl = exp_df[exp_df["experiment_group"] == "control"]
trt = exp_df[exp_df["experiment_group"] == "free_delivery"]

def two_sample_line(label, a, b):
    t, p = stats.ttest_ind(b, a, equal_var=False)
    diff = b.mean() - a.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    lo, hi = diff - 1.96 * se, diff + 1.96 * se
    lift = (diff / a.mean() * 100.0) if a.mean() != 0 else np.nan
    return f"{label}: control={a.mean():.4f}, free_delivery={b.mean():.4f}, diff={diff:+.4f} ({lift:+.2f}%), 95% CI=[{lo:+.4f}, {hi:+.4f}], p={p:.4e}"

weekly_exp = con.execute(f"""
    WITH users AS (
        SELECT experiment_group, COUNT(*) AS n_users
        FROM experiment_assignment
        GROUP BY 1
    ),
    wk AS (
        SELECT
            DATE_TRUNC('week', o.date_ist)::DATE AS week_start,
            ea.experiment_group,
            COUNT(*) AS night_orders,
            COUNT(DISTINCT o.customer_id) AS active_users,
            SUM(({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {PKG}) AS cm_ex_store
        FROM orders_clean_delivered o
        JOIN experiment_assignment ea USING (customer_id)
        LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
        WHERE o.since_launch AND o.is_night
        GROUP BY 1, 2
    )
    SELECT
        wk.week_start,
        wk.experiment_group,
        ROUND(wk.active_users * 100.0 / u.n_users, 2) AS conversion_pct,
        ROUND(wk.night_orders * 1.0 / u.n_users, 4) AS orders_per_user,
        ROUND(wk.cm_ex_store / wk.night_orders, 2) AS cm_per_order
    FROM wk JOIN users u USING (experiment_group)
    ORDER BY 1, 2
""").df()

# 2. M2 Unit Economics by Hour Band
hour_band = con.execute(f"""
    SELECT
        CASE
            WHEN hour_ist BETWEEN 0 AND 3 THEN '00-03 Night'
            WHEN hour_ist BETWEEN 6 AND 11 THEN '06-11 Morning'
            WHEN hour_ist BETWEEN 12 AND 17 THEN '12-17 Afternoon'
            ELSE '18-23 Evening'
        END AS hour_band,
        COUNT(*) AS orders,
        ROUND(AVG(gmv), 2) AS aov,
        ROUND(AVG(({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {PKG}), 2) AS cm_ex_store_per_order
    FROM orders_clean_delivered o
    LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
    WHERE o.since_launch
    GROUP BY 1
    ORDER BY 1
""").df()

# 3. Bonus: Do night users order more during the day too?
bonus = con.execute("""
    WITH cust AS (
        SELECT
            customer_id,
            BOOL_OR(is_night) AS is_night_user,
            COUNT(*) FILTER (WHERE NOT is_night) AS day_orders,
            COUNT(*) AS total_orders
        FROM orders_clean_delivered
        WHERE since_launch
        GROUP BY 1
    )
    SELECT
        is_night_user,
        COUNT(*) AS customers,
        ROUND(AVG(day_orders), 2) AS avg_day_orders,
        ROUND(AVG(total_orders), 2) AS avg_total_orders
    FROM cust
    GROUP BY 1
    ORDER BY 1 DESC
""").df()

# 4. Pre-aggregated snapshot for Streamlit Cloud (no DuckDB needed in cloud!)
snap_df = con.execute(f"""
    SELECT
        CAST(DATE_TRUNC('week', o.date_ist)::DATE AS VARCHAR) AS week_start,
        o.city_clean AS city,
        CASE
            WHEN o.hour_ist BETWEEN 0 AND 3 THEN '00-03 Night'
            WHEN o.hour_ist BETWEEN 6 AND 11 THEN '06-11 Morning'
            WHEN o.hour_ist BETWEEN 12 AND 17 THEN '12-17 Afternoon'
            ELSE '18-23 Evening'
        END AS hour_band,
        COALESCE(ea.experiment_group, 'unassigned') AS experiment_group,
        COUNT(*) AS orders,
        COUNT(DISTINCT o.customer_id) AS unique_customers,
        SUM(o.gmv) AS gmv,
        SUM(o.net_gmv) AS net_gmv,
        SUM(o.refunded_gmv) AS refunded_gmv,
        SUM(CASE WHEN o.delivered_minutes <= o.promised_minutes THEN 1 ELSE 0 END) AS ontime_orders,
        SUM(({GM} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {PKG}) AS cm_ex_store
    FROM orders_clean_delivered o
    LEFT JOIN experiment_assignment ea USING (customer_id)
    LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
    WHERE o.since_launch
    GROUP BY 1, 2, 3, 4
""").df()

repeat_by_city = con.execute("""
    WITH c AS (
        SELECT city_clean AS city, customer_id, COUNT(*) AS n
        FROM orders_clean_delivered
        WHERE since_launch AND is_night
        GROUP BY 1, 2
    )
    SELECT city, ROUND(100.0 * AVG(CASE WHEN n >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_pct
    FROM c GROUP BY 1
""").df()

con.close()

# Write report extras
lines = [
    "=== M4 Conversion & Frequency (since launch) ===",
    two_sample_line("Conversion (any night order)", ctrl["converted"], trt["converted"]),
    two_sample_line("Frequency (orders/user)", ctrl["night_orders"], trt["night_orders"]),
    two_sample_line(
        "Frequency among converters",
        ctrl[ctrl["converted"] == 1]["night_orders"],
        trt[trt["converted"] == 1]["night_orders"],
    ),
    "\n=== M4 Weekly Novelty Check ===",
    weekly_exp.to_string(index=False),
    "\n=== M2 Unit Economics by Hour Band (ex-store) ===",
    hour_band.to_string(index=False),
    "\n=== Bonus: Day Orders — Night Users vs Day-Only Users ===",
    bonus.to_string(index=False),
]
(ROOT / "report" / "submission_extras.txt").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))

# Save compact snapshot JSON for Streamlit Cloud
snapshot = {
    "agg": snap_df.to_dict(orient="records"),
    "weekly_exp": weekly_exp.assign(week_start=weekly_exp["week_start"].astype(str)).to_dict(orient="records"),
    "repeat_by_city": dict(zip(repeat_by_city["city"], repeat_by_city["night_repeat_pct"])),
}
(ROOT / "data" / "dashboard_snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
print("\nSaved data/dashboard_snapshot.json and report/submission_extras.txt")