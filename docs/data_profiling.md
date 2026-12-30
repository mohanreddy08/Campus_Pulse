# Data Profiling Report & Analysis

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 4 – Dataset Integration, Ingestion and Profiling  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Profiling Methodology

Non-destructive ingestion and profiling were executed via:
- [src/file_loader.py](file:///D:/Campus_Pulse/src/file_loader.py) — loads `sales.csv` and `feedback.csv` as string-preserving DataFrames (`dtype=str, keep_default_na=False`) and `menu.json` as a typed DataFrame so raw malformed values remain intact.
- [src/data_profiler.py](file:///D:/Campus_Pulse/src/data_profiler.py) — inspects row counts, column names, dtypes, missing/blank values, duplicate IDs, natural keys, domain enums, date/time validity, numeric constraints, cross-table menu references, and descriptive statistics without removing or altering any record.

Generated machine-readable artifacts:
- [data_profiling_summary.json](file:///D:/Campus_Pulse/output/reports/data_profiling_summary.json)
- [data_profiling_issues.csv](file:///D:/Campus_Pulse/output/reports/data_profiling_issues.csv)
- [data_profiling_report.md](file:///D:/Campus_Pulse/output/reports/data_profiling_report.md)

---

## 2. Dataset Row Counts & Quality Summary

| Dataset | Raw Rows | Columns | Duplicate Extra Rows | Flagged Rows | Clean Candidate Rows | Total Field-Level Issues |
|---|---:|---:|---:|---:|---:|---:|
| `menu.json` | `15` | `5` | `0` | `0` | `15` | `0` |
| `sales.csv` | `152` | `10` | `1` (`TXN0001`) | `8` | `144` | `10` |
| `feedback.csv` | `53` | `6` | `1` (`FB001`) | `5` | `48` | `5` |
| **Total** | **`220`** | — | **`2`** | **`13`** | **`207`** | **`15`** |

> **Raw File Integrity Verified:** Original file sizes remained unchanged after ingestion and profiling (`sales.csv`: 9,881 bytes; `feedback.csv`: 2,538 bytes; `menu.json`: 1,977 bytes; `README.txt`: 3,272 bytes).

---

## 3. Schema, Missing Values & Categorical Checks

### 3.1 `menu.json`
- **Columns & Raw Dtypes:** `item_id (int64)`, `item (str)`, `category (str)`, `standard_price (int64)`, `is_vegetarian (bool)`.
- **Missing Values:** `0` across all 5 columns.
- **Duplicate IDs / Names:** `0`.
- **Unique Categories:** `['Beverages', 'Meals', 'Snacks']` (`Meals: 6`, `Snacks: 5`, `Beverages: 4`).
- **Dietary Split:** `14` vegetarian, `1` non-vegetarian (`Chicken Biryani`).

### 3.2 `sales.csv`
- **Columns & Raw Dtypes:** All 10 columns loaded strictly as `str` (`transaction_id`, `order_date`, `order_time`, `item`, `category`, `quantity`, `unit_price`, `sold_quantity`, `prepared_quantity`, `time_slot`).
- **Missing / Blank Values:** `item: 1` (`TXN_BAD001`), `unit_price: 1` (`TXN_BAD007`); `0` in all other columns.
- **Duplicate IDs:** `TXN0001` duplicated once at row index `144` (line `146`).
- **Unique Categories:** `['Beverages', 'Meals', 'Snacks']` (unexpected: `[]`).
- **Unique Time Slots:** `['Breakfast', 'Evening', 'Lunch', 'Night']` (unexpected: `['Night']`).
- **Valid Date Range:** `2026-11-02` through `2026-11-13` (`12` unique calendar days).
- **Menu Coverage:** All 15 menu items appear in `sales.csv` (none missing).
- **Sell-Out / Leftover Signal (raw non-duplicate rows):**
  - `sold_quantity == prepared_quantity`: `70` rows (potential stockout / censored demand)
  - `sold_quantity < prepared_quantity`: `79` raw non-dup rows (`74` clean rows + `5` rows flagged for other defects)

### 3.3 `feedback.csv`
- **Columns & Raw Dtypes:** All 6 columns loaded strictly as `str` (`feedback_id`, `order_date`, `item`, `rating`, `wait_minutes`, `comment`).
- **Missing / Blank Values:** `item: 1` (`FB_BAD004`); `0` in all other columns.
- **Duplicate IDs:** `FB001` duplicated once at row index `48` (line `50`; conflicting content vs. row index `0`).
- **Valid Date Range:** `2026-11-02` through `2026-11-13` (`12` unique calendar days).
- **Menu Coverage Gap:** **`Fruit Bowl`** has **`0` feedback records** (14 of 15 items covered).

---

## 4. Descriptive Statistics (Field-Level Valid Values, Excluding Duplicate IDs)

> Because profiling is non-destructive, statistics below reflect every individually valid, non-negative value across non-duplicate rows *prior* to row-level rejection. Exact curated KPI statistics will be recomputed after cleaning/quarantine in the next phase.

| Dataset | Field | Valid Count | Min | P25 | Median | Mean | P75 | P90 | Max | Std |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `menu` | `standard_price` (INR) | 15 | 10.00 | 20.00 | 30.00 | 41.33 | 55.00 | 81.00 | 110.00 | 29.31 |
| `sales` | `quantity` (units) | 150 | 5.00 | 30.25 | 40.00 | 43.21 | 58.00 | 67.10 | 81.00 | 17.69 |
| `sales` | `unit_price` (INR) | 149 | 10.00 | 15.00 | 25.00 | 36.88 | 50.00 | 85.00 | 110.00 | 27.74 |
| `sales` | `sold_quantity` (units) | 150 | 5.00 | 30.25 | 40.00 | 43.21 | 58.00 | 67.10 | 81.00 | 17.69 |
| `sales` | `prepared_quantity` (units) | 151 | 3.00 | 38.50 | 55.00 | 53.54 | 63.00 | 76.00 | 95.00 | 17.93 |
| `feedback` | `rating` (1–5) | 51 | 2.00 | 3.00 | 4.00 | 3.75 | 4.00 | 5.00 | 5.00 | 0.87 |
| `feedback` | `wait_minutes` (min) | 51 | 2.00 | 8.50 | 15.00 | 13.35 | 18.00 | 21.00 | 24.00 | 6.44 |

---

## 5. Complete Catalog of Detected Data-Quality Issues (`15` issues across `13` rows)

| Dataset | Approx. Line | Record ID | Field | Issue Type | Raw Value | Detail |
|---|---:|---|---|---|---|---|
| `sales` | 146 | `TXN0001` | `transaction_id` | `DUPLICATE_ID` | `TXN0001` | Duplicate `transaction_id` |
| `sales` | 147 | `TXN_BAD001` | `item` | `MISSING_ITEM` | `""` | Blank item name |
| `sales` | 148 | `TXN_BAD002` | `quantity` | `NEGATIVE_VALUE` | `-4` | `quantity` must be non-negative |
| `sales` | 148 | `TXN_BAD002` | `sold_quantity` | `NEGATIVE_VALUE` | `-4` | `sold_quantity` must be non-negative |
| `sales` | 148 | `TXN_BAD002` | `(order_date,time_slot,item)` | `DUPLICATE_NATURAL_KEY` | `('2026-11-06', 'Lunch', 'Veg Meals')` | Matches earlier row index `52` (`TXN0053`) |
| `sales` | 149 | `TXN_BAD003` | `order_date` | `INVALID_DATE` | `2026/35/12` | Invalid strict `YYYY-MM-DD` date |
| `sales` | 150 | `TXN_BAD004` | `unit_price` | `NEGATIVE_VALUE` | `-15` | `unit_price` must be non-negative |
| `sales` | 151 | `TXN_BAD005` | `sold_quantity` | `SOLD_EXCEEDS_PREPARED` | `sold=5, prepared=3` | `sold_quantity` exceeds `prepared_quantity` |
| `sales` | 152 | `TXN_BAD006` | `time_slot` | `INVALID_TIME_SLOT` | `Night` | Outside allowed `Breakfast`, `Lunch`, `Evening` |
| `sales` | 153 | `TXN_BAD007` | `unit_price` | `MISSING_NUMERIC` | `""` | Blank `unit_price` |
| `feedback` | 50 | `FB001` | `feedback_id` | `DUPLICATE_ID` | `FB001` | Duplicate `feedback_id` (conflicting payload) |
| `feedback` | 51 | `FB_BAD001` | `rating` | `RATING_OUT_OF_RANGE` | `8` | Outside allowed `1..5` scale |
| `feedback` | 52 | `FB_BAD002` | `wait_minutes` | `NEGATIVE_VALUE` | `-3` | Negative waiting time |
| `feedback` | 53 | `FB_BAD003` | `order_date` | `INVALID_DATE` | `not-a-date` | Invalid strict `YYYY-MM-DD` date |
| `feedback` | 54 | `FB_BAD004` | `item` | `MISSING_ITEM` | `""` | Blank item name |

> **Notable Bonus Finding:** Profiling automatically detected that `TXN_BAD002` has **three** simultaneous defects—negative `quantity`, negative `sold_quantity`, **and** a colliding natural key `(2026-11-06, Lunch, Veg Meals)` matching valid row `TXN0053`.

---

## 6. Loader Error-Handling Verification

Automated checks against temporary files verified:
- Missing CSV file → raises `FileNotFoundError`
- Empty CSV file → raises `ValueError`
- CSV missing required headers → raises `ValueError`
- Wrong JSON extension → raises `ValueError`
- Malformed JSON syntax → raises `ValueError`
- Non-array JSON root object → raises `ValueError`

---

## 7. Recommendations for Phase 5 (Cleaning & Validation)

1. Quarantine all `8` flagged `sales.csv` rows and `5` flagged `feedback.csv` rows into `data/rejected/` with concatenated multi-defect reason codes (preserving `TXN_BAD002`'s multiple defects).
2. Enforce deterministic `keep='first'` deduplication on `transaction_id` and `feedback_id` so conflicting duplicate `FB001` and exact duplicate `TXN0001` are logged rather than silently dropped.
3. Recompute derived metrics and descriptive stats strictly on the resulting clean counts: **`15` menu, `144` sales, `48` feedback**.
4. Preserve `Fruit Bowl` via `LEFT JOIN` in item-level feedback scorecards so `feedback_count = 0` is visible rather than omitted.

---

## 8. Related Documents

- [data_dictionary.md](file:///D:/Campus_Pulse/docs/data_dictionary.md) — Column definitions, constraints, and planned derived fields.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — `DQ-01`–`DQ-14` policy matrix.
