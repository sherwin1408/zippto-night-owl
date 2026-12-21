# Zippto Night Owl — CFO Decision Memo

**To:** CFO, Zippto  
**From:** Data Analytics  
**Date:** December 2026  
**Subject:** Midnight–4 AM Delivery Profitability & Free-Delivery Experiment Readout  

---

## Executive Recommendation
1. **Do NOT roll out `free_delivery` for night orders.** Although the experiment lifted night orders/user by **+14.85%** (p = 1.66e-10), waiving the ₹25 delivery fee reduced contribution margin (ex-store) per user by **−30.96%** (₹40.30 → ₹27.82, p = 5.50e-48).
2. **Pause or reprice night windows in Hyderabad and Gurugram first.** Night deliveries lose **₹21.52/order** overall (vs. **+₹97.17/order** during the day), driven by Hyderabad (**−₹52.14**) and Gurugram (**−₹50.65**).
3. **Protect Mumbai and Bengaluru with higher minimum-order thresholds or delivery fees.** Both are near breakeven (**−₹9.41** and **−₹1.77** per night order) with strong repeat demand (**85.72%** repeat rate across 8,968 night customers).

---

## Key Metrics (Post-Launch: 2026-09-28+ IST)
| Metric | Day (06:00–23:59) | Night (00:00–03:59) |
|---|---:|---:|
| Delivered Orders | 144,383 | 29,343 (16.89% share) |
| Average Order Value (GMV) | ₹575.30 | ₹475.08 |
| On-Time Delivery % | 66.58% | 80.31% |
| Refund Rate (% of GMV) | 1.83% | 2.73% |
| Contribution Margin / Order (incl. zero-order store-nights) | +₹97.17 | **−₹21.52** |

### Night Contribution Margin / Order by City (Q7)
| City | Night Orders | CM / Night Order (INR) |
|---|---:|---:|
| Hyderabad | 5,061 | −₹52.14 |
| Gurugram | 5,239 | −₹50.65 |
| Mumbai | 8,973 | −₹9.41 |
| Bengaluru | 10,070 | −₹1.77 |

---

## Experiment Readout: `free_delivery` vs. `control` (M4)
* **SRM Check (50/50 split):** `control = 20,902`, `free_delivery = 21,098` (`chi2 = 0.9147`, `p = 0.3389` → **PASS**).
* **Night Orders / User:** `0.6501` → `0.7467` (**+0.0966 / +14.85%**, 95% CI `[+0.0670, +0.1262]`, `p = 1.66e-10`).
* **Night GMV / User:** `₹308.51` → `₹355.09` (**+₹46.57 / +15.10%**, 95% CI `[+₹32.03, +₹61.11]`, `p = 3.47e-10`).
* **Night CM (ex-store) / User:** `₹40.30` → `₹27.82` (**−₹12.48 / −30.96%**, 95% CI `[−₹14.16, −₹10.80]`, `p = 5.50e-48`).
* **Guardrails:** AOV (`₹474.54` vs. `₹475.54`) and refund rate (`2.76%` vs. `2.71%`) were essentially flat; waiving the `₹25.00` delivery fee compressed CM ex-store/order from `₹61.99` to `₹37.26`.

---

## Data Quality & Methodology Notes (M1)
* **Raw vs. Cleaned:** `340,249` raw rows → `316,981` cleaned delivered orders (16 weeks) and `173,726` post-launch delivered orders.
* **Duplicates & Test Orders:** Removed `1,133` exact duplicate rows (`3,702` duplicate `order_id` pairs, all same-status) and `917` `is_test = True` rows.
* **Timezone Normalization:** Confirmed DuckDB `read_csv_auto` normalized the `102,224` `Z`-suffixed `legacy_pos` timestamps to `+05:30`; removed a double-shift so hours `04:00–05:59 IST` are `0` for both `app` and `legacy_pos`.
* **Refund Linkage:** Refund rows carry a `-R` suffix (e.g., `O0306630-R`). Stripping `-R` matched `10,005` delivered orders for Net GMV (Q2) and Refund Rate (Q9).
* **Fixed Night Store Cost:** Applied `₹2,300` per `night_enabled` store per night across the full post-launch date × store spine, including zero-order store-nights.

---

# M7 — AI Judgment

## Where AI Helped
* Accelerated scaffolding of the DuckDB cleaning SQL, Q1–Q12 metric verification script, Welch's *t*-test / SRM readout, and Streamlit + Plotly dashboard layout.
* Helped structure the 1-page CFO memo and GitHub repository workflow.

## How I Verified It
* Ran hourly order-distribution sanity checks split by `source` (`app` vs. `legacy_pos`).
* Checked `order_id` refund matching manually against `-R` suffixed rows (e.g., `O0306630-R`).
* Cross-checked Q6 night contribution margin against the full post-launch `date × night_enabled store` spine to ensure zero-order store-nights were not dropped.

## One Place AI Was Wrong
* **Double-shifting `legacy_pos` UTC timestamps:** The initial cleaning draft assumed `legacy_pos` timestamps ending in `Z` needed an explicit `+05:30` shift in SQL. In reality, DuckDB `read_csv_auto` had already parsed and normalized them into IST—so adding `+05:30` again shifted orders into the closed `04:00–05:59 IST` window. Inspecting orders by hour and source caught the bug immediately; removing the extra shift brought `04:00–05:59 IST` orders back to `0` for both `app` and `legacy_pos`.

