# Campus Pulse – Raw Data Profiling Report

**Generated (UTC):** `2026-12-30T10:04:18Z`  
**Mode:** Non-destructive raw inspection (no records modified or removed)

## 1. Dataset Overview

| Dataset | Rows | Columns | Duplicate Extra Rows | Flagged Rows | Clean Candidate Rows | Total Issues |
|---|---:|---:|---:|---:|---:|---:|
| `menu.json` | 15 | 5 | 0 | 0 | 15 | 0 |
| `sales.csv` | 152 | 10 | 1 | 8 | 144 | 10 |
| `feedback.csv` | 53 | 6 | 1 | 5 | 48 | 5 |

## 2. Categorical & Coverage Checks

- **Menu categories:** `['Beverages', 'Meals', 'Snacks']` ({'Meals': 6, 'Snacks': 5, 'Beverages': 4})
- **Sales unique categories:** `['Beverages', 'Meals', 'Snacks']` (unexpected: `[]`)
- **Sales unique time slots:** `['Breakfast', 'Evening', 'Lunch', 'Night']` (unexpected: `['Night']`)
- **Sales valid date range:** `{'min': '2026-11-02', 'max': '2026-11-13', 'unique_days': 12}`
- **Feedback valid date range:** `{'min': '2026-11-02', 'max': '2026-11-13', 'unique_days': 12}`
- **Menu items with no sales:** `[]`
- **Menu items with no feedback:** `['Fruit Bowl']`
- **Sales sell-out observations (`sold == prepared`, raw non-dup):** `70`
- **Sales leftover observations (`sold < prepared`, raw non-dup):** `79`

## 3. Descriptive Statistics (Field-Level Valid Values, Excluding Duplicate IDs)

| Dataset | Field | Valid Count | Min | P25 | Median | Mean | P75 | P90 | Max | Std |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `menu` | `standard_price` | 15 | 10.0 | 20.0 | 30.0 | 41.33 | 55.0 | 81.0 | 110.0 | 29.31 |
| `sales` | `quantity` | 150 | 5.0 | 30.25 | 40.0 | 43.21 | 58.0 | 67.1 | 81.0 | 17.69 |
| `sales` | `unit_price` | 149 | 10.0 | 15.0 | 25.0 | 36.88 | 50.0 | 85.0 | 110.0 | 27.74 |
| `sales` | `sold_quantity` | 150 | 5.0 | 30.25 | 40.0 | 43.21 | 58.0 | 67.1 | 81.0 | 17.69 |
| `sales` | `prepared_quantity` | 151 | 3.0 | 38.5 | 55.0 | 53.54 | 63.0 | 76.0 | 95.0 | 17.93 |
| `feedback` | `rating` | 51 | 2.0 | 3.0 | 4.0 | 3.75 | 4.0 | 5.0 | 5.0 | 0.87 |
| `feedback` | `wait_minutes` | 51 | 2.0 | 8.5 | 15.0 | 13.35 | 18.0 | 21.0 | 24.0 | 6.44 |

## 4. Detected Data-Quality Issues

| Dataset | Line | Record ID | Field | Issue Type | Raw Value | Detail |
|---|---:|---|---|---|---|---|
| `sales` | 146 | `TXN0001` | `transaction_id` | `DUPLICATE_ID` | `TXN0001` | Duplicate transaction_id 'TXN0001' |
| `sales` | 147 | `TXN_BAD001` | `item` | `MISSING_ITEM` | `` | Blank item name |
| `sales` | 148 | `TXN_BAD002` | `quantity` | `NEGATIVE_VALUE` | `-4` | quantity must be non-negative |
| `sales` | 148 | `TXN_BAD002` | `sold_quantity` | `NEGATIVE_VALUE` | `-4` | sold_quantity must be non-negative |
| `sales` | 148 | `TXN_BAD002` | `(order_date,time_slot,item)` | `DUPLICATE_NATURAL_KEY` | `('2026-11-06', 'Lunch', 'Veg Meals')` | Matches earlier row_index=52 |
| `sales` | 149 | `TXN_BAD003` | `order_date` | `INVALID_DATE` | `2026/35/12` | Invalid date (expected strict YYYY-MM-DD) |
| `sales` | 150 | `TXN_BAD004` | `unit_price` | `NEGATIVE_VALUE` | `-15` | unit_price must be non-negative |
| `sales` | 151 | `TXN_BAD005` | `sold_quantity` | `SOLD_EXCEEDS_PREPARED` | `sold=5, prepared=3` | sold_quantity cannot exceed prepared_quantity |
| `sales` | 152 | `TXN_BAD006` | `time_slot` | `INVALID_TIME_SLOT` | `Night` | Allowed: ['Breakfast', 'Evening', 'Lunch'] |
| `sales` | 153 | `TXN_BAD007` | `unit_price` | `MISSING_NUMERIC` | `` | unit_price is missing or non-numeric |
| `feedback` | 50 | `FB001` | `feedback_id` | `DUPLICATE_ID` | `FB001` | Duplicate feedback_id 'FB001' |
| `feedback` | 51 | `FB_BAD001` | `rating` | `RATING_OUT_OF_RANGE` | `8` | rating must be between 1 and 5 |
| `feedback` | 52 | `FB_BAD002` | `wait_minutes` | `NEGATIVE_VALUE` | `-3` | wait_minutes must be non-negative |
| `feedback` | 53 | `FB_BAD003` | `order_date` | `INVALID_DATE` | `not-a-date` | Invalid date (expected strict YYYY-MM-DD) |
| `feedback` | 54 | `FB_BAD004` | `item` | `MISSING_ITEM` | `` | Blank item name |
