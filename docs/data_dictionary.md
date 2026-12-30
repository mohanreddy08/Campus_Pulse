# Data Dictionary

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 4 – Dataset Integration, Ingestion and Profiling  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Overview

This dictionary documents every source dataset in `data/raw/`, its exact schema, grain, domain constraints, observed baseline ranges, cross-table relationships, and planned derived columns to be produced during the cleaning/enrichment phase.

- **Currency:** Indian Rupees (INR / ₹)
- **Raw Date Window (valid records):** `2026-11-02` (Monday) through `2026-11-13` (Friday) — `12` calendar days
- **Data Classification:** Synthetic practice data (zero PII; no real student/canteen records)

---

## 2. Dataset Inventory & Grain Summary

| Dataset File | Format | Raw Rows | Columns | Primary / Record ID | Analytical Grain |
|---|---|---:|---:|---|---|
| [menu.json](file:///D:/Campus_Pulse/data/raw/menu.json) | JSON Array | `15` | `5` | `item_id` (unique), `item` (unique) | 1 row per menu master item |
| [sales.csv](file:///D:/Campus_Pulse/data/raw/sales.csv) | CSV (UTF-8) | `152` | `10` | `transaction_id` | 1 row per `(order_date, time_slot, item)` observation |
| [feedback.csv](file:///D:/Campus_Pulse/data/raw/feedback.csv) | CSV (UTF-8) | `53` | `6` | `feedback_id` | 1 row per student feedback submission (no `time_slot` / `transaction_id`) |

---

## 3. `menu.json` — Menu Master Reference

| Field | Raw Type | Target Type | Nullable | Constraints / Allowed Values | Observed Range / Values | Description |
|---|---|---|---|---|---|---|
| `item_id` | `int64` | `INTEGER` (PK) | No | Unique positive integer | `101`–`115` | Surrogate identifier for each menu item. |
| `item` | `str` | `TEXT` (UK) | No | Unique trimmed non-blank string | 15 canonical menu items | Official item name used as join reference for sales & feedback. |
| `category` | `str` | `TEXT` | No | Enum: `Meals`, `Snacks`, `Beverages` | `Meals` (6), `Snacks` (5), `Beverages` (4) | Food/drink menu classification. |
| `standard_price` | `int64` | `REAL` | No | Strictly positive (`> 0`) INR | `10`–`110` INR (mean `41.33`) | Master selling price per unit in INR. |
| `is_vegetarian` | `bool` | `INTEGER` (0/1) | No | Boolean (`true` / `false`) | `true` (14), `false` (1 — `Chicken Biryani`) | Dietary classification flag. |

---

## 4. `sales.csv` — Daily Item / Time-Slot Sales Observations

> **Grain Warning:** Each valid row is already an aggregated observation at the `(order_date, time_slot, item)` level. `prepared_quantity` and `sold_quantity` share that same grain and must **never** be summed across duplicate rows.

| Column | Raw Load Type | Target Type | Nullable | Constraints / Allowed Values | Observed Valid Values | Description |
|---|---|---|---|---|---|---|
| `transaction_id` | `str` | `TEXT` (PK) | No | Non-blank, unique (`keep='first'` dedup) | `TXN0001`–`TXN0144` (+ dup `TXN0001`, bad `TXN_BAD001`–`007`) | Unique sales observation identifier. |
| `order_date` | `str` | `TEXT` (`YYYY-MM-DD`) | No | Strict ISO calendar date | `2026-11-02` to `2026-11-13` (invalid: `2026/35/12`) | Operating date of the sales observation. |
| `order_time` | `str` | `TEXT` (`HH:MM:SS`) | No | Strict 24-hour time | Breakfast `07:00–07:59`, Lunch `12:03–12:53`, Evening `16:00–16:58` | Local canteen order timestamp. |
| `item` | `str` | `TEXT` (FK via `item_id`) | No | Trimmed; must exist in `menu.json` | All 15 menu items present (1 blank raw row) | Menu item sold. |
| `category` | `str` | `TEXT` | No | Enum `Meals`/`Snacks`/`Beverages`; matches menu | `Beverages`, `Meals`, `Snacks` | Category recorded on the sales line. |
| `quantity` | `str` | `INTEGER` | No | Integer `>= 0`; equals `sold_quantity` on valid rows | `5`–`81` non-dup parseable (1 negative `-4`) | Units sold on the sales line. |
| `unit_price` | `str` | `REAL` | No | Numeric `>= 0` INR | `10`–`110` non-dup parseable (1 negative `-15`, 1 blank) | Actual selling price per unit in INR. |
| `sold_quantity` | `str` | `INTEGER` | No | Integer `>= 0`; `<= prepared_quantity` | `5`–`81` non-dup parseable (1 negative `-4`, 1 `sold > prep`) | Units sold for the item/date/time-slot observation. |
| `prepared_quantity` | `str` | `INTEGER` | No | Integer `>= 0`; `>= sold_quantity` | `3`–`95` non-dup parseable | Units prepared for the item/date/time-slot observation. |
| `time_slot` | `str` | `TEXT` | No | Enum: `Breakfast`, `Lunch`, `Evening` | `Breakfast`, `Lunch`, `Evening` (1 invalid: `Night`) | Daily canteen service period. |

---

## 5. `feedback.csv` — Student Experience Feedback

> **Join Warning:** `feedback.csv` does **not** include `transaction_id`, `order_time`, or `time_slot`. Do not join directly to raw `sales.csv` rows; aggregate each dataset to `item` level first to avoid fan-out.

| Column | Raw Load Type | Target Type | Nullable | Constraints / Allowed Values | Observed Valid Values | Description |
|---|---|---|---|---|---|---|
| `feedback_id` | `str` | `TEXT` (PK) | No | Non-blank, unique (`keep='first'` dedup) | `FB001`–`FB048` (+ dup `FB001`, bad `FB_BAD001`–`004`) | Unique feedback submission ID. |
| `order_date` | `str` | `TEXT` (`YYYY-MM-DD`) | No | Strict ISO calendar date | `2026-11-02` to `2026-11-13` (invalid: `not-a-date`) | Date associated with the feedback submission. |
| `item` | `str` | `TEXT` (FK via `item_id`) | No | Trimmed; must exist in `menu.json` | 14 of 15 items (**`Fruit Bowl` has 0 rows**; 1 blank raw row) | Menu item being rated. |
| `rating` | `str` | `INTEGER` | No | Exact integer in `1..5` inclusive | `2`–`5` valid (1 out-of-range: `8`) | Student satisfaction rating. |
| `wait_minutes` | `str` | `REAL` | No | Numeric `>= 0` minutes | `2`–`24` valid (1 negative: `-3`) | Reported waiting time in minutes. |
| `comment` | `str` | `TEXT` | Yes | Free text (trimmed) | 6 distinct valid phrases + bad-row descriptions | Qualitative feedback text. |

---

## 6. Planned Derived Columns (Created in Cleaning / Warehouse Phase)

These fields do **not** exist in `data/raw/` and will be computed in subsequent phases after DQ quarantine:

| Derived Column | Source Table | Formula / Logic | Unit / Type |
|---|---|---|---|
| `line_revenue` | `sales` | `quantity * unit_price` | INR (`REAL`) |
| `unsold_quantity` | `sales` | `prepared_quantity - sold_quantity` | Units (`INTEGER`) |
| `sell_through_rate` | `sales` | `sold_quantity / prepared_quantity` (guarded for `0`) | Ratio `0–1` (`REAL`) |
| `waste_rate` | `sales` | `unsold_quantity / prepared_quantity` (guarded for `0`) | Ratio `0–1` (`REAL`) |
| `is_stockout_risk` | `sales` | `1` if `sold_quantity == prepared_quantity` else `0` | Binary (`INTEGER`) |
| `unsold_retail_value` | `sales` | `unsold_quantity * unit_price` *(not COGS)* | INR (`REAL`) |
| `day_of_week` | `sales` | Weekday name derived from `order_date` | `TEXT` |
| `is_weekend` | `sales` | `1` if Saturday/Sunday else `0` | Binary (`INTEGER`) |
| `wait_bucket` | `feedback` | Categorized wait band (e.g., `<=10`, `11–18`, `>18` min) | `TEXT` |

---

## 7. Related Documents

- [data_profiling.md](file:///D:/Campus_Pulse/docs/data_profiling.md) — Executed Phase 4 profiling findings & anomalies.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — `DQ-01`–`DQ-14` validation rules.
- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — ER schema and anti-fan-out join strategy.
