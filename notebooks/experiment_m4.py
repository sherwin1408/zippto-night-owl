import json
from pathlib import Path
import duckdb
import numpy as np
from scipy import stats

cost = json.loads(Path("data/cost_sheet.json").read_text(encoding="utf-8"))
gm = float(cost["gross_margin_on_goods"])
pkg = float(cost["packaging_cost_per_order"])

con = duckdb.connect("data/zippto_clean.duckdb")

df = con.execute(f"""
    WITH night_agg AS (
        SELECT
            o.customer_id,
            COUNT(*) AS night_orders,
            SUM(o.gmv) AS night_gmv,
            SUM(o.refunded_gmv) AS night_refunded_gmv,
            SUM(COALESCE(o.delivery_fee, 0)) AS night_delivery_fee,
            SUM(({gm} * (o.gmv - COALESCE(o.discount, 0)) + COALESCE(o.delivery_fee, 0)) - r.rider_cost_per_order - {pkg}) AS night_cm_ex_store
        FROM orders_clean_delivered o
        LEFT JOIN cost_rider_by_hour r ON o.hour_ist = r.hour
        WHERE o.since_launch AND o.is_night
        GROUP BY 1
    )
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_gmv, 0.0) AS night_gmv,
        COALESCE(n.night_refunded_gmv, 0.0) AS night_refunded_gmv,
        COALESCE(n.night_delivery_fee, 0.0) AS night_delivery_fee,
        COALESCE(n.night_cm_ex_store, 0.0) AS night_cm_ex_store
    FROM experiment_assignment ea
    LEFT JOIN night_agg n USING (customer_id)
""").df()
con.close()

ctrl = df[df["experiment_group"] == "control"]
trt = df[df["experiment_group"] == "free_delivery"]

n_c, n_t = len(ctrl), len(trt)
chi2_srm, p_srm = stats.chisquare([n_c, n_t], f_exp=[(n_c + n_t) / 2, (n_c + n_t) / 2])

print("=== 1. SRM Check (50/50 split) ===")
print(f"control={n_c:,}, free_delivery={n_t:,}, total={n_c+n_t:,}")
print(f"chi2={chi2_srm:.4f}, p_value={p_srm:.4f} -> {'PASS' if p_srm >= 0.01 else 'FAIL (SRM detected)'}")

def welch_report(name, a, b):
    ma, mb = a.mean(), b.mean()
    diff = mb - ma
    t_stat, p_val = stats.ttest_ind(b, a, equal_var=False)
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    ci_lo, ci_hi = diff - 1.96 * se, diff + 1.96 * se
    lift = (diff / ma * 100.0) if ma != 0 else np.nan
    print(f"\n=== {name} ===")
    print(f"control={ma:.4f}, free_delivery={mb:.4f}, diff={diff:+.4f} ({lift:+.2f}%)")
    print(f"95% CI=[{ci_lo:+.4f}, {ci_hi:+.4f}], t={t_stat:.4f}, p={p_val:.4e}")

welch_report("2. Night Orders / User", ctrl["night_orders"], trt["night_orders"])
welch_report("3. Night GMV / User (INR)", ctrl["night_gmv"], trt["night_gmv"])
welch_report("4. Night CM ex-store / User (INR)", ctrl["night_cm_ex_store"], trt["night_cm_ex_store"])

print("\n=== 5. Guardrails (among users with >=1 night order) ===")
for label, sub in [("control", ctrl), ("free_delivery", trt)]:
    orders_sum = sub["night_orders"].sum()
    aov = sub["night_gmv"].sum() / orders_sum
    ref_pct = 100.0 * sub["night_refunded_gmv"].sum() / sub["night_gmv"].sum()
    fee_per_ord = sub["night_delivery_fee"].sum() / orders_sum
    cm_per_ord = sub["night_cm_ex_store"].sum() / orders_sum
    print(f"{label:14s} | AOV=INR {aov:.2f} | Refund={ref_pct:.2f}% | AvgFee=INR {fee_per_ord:.2f} | CM_ex_store/order=INR {cm_per_ord:.2f}")
