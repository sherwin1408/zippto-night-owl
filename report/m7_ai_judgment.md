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