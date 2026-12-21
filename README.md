# Zippto Night Owl — Delivery Profitability & Experiment Analysis

Evaluating whether midnight–4 AM (`00:00–03:59 IST`) deliveries are profitable for Zippto and whether the `free_delivery` experiment should roll out.

## Headline Findings
* **Night orders lose ₹21.52/order** (vs. **+₹97.17/order** during the day), inclusive of `₹2,300/store-night` fixed costs (including zero-order store-nights).
* **All four cities are negative at night:** Hyderabad (`−₹52.14`), Gurugram (`−₹50.65`), Mumbai (`−₹9.41`), Bengaluru (`−₹1.77`).
* **Do not roll out `free_delivery`:** Night orders/user rose **+14.85%** (`p = 1.66e-10`), but CM ex-store/user fell **−30.96%** (`−₹12.48/user`, `p = 5.50e-48`).

## Repository Structure
- `dashboard/app.py` — Interactive Streamlit + Plotly CFO dashboard
- `data/cost_sheet.json` — Revenue, packaging, and night store cost parameters
- `notebooks/audit_m1.py` — Initial raw data audit script
- `notebooks/clean_m1.py` — DuckDB cleaning pipeline (dedup, IST, `-R` refunds)
- `notebooks/run_q1_q12.py` — Q1–Q12 metric verification script
- `notebooks/experiment_m4.py` — M4 SRM check, Welch t-tests, and guardrails
- `report/cfo_memo.md` — 1-page CFO decision memo
- `report/q1_q12_preview.txt` — Verified Q1–Q12 output
- `report/m4_experiment_preview.txt` — Verified M4 experiment output
- `requirements.txt` — Python dependencies

## Quickstart
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python notebooks/audit_m1.py
python notebooks/clean_m1.py
python notebooks/run_q1_q12.py
python notebooks/experiment_m4.py
streamlit run dashboard/app.py