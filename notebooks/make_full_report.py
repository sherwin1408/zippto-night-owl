from pathlib import Path
import re

ROOT = Path("report")

def read_text_auto(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")

memo = read_text_auto(ROOT / "cfo_memo.md")
m7 = read_text_auto(ROOT / "m7_ai_judgment.md")
q1_q12 = read_text_auto(ROOT / "q1_q12_preview.txt")
m4 = read_text_auto(ROOT / "m4_experiment_preview.txt")
extras = read_text_auto(ROOT / "submission_extras.txt")

extras = "\n".join(ln for ln in extras.splitlines() if "Scan for" not in ln)

memo = re.sub(
    r"MetricDay \(06:00–23:59\)Night \(00:00–03:59\).*?\+₹97\.17−₹21\.52",
    "| Metric | Day (06:00–23:59) | Night (00:00–03:59) |\n"
    "|---|---:|---:|\n"
    "| Delivered Orders | 144,383 | 29,343 (16.89% share) |\n"
    "| Average Order Value (GMV) | ₹575.30 | ₹475.08 |\n"
    "| On-Time Delivery % | 66.58% | 80.31% |\n"
    "| Refund Rate (% of GMV) | 1.83% | 2.73% |\n"
    "| Contribution Margin / Order (incl. zero-order store-nights) | +₹97.17 | −₹21.52 |",
    memo,
)

memo = re.sub(
    r"CityNight OrdersCM / Night Order \(INR\).*?Bengaluru10,070−₹1\.77",
    "| City | Night Orders | CM / Night Order (INR) |\n"
    "|---|---:|---:|\n"
    "| Hyderabad | 5,061 | −₹52.14 |\n"
    "| Gurugram | 5,239 | −₹50.65 |\n"
    "| Mumbai | 8,973 | −₹9.41 |\n"
    "| Bengaluru | 10,070 | −₹1.77 |",
    memo,
)

full = "\n\n---\n\n".join([
    memo.strip(),
    m7.strip(),
    "## Appendix A: Verified Q1–Q12 Output\n\n```text\n" + q1_q12.strip() + "\n```",
    "## Appendix B: M4 Experiment Readout\n\n```text\n" + m4.strip() + "\n```",
    "## Appendix C: M4 Conversion, Weekly Novelty & Bonus\n\n```text\n" + extras.strip() + "\n```",
]) + "\n"

out = ROOT / "full_report.md"
out.write_text(full, encoding="utf-8")
print("Wrote", out)
