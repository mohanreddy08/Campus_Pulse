# Data Quality Report

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 5 – Data Cleaning and Validation  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Executive Summary

The Phase 5 cleaning and validation pipeline executed cleanly against the unmodified raw datasets in `data/raw/` using [src/cleaning.py](file:///D:/Campus_Pulse/src/cleaning.py), [src/validation.py](file:///D:/Campus_Pulse/src/validation.py), and [src/utils.py](file:///D:/Campus_Pulse/src/utils.py). Every invalid or duplicate record was quarantined with human-readable rejection reasons—**zero records were silently dropped**, **raw files remained untouched**, and **no business metrics** (revenue, unsold quantities, waste rate, etc.) were computed in this phase.

---

## 2. Record Reconciliation Summary

| Dataset | Original Rows | Accepted Rows | Acceptance Rate | Rejected Rows | Reconciliation (`Accepted + Rejected == Original`) |
|---|---:|---:|---:|---:|---|
| `menu.json` (Reference Master) | `15` | `15` | `100.0%` | `0` | Pass (`15 + 0 = 15`) |
| `sales.csv` | `152` | `144` | `94.7%` | `8` | Pass (`144 + 8 = 152`) |
| `feedback.csv` | `53` | `48` | `90.6%` | `5` | Pass (`48 + 5 = 53`) |
| **Total** | **`220`** | **`207`** | **`94.1%`** | **`13`** | **Pass (`207 + 13 = 220`)** |

---

## 3. Cleaning & Standardization Rules Applied

1. **Whitespace Standardization:** All string columns trimmed and internal repeated whitespace collapsed to a single space (`normalize_whitespace`).
2. **Menu Master Standardization:** Item names matched case-insensitively against `menu.json` and rewritten using canonical item names plus `item_id` lookup.
3. **Category & Time-Slot Standardization:** Matched case-insensitively to canonical enums (`Meals`, `Snacks`, `Beverages` and `Breakfast`, `Lunch`, `Evening`).
4. **Date & Time Parsing:** Validated and formatted strictly as `YYYY-MM-DD` and `HH:MM:SS`.
5. **Duplicate Identifier Detection:** Deterministic `keep='first'` policy on `transaction_id` and `feedback_id`; subsequent duplicates routed to quarantine with explicit reasons.
6. **Natural-Key Protection (`sales`):** Enforced unique `(order_date, time_slot, item)` across accepted sales observations.
7. **Raw Data Preservation:** All operations ran on copied DataFrames; original byte sizes in `data/raw/` remain unchanged (`sales.csv`: 9,881 B; `feedback.csv`: 2,538 B; `menu.json`: 1,977 B; `README.txt`: 3,272 B).

---

## 4. Rejected Records & Reasons

### 4.1 Rejected Sales Records (`8` rows → [rejected_sales.csv](file:///D:/Campus_Pulse/data/rejected/rejected_sales.csv))

| Approx. Line | `transaction_id` | Rejection Reason(s) |
|---:|---|---|
| 146 | `TXN0001` | Duplicate `transaction_id` `'TXN0001'` |
| 147 | `TXN_BAD001` | Blank item name |
| 148 | `TXN_BAD002` | Negative `quantity` (`-4`); Negative `sold_quantity` (`-4`); Duplicate observation for `(order_date=2026-11-06, time_slot=Lunch, item=Veg Meals)` |
| 149 | `TXN_BAD003` | Invalid `order_date` `'2026/35/12'` (expected `YYYY-MM-DD`) |
| 150 | `TXN_BAD004` | Negative `unit_price` (`-15.0`) |
| 151 | `TXN_BAD005` | Sold quantity (`5`) exceeds prepared quantity (`3`) |
| 152 | `TXN_BAD006` | Invalid `time_slot` `'Night'` (allowed: `Breakfast`, `Lunch`, `Evening`) |
| 153 | `TXN_BAD007` | Invalid or missing `unit_price` `''` |

### 4.2 Rejected Feedback Records (`5` rows → [rejected_feedback.csv](file:///D:/Campus_Pulse/data/rejected/rejected_feedback.csv))

| Approx. Line | `feedback_id` | Rejection Reason(s) |
|---:|---|---|
| 50 | `FB001` | Duplicate `feedback_id` `'FB001'` (conflicting record kept quarantined; first `FB001` retained) |
| 51 | `FB_BAD001` | Rating `8` out of valid range (`1` to `5`) |
| 52 | `FB_BAD002` | Negative `wait_minutes` (`-3.0`) |
| 53 | `FB_BAD003` | Invalid `order_date` `'not-a-date'` (expected `YYYY-MM-DD`) |
| 54 | `FB_BAD004` | Blank item name |

Aggregated reason counts are exported to [rejection_summary.csv](file:///D:/Campus_Pulse/data/rejected/rejection_summary.csv).

---

## 5. Post-Validation Verification Checklist

Automated assertions (`verify_accepted_sales`, `verify_accepted_feedback`) verified **100%** of accepted records satisfy every documented rule:

### Accepted Sales (`144` rows → [cleaned_sales.csv](file:///D:/Campus_Pulse/data/processed/cleaned_sales.csv))
- [x] `transaction_id` present and unique (0 blanks, 0 duplicates).
- [x] `item` non-blank and matched to canonical `menu.json` item (`item_id` attached).
- [x] `order_date` valid strict `YYYY-MM-DD` and `order_time` valid `HH:MM:SS`.
- [x] `quantity`, `sold_quantity`, `prepared_quantity` valid integers `>= 0`.
- [x] `unit_price` valid numeric `>= 0`.
- [x] `sold_quantity <= prepared_quantity` on every row.
- [x] `category` allowed and matches `menu.json` for every row.
- [x] `time_slot` strictly in `{Breakfast, Lunch, Evening}`.
- [x] Natural key `(order_date, time_slot, item)` strictly unique across all `144` rows.
- [x] No business metric columns added during Phase 5.

### Accepted Feedback (`48` rows → [cleaned_feedback.csv](file:///D:/Campus_Pulse/data/processed/cleaned_feedback.csv))
- [x] `feedback_id` present and unique (0 blanks, 0 duplicates).
- [x] `item` non-blank and matched to canonical `menu.json` item (`item_id` attached).
- [x] `order_date` valid strict `YYYY-MM-DD`.
- [x] `rating` exact integer strictly in `1..5`.
- [x] `wait_minutes` valid numeric `>= 0`.

### Additional Edge-Case Verification (In-Memory)
- [x] Whitespace collapsing & case normalization (`"  veg   meals "` / `"  meals "` / `" breakfast "` → `"Veg Meals"` / `"Meals"` / `"Breakfast"`).
- [x] Category mismatch against menu master (`Tea` tagged as `Snacks` instead of `Beverages`) rejected cleanly with clear reason text.

---

## 6. Generated Output Artifacts

| File | Rows | Description |
|---|---:|---|
| [cleaned_sales.csv](file:///D:/Campus_Pulse/data/processed/cleaned_sales.csv) | `144` | Clean, standardized sales observations (no business metrics yet). |
| [cleaned_feedback.csv](file:///D:/Campus_Pulse/data/processed/cleaned_feedback.csv) | `48` | Clean, standardized feedback submissions. |
| [rejected_sales.csv](file:///D:/Campus_Pulse/data/rejected/rejected_sales.csv) | `8` | Quarantined sales rows with `row_index`, `source_line`, and `rejection_reason`. |
| [rejected_feedback.csv](file:///D:/Campus_Pulse/data/rejected/rejected_feedback.csv) | `5` | Quarantined feedback rows with `row_index`, `source_line`, and `rejection_reason`. |
| [rejection_summary.csv](file:///D:/Campus_Pulse/data/rejected/rejection_summary.csv) | `15` | Occurrence counts per dataset and individual rejection reason. |
| `output/logs/phase5_cleaning.log` | — | Timestamped pipeline execution log. |

---

## 7. Known Data Coverage Note Carried Forward

- `Fruit Bowl` (`item_id=115`) has **0** accepted feedback rows (`14` of `15` menu items represented in `cleaned_feedback.csv`). Downstream analytics must use `LEFT JOIN` from menu/item performance so `Fruit Bowl` remains visible with `feedback_count = 0`.
- `TXN_BAD002` exhibited three simultaneous defects—all three are preserved in `rejection_reason` and reflected separately in `rejection_summary.csv`.

---

## 8. Related Documents

- [data_profiling.md](file:///D:/Campus_Pulse/docs/data_profiling.md) — Pre-cleaning raw profiling results (Phase 4).
- [data_dictionary.md](file:///D:/Campus_Pulse/docs/data_dictionary.md) — Source column definitions & grain notes.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Full `DQ-01`–`DQ-14` policy matrix.