---

## Appendix A: Verified Q1–Q12 Output

```text
=== Hour distribution: legacy_pos vs app (all clean delivered) ===
source_system   app  legacy_pos
hour_ist                       
0              8538        3743
1              6228        2568
2              3681        1622
3              2062         901
6              2044         828
7              4057        1736
8              6021        2530
9              8355        3479

Q1 (delivered 16w): 316981

Q2 (Net GMV by city):
         city      net_gmv
0  Bengaluru  32119419.37
1     Mumbai  29158100.17
2   Gurugram  17013932.30
3  Hyderabad  16813464.75

Q3 (Night share %): 16.89

Q4 (AOV):
    is_night  aov_gmv  orders
0     False   575.30  144383
1      True   475.08   29343

Q5 (On-time %):
    is_night  on_time_pct
0     False        66.58
1      True        80.31

Q6 (CM/order): day=97.17, night (incl zero-order store-nights)=-21.52

Q7 (CM/night order by city):
         city  night_orders  cm_per_night_order
0  Hyderabad          5061              -52.14
1   Gurugram          5239              -50.65
2     Mumbai          8973               -9.41
3  Bengaluru         10070               -1.77

Q8 (Night repeat rate):
    repeat_rate_pct  night_customers
0            85.72             8968

Q9 (Refund rate):
    is_night          gmv  refunded_gmv  refund_rate_pct
0     False  83063651.18    1517763.18             1.83
1      True  13940154.26     381125.67             2.73

Q12 (Experiment night orders/user):
   experiment_group  assigned_users  total_night_orders  night_orders_per_user
0          control           20902             13589.0                 0.6501
1    free_delivery           21098             15754.0                 0.7467
```

---

## Appendix B: M4 Experiment Readout

```text
=== 1. SRM Check (50/50 split) ===
control=20,902, free_delivery=21,098, total=42,000
chi2=0.9147, p_value=0.3389 -> PASS

=== 2. Night Orders / User ===
control=0.6501, free_delivery=0.7467, diff=+0.0966 (+14.85%)
95% CI=[+0.0670, +0.1262], t=6.3914, p=1.6610e-10

=== 3. Night GMV / User (INR) ===
control=308.5141, free_delivery=355.0855, diff=+46.5714 (+15.10%)
95% CI=[+32.0307, +61.1121], t=6.2776, p=3.4733e-10

=== 4. Night CM ex-store / User (INR) ===
control=40.2984, free_delivery=27.8211, diff=-12.4774 (-30.96%)
95% CI=[-14.1554, -10.7993], t=-14.5740, p=5.5028e-48

=== 5. Guardrails (among users with >=1 night order) ===
control        | AOV=INR 474.54 | Refund=2.76% | AvgFee=INR 25.00 | CM_ex_store/order=INR 61.99
free_delivery  | AOV=INR 475.54 | Refund=2.71% | AvgFee=INR 0.00 | CM_ex_store/order=INR 37.26
```

---

## Appendix C: M4 Conversion, Weekly Novelty & Bonus

```text
=== M4 Conversion & Frequency (since launch) ===
Conversion (any night order): control=0.2118, free_delivery=0.2153, diff=+0.0035 (+1.67%), 95% CI=[-0.0043, +0.0114], p=3.7728e-01
Frequency (orders/user): control=0.6501, free_delivery=0.7467, diff=+0.0966 (+14.85%), 95% CI=[+0.0670, +0.1262], p=1.6610e-10
Frequency among converters: control=3.0703, free_delivery=3.4685, diff=+0.3982 (+12.97%), 95% CI=[+0.3291, +0.4674], p=2.1711e-29

=== M4 Weekly Novelty Check ===
week_start experiment_group  conversion_pct  orders_per_user  cm_per_order
2026-09-28          control            6.61           0.0794         59.69
2026-09-28    free_delivery            8.57           0.1084         36.63
2026-10-05          control            6.75           0.0789         63.53
2026-10-05    free_delivery            8.14           0.1003         38.23
2026-10-12          control            7.09           0.0851         61.83
2026-10-12    free_delivery            7.67           0.0954         36.77
2026-10-19          control            6.75           0.0790         61.58
2026-10-19    free_delivery            7.48           0.0904         37.24
2026-10-26          control            6.78           0.0801         61.95
2026-10-26    free_delivery            7.31           0.0883         37.53
2026-11-02          control            6.89           0.0815         62.56
2026-11-02    free_delivery            7.54           0.0917         37.86
2026-11-09          control            6.77           0.0819         61.68
2026-11-09    free_delivery            7.19           0.0880         36.58
2026-11-16          control            7.17           0.0843         63.01
2026-11-16    free_delivery            6.92           0.0842         37.27

=== M2 Unit Economics by Hour Band (ex-store) ===
      hour_band  orders    aov  cm_ex_store_per_order
    00-03 Night   29343 475.08                  48.71
  06-11 Morning   30545 573.51                  97.61
12-17 Afternoon   49634 577.25                  98.42
  18-23 Evening   64204 574.64                  96.00

=== Bonus: Day Orders — Night Users vs Day-Only Users ===
 is_night_user  customers  avg_day_orders  avg_total_orders
          True       8968            3.44              6.71
         False      28612            3.97              3.97
```
