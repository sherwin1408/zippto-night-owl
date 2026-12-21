from pathlib import Path
import pandas as pd

data_dir = Path("data")
print("cost_sheet.json:", (data_dir / "cost_sheet.json").read_text(encoding="utf-8"))

for name in ["cost_rider_by_hour.csv", "stores.csv", "riders.csv", "experiment_assignment.csv", "customers.csv"]:
    p = data_dir / name
    if p.exists():
        df = pd.read_csv(p, low_memory=False)
        print(f"\n--- {name}: {df.shape} ---")
        print(list(df.columns))
        print(df.head(3))

orders = pd.read_csv(data_dir / "orders.csv", low_memory=False)
print(f"\n=== orders.csv: {orders.shape} ===")
print("Columns:", list(orders.columns))
print("Exact duplicate rows:", int(orders.duplicated().sum()))

id_cols = [c for c in orders.columns if "order" in c.lower() and "id" in c.lower()]
if id_cols:
    k = id_cols[0]
    print(f"Duplicate {k}:", int(orders.duplicated(subset=[k]).sum()))

for col in orders.columns:
    lc = col.lower()
    if any(t in lc for t in ["city", "status", "source", "channel", "type", "tz", "timezone", "flag", "test"]):
        if orders[col].nunique(dropna=False) <= 40:
            print(f"\nValue counts [{col}]:")
            print(orders[col].value_counts(dropna=False).head(25))

pat_00 = r"\+00:00|T00:00"
pat_ist = r"\+05:30|IST"
for col in orders.columns:
    if any(t in col.lower() for t in ["time", "ts", "date", "created", "ordered"]):
        s = orders[col].astype(str)
        z_cnt = int(s.str.endswith("Z").sum())
        utc_cnt = int(s.str.contains("UTC", case=False, na=False).sum())
        p00_cnt = int(s.str.contains(pat_00, regex=True, na=False).sum())
        ist_cnt = int(s.str.contains(pat_ist, regex=True, na=False).sum())
        sample = s.dropna().head(3).tolist()
        print(f"\nTimestamp [{col}]: sample={sample} | Z={z_cnt}, UTC={utc_cnt}, +00={p00_cnt}, +05:30/IST={ist_cnt}")

for col in orders.select_dtypes(include="number").columns:
    neg = int((orders[col] < 0).sum())
    zero = int((orders[col] == 0).sum())
    if neg > 0:
        print(f"Numeric [{col}]: negative={neg}, zero={zero}, min={orders[col].min()}, max={orders[col].max()}")
