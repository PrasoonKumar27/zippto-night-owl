# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

End-to-end analytics project settling whether Zippto's midnight-to-4 AM delivery (launched Week 9, 28 Sep 2026) is profitable — built with Python, SQLite SQL, SciPy, Plotly, and Streamlit.

## What I Built (3-line summary)
> Cleaned 340,249 raw orders (fixed 102,224 UTC timestamps, 3,702 duplicates, 13 city spellings, 917 test rows, and 10,005 `-R` refund rows) into a reproducible SQLite + Parquet pipeline answering all 12 business questions. Proved night orders lose ₹21.52/order due to underutilized fixed store costs in Gurugram/Hyderabad and a free-delivery waiver whose +36.6% Week 9 lift decayed to −0.03% by Week 16 while slashing variable margin by 39.9%. Built a 6-tab interactive Streamlit dashboard (with filters, drill-down, forecast, and local Ask-the-Data chat) plus a 1-page CFO memo recommending ending free delivery and consolidating two cities.

## Headline Numbers
| Metric | Result |
|---|---|
| Clean delivered orders (16 wks) | **316,981** |
| Night vs Day CM/order (since launch) | **−₹21.52** vs **+₹97.17** |
| Variable CM/order before night store cost | **+₹48.71** (Night) |
| Most negative city | **Hyderabad** (−₹52.14 / night order) |
| Free-delivery lift (overall → Week 16) | **+14.85%** → **−0.03% (p = 0.994)** |
| Recommended decision | **End free delivery; keep Bengaluru & Mumbai; consolidate Gurugram & Hyderabad** |

## Repository Structure
```
zippto-night-owl/
├── app.py                     # 6-tab interactive Streamlit dashboard (M5 + Ask-the-Data)
├── requirements.txt           # Python dependencies
├── src/
│   ├── clean_data.py          # M1: Forensic cleaning, IST conversion, SQLite & Parquet build
│   └── run_analysis.py        # M2–M4 + Bonus: 12 SQL queries, unit economics, A/B tests, forecast
├── sql/
│   └── 12_questions.sql       # Standalone SQL queries matching report & dashboard
├── docs/
│   ├── CFO_MEMO.md            # M6: 1-page CFO memo
│   └── REPORT.md              # Full report (M1–M7 + Bonus)
└── data/
    └── cleaned/
        ├── dq_summary.json
        ├── results_12_questions.json
        ├── analysis_results.json
        ├── orders_delivered.parquet
        └── night_store_nights.parquet
```

## Quickstart
```bash
pip install -r requirements.txt
python3 src/clean_data.py      # requires raw CSVs in data/raw/
python3 src/run_analysis.py    # runs sql/12_questions.sql + stats
streamlit run app.py           # opens interactive dashboard
```

## Deploy Live Links (Submission Checklist)
1. **GitHub repo:** Push this `zippto-night-owl/` folder to a **new public GitHub repository**.
2. **Live Dashboard (Streamlit Community Cloud):** Connect the repo, set main file path to `app.py`, deploy (opens without login).
3. **Report PDF / Link:** Share `docs/REPORT.md` (or export to Google Doc / PDF with public "Anyone with the link can view"). Includes `docs/CFO_MEMO.md`.
