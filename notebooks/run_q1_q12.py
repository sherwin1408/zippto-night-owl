import json
from pathlib import Path
import duckdb

cost = json.loads(Path("data/cost_sheet.json").read_text(encoding="utf-8"))
gm = float(cost["gross_margin_on_goods"])
pkg = float(cost["packaging_cost_per_order"])
store_night_cost = float(cost["night_store_cost_per_store_per_night_inr"])

con = duckdb.connect("data/zippto_clean.duckdb")

# 1. Check hour distributions for app vs legacy_pos (timezone sanity check)
print("=== Hour distribution: legacy_pos vs app (all clean delivered) ===")
print(con.execute("""
    SELECT source_system, hour_ist, COUNT(*) AS orders
    FROM orders_clean_delivered
    GROUP BY 1, 2
    ORDER BY 1, 2
""").df().pivot(index="hour_ist", columns="source_system", values="orders").head(8))

# 2. Q1-Q5, Q8-Q12 via DuckDB SQL
q1 = con.execute("SELECT COUNT(*) FROM orders_clean_delivered").fetchone()[0]

q2 = con.execute("""
    SELECT city_clean AS city, ROUND(SUM(net_gmv), 2) AS net_gmv
    FROM orders_clean_delivered
    WHERE since_launch
    GROUP BY 1
    ORDER BY net_gmv DESC
""").df()

q3 = con.execute("""
    SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_share_pct
    FROM orders_clean_delivered
    WHERE since_launch
""").fetchone()[0]

q4 = con.execute("""
    SELECT is_night, ROUND(AVG(gmv), 2) AS aov_gmv, COUNT(*) AS orders
    FROM orders_clean_delivered
    WHERE since_launch
    GROUP BY 1
    ORDER BY 1
""").df()

q5 = con.execute("""
    SELECT is_night,
           ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
    FROM orders_clean_delivered
    WHERE since_launch
    GROUP BY 1
    ORDER BY 1
""").df()

q8 = con.execute("""
    WITH cust_night AS (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM orders_clean_delivered
        WHERE since_launch AND is_night
        GROUP BY 1
    )
    SELECT ROUND(100.0 * AVG(CASE WHEN night_orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS repeat_rate_pct,
           COUNT(*) AS night_customers
    FROM cust_night
""").df()

q9 = con.execute("""
    SELECT is_night,
           SUM(gmv) AS gmv,
           SUM(refunded_gmv) AS refunded_gmv,
           ROUND(100.0 * SUM(refunded_gmv) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
    FROM orders_clean_delivered
    WHERE since_launch
    GROUP BY 1
    ORDER BY 1
""").df()

# Q6 & Q7: Contribution margin including zero-order night_enabled store-nights
con.execute(f"""
    CREATE OR REPLACE TEMP TABLE night_store_nights AS
    WITH dates AS (
        SELECT DISTINCT date_ist
        FROM orders_clean_delivered
        WHERE since_launch
    ),
    night_stores AS (
        SELECT store_id, city AS store_city
        FROM stores
        WHERE COALESCE(night_enabled, FALSE) = TRUE
    ),
    spine AS (
        SELECT d.date_ist, s.store_id, s.store_city
        FROM dates d
        CROSS JOIN night_stores s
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
        {store_night_cost} AS store_night_cost,
        CASE WHEN COALESCE(n.night_orders, 0) > 0
             THEN {store_night_cost} / n.night_orders
             ELSE 0.0 END AS cost_per_night_order
    FROM spine sp
    LEFT JOIN night_orders_sn n USING (date_ist, store_id)
""")

q6_night_cost_total = con.execute("SELECT SUM(store_night_cost) FROM night_store_nights").fetchone()[0]
q6_night_orders_total = con.execute("SELECT COUNT(*) FROM orders_clean_delivered WHERE since_launch AND is_night").fetchone()[0]

q6_day = con.execute(f"""
    SELECT
        ROUND(AVG(({gm} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {pkg}), 2) AS cm_per_day_order
    FROM orders_clean_delivered o
    LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
    WHERE o.since_launch AND NOT o.is_night
""").fetchone()[0]

q6_night_ex_store = con.execute(f"""
    SELECT
        SUM(({gm} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {pkg}) AS cm_before_store
    FROM orders_clean_delivered o
    LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
    WHERE o.since_launch AND o.is_night
""").fetchone()[0]

q6_night_cm_per_order = round((float(q6_night_ex_store) - float(q6_night_cost_total)) / q6_night_orders_total, 2)

q7 = con.execute(f"""
    WITH order_cm AS (
        SELECT
            o.city_clean AS city,
            o.date_ist,
            o.store_id,
            (({gm} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {pkg}) AS cm_before_store
        FROM orders_clean_delivered o
        LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
        WHERE o.since_launch AND o.is_night
    ),
    city_orders AS (
        SELECT city, COUNT(*) AS night_orders, SUM(cm_before_store) AS sum_cm_before_store
        FROM order_cm
        GROUP BY 1
    ),
    city_store_costs AS (
        SELECT store_city AS city, SUM(store_night_cost) AS city_store_night_cost
        FROM night_store_nights
        GROUP BY 1
    )
    SELECT
        co.city,
        co.night_orders,
        ROUND((co.sum_cm_before_store - COALESCE(cs.city_store_night_cost, 0)) / co.night_orders, 2) AS cm_per_night_order
    FROM city_orders co
    LEFT JOIN city_store_costs cs USING (city)
    ORDER BY cm_per_night_order ASC
""").df()

q12 = con.execute("""
    WITH night_cnt AS (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM orders_clean_delivered
        WHERE since_launch AND is_night
        GROUP BY 1
    ),
    joined AS (
        SELECT
            ea.experiment_group,
            ea.customer_id,
            COALESCE(nc.night_orders, 0) AS night_orders
        FROM experiment_assignment ea
        LEFT JOIN night_cnt nc USING (customer_id)
    )
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        ROUND(AVG(night_orders), 4) AS night_orders_per_user
    FROM joined
    GROUP BY 1
    ORDER BY 1
""").df()

print("\nQ1 (delivered 16w):", q1)
print("\nQ2 (Net GMV by city):\n", q2)
print("\nQ3 (Night share %):", q3)
print("\nQ4 (AOV):\n", q4)
print("\nQ5 (On-time %):\n", q5)
print(f"\nQ6 (CM/order): day={q6_day}, night (incl zero-order store-nights)={q6_night_cm_per_order}")
print("\nQ7 (CM/night order by city):\n", q7)
print("\nQ8 (Night repeat rate):\n", q8)
print("\nQ9 (Refund rate):\n", q9)
print("\nQ12 (Experiment night orders/user):\n", q12)
con.close()

