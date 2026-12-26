# Zippto Night Owl — Full Analytics Report

> **Executive Summary:** Across 316,981 cleaned delivered orders (16 weeks, 3 Aug – 22 Nov 2026 IST), Zippto's midnight-to-4 AM service loses **₹21.52 per order** (−₹6,31,513 total over 8 post-launch weeks). Variable economics are healthy (**+₹48.71/order before fixed night store costs**), but fixed store costs (**₹2,300/store-night = ₹70.23/order**) exceed volume in Gurugram and Hyderabad. Worse, the free-delivery waiver destroyed margin (**−39.9% variable CM/order**) for a lift that **decayed from +36.6% in Week 9 to −0.03% in Week 16**. **Recommendation:** End free delivery immediately, keep Bengaluru & Mumbai running, and consolidate Gurugram & Hyderabad.

*(For the standalone 1-page CFO Memo, see [CFO_MEMO.md](./CFO_MEMO.md).)*

---

## M1 · Data Quality Audit (Before → After)

All cleaning logic is reproducible in [`src/clean_data.py`](../src/clean_data.py). Raw dataset: `orders.csv` (340,249 rows across 16 weeks, 3 statuses: `DELIVERED`, `CANCELLED`, `REFUNDED`).

| # | Data Quality Issue | Rows Affected | Fix Applied | After Cleaning |
|---|---|---|---|---|
| 1 | **Mixed UTC & IST timestamps** (`legacy_pos` stamped in UTC with trailing `Z`; `app` stamped in naive IST) | **102,224 raw rows** (30.04% of dataset) | Added `+05:30` to all UTC (`Z`) timestamps. Verified alignment: post-shift hourly curves match `app` to 0.1%. | **15,484 delivered orders** reclassified between Night and Day! |
| 2 | **Duplicate order rows** (both exact full-row duplicates and cross-system/city-variant duplicates sharing `(order_id, status)`) | **3,702 duplicate rows** (**1,133 exact** + **2,569 non-exact** differing in `city` spelling in 1,794 groups and `created_at`/`source_system` in 1,547 groups) | Standardized city & timestamps first, then deduplicated on `(order_id, status)`, preferring canonical city spelling and `app` source. | **336,547 unique `(order_id, status)` rows** |
| 3 | **City spelling variants** (13 distinct strings) | **102,359 raw rows** non-canonical (`Bombay`, `mumbai`, `Bangalore`, `BLR`, `bengaluru`, `Gurgaon`, `gurugram`, `Hyd`, `hyderabad`) | Normalized to 4 canonical cities: `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`. | **4 canonical cities, 0 unmapped** |
| 4 | **QA test orders** (`is_test = True`, `customer_id = C_TEST_QA`) | **917 raw rows** (**900** remaining after dedup) | Excluded all `is_test = True` rows. | **335,647 real rows** |
| 5 | **Refunds stored as negative rows** (`status = 'REFUNDED'`, `order_id` suffixed with `-R`) | **10,005 unique refund rows** (100% matched to parent `DELIVERED` order after stripping `-R`) | Stripped `-R` suffix, aggregated `abs(gmv)` as `refund_gmv`, joined onto parent `DELIVERED` order (`net_gmv = gmv − refund_gmv`). | **0 unlinked refunds** |
| 6 | **Cancelled orders** (`status = 'CANCELLED'`) | **8,661 clean cancelled rows** | Retained in `clean_cancelled_orders` SQLite table; excluded from delivered-order KPIs per brief definitions. | **316,981 clean delivered orders** |

### Store-Night Completeness Check
- **Night-enabled stores:** 16 (4 per city) × **56 nights** since launch (`2026-09-28` to `2026-11-22` IST) = **896 store-nights**.
- **Zero-order store-nights:** 0 (explicitly verified via full Cartesian grid table `night_store_nights` in SQLite).
- **Non-night-enabled stores with night orders:** 0.
- **Total fixed night store cost:** `896 × ₹2,300 = ₹20,60,800`.

