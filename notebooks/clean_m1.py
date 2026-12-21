from pathlib import Path
import duckdb
import pandas as pd

data_dir = Path("data")
orders = pd.read_csv(data_dir / "orders.csv", low_memory=False)

exact_dups = int(orders.duplicated().sum())
id_col = "order_id"
id_dups = orders[orders.duplicated(subset=[id_col], keep=False)]

print(f"Total raw rows: {len(orders):,}")
print(f"Exact duplicate rows: {exact_dups:,}")
print(f"Rows involved in duplicate order_id: {len(id_dups):,}")
print("Status breakdown inside duplicate order_id:")
print(id_dups.groupby([id_col, "status"]).size().unstack(fill_value=0).value_counts().head(10))

con = duckdb.connect("data/zippto_clean.duckdb")
con.execute("CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv_auto('data/orders.csv', ALL_VARCHAR=FALSE)")
con.execute("CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('data/stores.csv')")
con.execute("CREATE OR REPLACE TABLE riders AS SELECT * FROM read_csv_auto('data/riders.csv')")
con.execute("CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv_auto('data/customers.csv')")
con.execute("CREATE OR REPLACE TABLE experiment_assignment AS SELECT * FROM read_csv_auto('data/experiment_assignment.csv')")
con.execute("CREATE OR REPLACE TABLE cost_rider_by_hour AS SELECT * FROM read_csv_auto('data/cost_rider_by_hour.csv')")

print("\nSource system vs Z suffix:")
print(con.execute("""
    SELECT source_system,
           COUNT(*) AS rows,
           COUNT(*) FILTER (WHERE CAST(created_at AS VARCHAR) LIKE '%Z') AS z_rows
    FROM raw_orders
    GROUP BY 1
""").df())

con.execute("""
    CREATE OR REPLACE TABLE orders_dedup AS
    SELECT DISTINCT * FROM raw_orders
""")

con.execute("""
    CREATE OR REPLACE TABLE orders_ist AS
    SELECT
        *,
        CASE
            WHEN CAST(created_at AS VARCHAR) LIKE '%Z' OR source_system = 'legacy_pos'
                THEN (CAST(REPLACE(CAST(created_at AS VARCHAR), 'Z', '') AS TIMESTAMP) + INTERVAL '5 hours 30 minutes')
            ELSE CAST(created_at AS TIMESTAMP)
        END AS created_at_ist,
        CASE
            WHEN LOWER(TRIM(city)) IN ('mumbai', 'bombay') THEN 'Mumbai'
            WHEN LOWER(TRIM(city)) IN ('bengaluru', 'bangalore', 'blr') THEN 'Bengaluru'
            WHEN LOWER(TRIM(city)) IN ('gurugram', 'gurgaon') THEN 'Gurugram'
            WHEN LOWER(TRIM(city)) IN ('hyderabad', 'hyd') THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS city_clean
    FROM orders_dedup
""")

con.execute("""
    CREATE OR REPLACE TABLE refunds_by_order AS
    SELECT
        order_id,
        COUNT(*) AS refund_rows,
        SUM(ABS(gmv)) AS refunded_gmv
    FROM orders_ist
    WHERE status = 'REFUNDED' AND COALESCE(is_test, FALSE) = FALSE
    GROUP BY 1
""")

con.execute("""
    CREATE OR REPLACE TABLE orders_clean_delivered AS
    WITH ranked AS (
        SELECT
            o.*,
            EXTRACT(HOUR FROM o.created_at_ist) AS hour_ist,
            CAST(o.created_at_ist AS DATE) AS date_ist,
            (EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3) AS is_night,
            (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch,
            COALESCE(r.refunded_gmv, 0.0) AS refunded_gmv,
            (o.gmv - COALESCE(r.refunded_gmv, 0.0)) AS net_gmv,
            ROW_NUMBER() OVER (
                PARTITION BY o.order_id
                ORDER BY o.created_at_ist DESC
            ) AS rn
        FROM orders_ist o
        LEFT JOIN refunds_by_order r USING (order_id)
        WHERE o.status = 'DELIVERED'
          AND COALESCE(o.is_test, FALSE) = FALSE
    )
    SELECT * EXCLUDE (rn)
    FROM ranked
    WHERE rn = 1
""")

print("\nClean delivered orders (all 16 weeks):", con.execute("SELECT COUNT(*) FROM orders_clean_delivered").fetchone()[0])
print("Since launch delivered orders:", con.execute("SELECT COUNT(*) FROM orders_clean_delivered WHERE since_launch").fetchone()[0])
con.close()