---

## M2 · Unit Economics (Since Launch: Weeks 9–16)

Formula from `cost_sheet.json` and `cost_rider_by_hour.csv`:
$$\text{Net Revenue} = 0.22 \times (\text{GMV} - \text{Discount}) + \text{Delivery Fee}$$
$$\text{Contribution Margin} = \text{Net Revenue} - \text{Rider Cost} - \text{Packaging (₹7)} - \text{Night Store Cost}$$

### Day vs Night Per-Order Build-Up (Blended)

| Line Item | Night (00:00–04:00 IST) | Day (06:00–24:00 IST) | Difference |
|---|---:|---:|---:|
| Delivered Orders | 29,343 (16.89%) | 144,383 (83.11%) | — |
| Avg GMV (AOV) | ₹475.08 | ₹575.30 | −₹100.22 |
| Avg Discount | ₹10.84 | ₹11.33 | −₹0.49 |
| Gross Margin on Goods (22%) | ₹102.13 | ₹124.07 | −₹21.94 |
| Avg Delivery Fee | ₹11.58 | ₹14.92 | −₹3.34 |
| **Net Revenue / Order** | **₹113.71** | **₹138.99** | **−₹25.28** |
| − Rider Cost / Order | −₹58.00 | −₹34.81 | −₹23.19 |
| − Packaging Cost / Order | −₹7.00 | −₹7.00 | ₹0.00 |
| **Variable CM (before store cost)** | **+₹48.71** | **+₹97.17** | **−₹48.46** |
| − Fixed Night Store Cost / Order | −₹70.23 | ₹0.00 | −₹70.23 |
| **Contribution Margin / Order** | **−₹21.52** | **+₹97.17** | **−₹118.69** |
| **Total 8-Week CM** | **−₹6,31,513** | **+₹1,40,30,178** | — |

### Night Unit Economics by City (Blended vs Control ₹25 Fee)

| City | Night Orders | Orders / Store-Night | Blended CM / Order | Total 8-Wk CM | Control CM / Order (₹25 Fee) | Free-Delivery CM / Order |
|---|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 10,070 | 44.96 | −₹1.77 | −₹17,816 | **+₹10.58** | −₹12.72 |
| **Mumbai** | 8,973 | 40.06 | −₹9.41 | −₹84,422 | **+₹4.31** | −₹20.78 |
| **Gurugram** | 5,239 | 23.39 | −₹50.65 | −₹2,65,380 | −₹37.14 | −₹61.95 |
| **Hyderabad** | 5,061 | 22.59 | −₹52.14 | −₹2,63,896 | −₹38.24 | −₹64.74 |

### Break-Even Analysis
- **Blended fee (₹11.58 avg):** Need **47.22 orders/store-night** (currently **32.75**) — or **₹572.90 AOV** at current volume.
- **Restored ₹25 fee (control):** Variable CM rises from ₹48.71 to **₹61.99/order**, dropping break-even to **37.1 orders/store-night**. **Bengaluru (42.24 projected at 2× control)** clears this comfortably; **Mumbai (36.31)** is within 1 order/store-night.

---

## M3 · The 12 Business Questions (Answer Table & SQL Queries)

All queries are executed directly against `data/cleaned/zippto.db` and saved in [`sql/12_questions.sql`](../sql/12_questions.sql).

| # | Question | Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru:** ₹3,21,23,771.74 · **2. Mumbai:** ₹2,91,64,027.49 · **3. Gurugram:** ₹1,70,17,372.66 · **4. Hyderabad:** ₹1,68,15,852.52 |
| **Q3** | Share of orders since launch that are night orders (%) | **16.89%** (29,343 of 173,726) |
| **Q4** | Average order value (GMV) since launch | **Night:** ₹475.08 · **Day:** ₹575.30 |
| **Q5** | On-time % (delivered ≤ promised minutes) since launch | **Night:** 80.31% · **Day:** 66.58% |
| **Q6** | Contribution margin per order since launch (incl. zero-order store-nights) | **Night:** −₹21.52 · **Day:** +₹97.17 |
| **Q7** | City with most negative CM per night order | **Hyderabad** (−₹52.14 / night order) |
| **Q8** | Night repeat rate (% of night customers with 2+ night orders) | **85.72%** (7,687 of 8,968 night customers) |
| **Q9** | Refund rate (refunded GMV % of GMV) since launch | **Night:** 2.72% · **Day:** 1.81% |
| **Q10** | Duplicate order rows removed | **3,702** (by `(order_id, status)`; 1,133 exact full-row dupes) |
| **Q11** | Raw rows with timestamps in UTC | **102,224** (30.04% of raw rows; all `legacy_pos`) |
| **Q12** | Experiment: night orders per assigned user & % lift | **Free Delivery:** 0.7467 (15,754 / 21,098) · **Control:** 0.6501 (13,589 / 20,902) · **Lift: +14.85%** |

---

## M4 · Experiment Readout: Free Delivery vs Control

### 1. Randomisation & Balance Checks (PASS)
- **Sample Ratio Mismatch (SRM):** 21,098 (`free_delivery`) vs 20,902 (`control`) — `χ² = 0.915, p = 0.3389` (**PASS**).
- **City balance:** `χ² = 2.407, p = 0.4925` (**PASS**).
- **Pre-launch balance (Weeks 1–8):** Orders/user `p = 0.8257`, GMV/user `p = 0.69` (**PASS**).

### 2. Primary & Secondary Metrics (Welch's t-test / 2-proportion z-test)

| Metric | Free Delivery | Control | Diff [95% CI] | Lift % | p-value |
|---|---:|---:|---:|---:|---:|
| Night conversion rate | 21.53% | 21.18% | +0.35 pp [−0.43, +1.14] | +1.67% | 0.3773 |
| **Night orders / assigned user** | **0.7467** | **0.6501** | **+0.0966 [+0.067, +0.126]** | **+14.85%** | **1.66e-10** |
| Orders / night converter (frequency) | 3.4685 | 3.0703 | +0.3982 [+0.33, +0.47] | +12.97% | 2.17e-29 |
| Night AOV (GMV) | ₹475.54 | ₹474.54 | +₹0.99 [−₹4.19, +₹6.18] | +0.21% | 0.7072 |
| Delivery fee / night order | ₹0.00 | ₹25.00 | −₹25.00 | −100.0% | < 1e-99 |
| **Variable CM / night order** | **₹37.26** | **₹61.99** | **−₹24.73** | **−39.89%** | **< 1e-99** |
| **Variable CM / assigned user** | **₹27.82** | **₹40.30** | **−₹12.48 [−₹14.1, −₹10.8]** | **−30.96%** | **5.50e-48** |

### 3. Novelty Effect Over Time (Critical Finding!)

| Week | Start Date | Treat Orders/User | Ctrl Orders/User | Lift % | p-value | Verdict |
|---|---|---:|---:|---:|---:|---|
| Wk 9 | 2026-09-28 | 0.10840 | 0.07937 | **+36.57%** | < 0.0001 | Strong launch spike |
| Wk 10 | 2026-10-05 | 0.10034 | 0.07889 | **+27.19%** | < 0.0001 | Decaying fast |
| Wk 11 | 2026-10-12 | 0.09536 | 0.08511 | **+12.05%** | 0.0023 | Less than half Wk 9 |
| Wk 12 | 2026-10-19 | 0.09044 | 0.07903 | **+14.42%** | 0.0004 | Plateauing low |
| Wk 13 | 2026-10-26 | 0.08830 | 0.08014 | **+10.19%** | 0.0112 | Shrinking |
| Wk 14 | 2026-11-02 | 0.09167 | 0.08148 | **+12.51%** | 0.0017 | Last sig. spike |
| Wk 15 | 2026-11-09 | 0.08797 | 0.08186 | **+7.47%** | 0.0620 | **Not significant** |
| Wk 16 | 2026-11-16 | 0.08423 | 0.08425 | **−0.03%** | 0.9940 | **Effect gone** |

**Could the experiment result be wrong? (Walkthrough notes)**
- **Interference / SUTVA:** Free-delivery users share the same 16 stores and 240 riders as control; launch-week surge could slightly crowd riders (though night on-time % stayed high at 80.3%).
- **Order-level vs user-level clustering:** Standard errors for AOV/CM should be interpreted alongside user-level CM/assigned-user (`p = 5.5e-48`) since repeat users contribute multiple orders.
- **No external seasonality control:** Weeks 9–16 span Oct–Nov (festive window), though both groups experienced the same calendar simultaneously.

---

## Bonus Analyses (+30 pts)

### B1 · Do Night Users Order More During the Day? (Difference-in-Differences)
- **Observational DiD (Night users vs Day-only users, Δ day orders post − pre):** `−0.053 orders/user` (`p = 0.089`, **not significant**).
- **Causal DiD (`free_delivery` vs `control`, Δ day orders post − pre):** `+0.039 orders/user` (`p = 0.125`, **not significant**).
- **Conclusion:** There is **no statistically significant evidence** that night delivery builds incremental daytime ordering habit.

### B2 · 4-Week Night Demand Forecast (Weeks 17–20)
Linear trend fitted to Weeks 9–16 shows a statistically significant decline of **−51.6 night orders/week** (`R² = 0.705`, `p = 0.0091`):

| Week | Start Date | Forecast Night Orders | 95% Prediction Interval | Orders / Store-Night |
|---|---|---:|---:|---:|
| Wk 17 | 2026-11-23 | **3,436** | 3,162 – 3,710 | 30.68 |
| Wk 18 | 2026-11-30 | **3,384** | 3,091 – 3,678 | 30.21 |
| Wk 19 | 2026-12-07 | **3,332** | 3,017 – 3,648 | 29.75 |
| Wk 20 | 2026-12-14 | **3,281** | 2,942 – 3,620 | 29.29 |

### B3 · "Ask the Data" Interactive Chat
Included in Tab 6 of the Streamlit dashboard (`app.py`), grounded directly in the cleaned Parquet/JSON datasets (works offline with zero API key).

---

## M7 · AI Judgment: Where AI Helped, How I Checked It, and One Place It Was Wrong

- **Where AI helped:** Bootstrapping the forensic audit script, scaffolding the SQLite + Parquet ETL pipeline, writing parameterized SQLite window queries for all 12 questions, computing Welch's t-tests / z-tests / DiD, and assembling the 6-tab Streamlit dashboard.
- **How I verified every number:**
  1. Cross-checked `legacy_pos` UTC→IST shift by comparing **normalized hourly order distributions (0–23)** against `app` — matching within ~0.1 pp across every hour.
  2. Verified **100% refund linkage** (10,005 / 10,005) by checking `base_order_id` against `DELIVERED` orders.
  3. Cross-checked **SQLite SQL query results** directly against independent **Pandas groupby** calculations for Q1–Q12.
  4. Verified **zero-order store-nights** explicitly with a full 16 × 56 Cartesian grid rather than trusting `GROUP BY` on orders.
- **One specific place AI was wrong (caught & fixed):**
  - During the initial duplicate check and refund check, the **naive approach missed two subtle traps**: (a) `df.drop_duplicates()` only caught **1,133** exact duplicate rows and missed **2,569** real duplicates whose `city` spelling or `source_system`/timestamp differed across ingestion; (b) stripping `_.*$` from refund `order_id` returned **0 matches** because the actual suffix is hyphenated (`-R`, e.g., `O0306630-R`). Inspecting raw rows caught both immediately before computing any downstream metric.
