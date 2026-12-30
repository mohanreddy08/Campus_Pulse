# SQLite Database Design

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 6 – SQLite Database Development  
**Database Path:** `database/campus_pulse.db`  
**Schema DDL:** [database/schema.sql](file:///D:/Campus_Pulse/database/schema.sql)  
**Loader Module:** [src/database.py](file:///D:/Campus_Pulse/src/database.py)  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Design Goals

- **Local & Serverless:** Uses Python's built-in `sqlite3` (`SQLite 3.50.4`) with zero external server setup.
- **Referential Integrity:** Enforces `PRAGMA foreign_keys = ON;` on every connection via `get_connection()`.
- **Grain & Anti-Double-Counting Protection:** `UNIQUE (order_date, time_slot, item_id)` on `sales` guarantees one observation per item/date/time-slot so `prepared_quantity` and `sold_quantity` can never be double-counted.
- **Idempotency:** Repeated runs never duplicate rows across `menu`, `sales`, `feedback`, or `rejected_records` while recording each execution in `pipeline_runs`.
- **Security & Atomicity:** Uses parameterized SQL (`?` placeholders) exclusively, explicit `BEGIN`/`COMMIT`/`ROLLBACK` transactions, and best-effort failure logging in `pipeline_runs`.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    menu ||--o{ sales : "item_id"
    menu ||--o{ feedback : "item_id"
    pipeline_runs ||--o{ sales : "run_id"
    pipeline_runs ||--o{ feedback : "run_id"
    pipeline_runs ||--o{ rejected_records : "run_id"

    pipeline_runs {
        TEXT run_id PK
        TEXT started_at
        TEXT finished_at
        TEXT status
        INTEGER menu_count
        INTEGER sales_loaded_count
        INTEGER feedback_loaded_count
        INTEGER rejected_loaded_count
        TEXT notes
    }

    menu {
        INTEGER item_id PK
        TEXT item UK
        TEXT category
        REAL standard_price
        INTEGER is_vegetarian
        TEXT loaded_at
    }

    sales {
        TEXT transaction_id PK
        TEXT order_date
        TEXT order_time
        INTEGER item_id FK
        INTEGER quantity
        REAL unit_price
        INTEGER sold_quantity
        INTEGER prepared_quantity
        TEXT time_slot
        TEXT run_id FK
    }

    feedback {
        TEXT feedback_id PK
        TEXT order_date
        INTEGER item_id FK
        INTEGER rating
        REAL wait_minutes
        TEXT comment
        TEXT run_id FK
    }

    rejected_records {
        INTEGER reject_id PK
        TEXT run_id FK
        TEXT source_table
        INTEGER source_line
        TEXT record_id
        TEXT rejection_reason
        TEXT raw_payload
        TEXT payload_hash UK
        TEXT rejected_at
    }
```

---

## 3. Table Specifications & Constraints

| Table | Primary Key | Unique / Natural Keys | Foreign Keys | Key `CHECK` Constraints |
|---|---|---|---|---|
| `pipeline_runs` | `run_id` | — | — | `status IN ('RUNNING','SUCCESS','FAILED')`; counts `>= 0` |
| `menu` | `item_id` | `item` (`COLLATE NOCASE`) | — | `item_id > 0`; `category IN ('Meals','Snacks','Beverages')`; `standard_price > 0`; `is_vegetarian IN (0,1)` |
| `sales` | `transaction_id` | `(order_date, time_slot, item_id)` | `item_id → menu`, `run_id → pipeline_runs` | `quantity/unit_price/sold/prepared >= 0`; `sold_quantity <= prepared_quantity`; `time_slot IN ('Breakfast','Lunch','Evening')` |
| `feedback` | `feedback_id` | — | `item_id → menu`, `run_id → pipeline_runs` | `rating BETWEEN 1 AND 5`; `wait_minutes >= 0` |
| `rejected_records` | `reject_id` (autoincrement) | `payload_hash` (SHA-256) | `run_id → pipeline_runs` | `source_table IN ('menu','sales','feedback')` |

### Indexes Created
- `idx_sales_order_date` on `sales(order_date)`
- `idx_sales_time_slot` on `sales(time_slot)`
- `idx_sales_item_id` on `sales(item_id)`
- `idx_feedback_item_id` on `feedback(item_id)`
- `idx_feedback_order_date` on `feedback(order_date)`
- `idx_rejected_source_table` on `rejected_records(source_table)`

---

## 4. Idempotency & Data Preservation Strategy

| Table | Conflict Strategy | Behavior on Repeated Pipeline Runs |
|---|---|---|
| `menu` | `ON CONFLICT(item_id) DO UPDATE` | Keeps canonical master definitions updated without breaking FK references. |
| `sales` | `ON CONFLICT(transaction_id) DO NOTHING` (+ `UNIQUE(order_date, time_slot, item_id)`) | Preserves previously stored valid sales observations; prevents duplicate grain inserts. |
| `feedback` | `ON CONFLICT(feedback_id) DO NOTHING` | Preserves previously stored valid feedback records. |
| `rejected_records` | `ON CONFLICT(payload_hash) DO NOTHING` | Uses SHA-256 of `(source_table, source_line, record_id, rejection_reason, raw_payload)` so identical anomalies are not duplicated across reruns. |
| `pipeline_runs` | `INSERT` new `run_id` | Retains full execution audit history (`1` row per pipeline invocation). |

---

## 5. Required SQL Verification Queries & Actual Outputs

Verified after **two consecutive executions** of `python -m src.database` (confirming idempotency):

| # | Check | SQL Query | Verified Output | Matches Accepted Data? |
|---|---|---|---|---|
| 1 | Total sales rows | `SELECT COUNT(*) FROM sales;` | `144` (distinct grain = `144`) | Yes (`cleaned_sales.csv`: `144`) |
| 2 | Total feedback rows | `SELECT COUNT(*) FROM feedback;` | `48` | Yes (`cleaned_feedback.csv`: `48`) |
| 3 | Total menu items | `SELECT COUNT(*) FROM menu;` | `15` | Yes (`menu.json`: `15`) |
| 4 | Distinct menu items | `SELECT COUNT(DISTINCT item) FROM menu;` | `15` (in `sales`: `15`, in `feedback`: `14`) | Yes (`Fruit Bowl` has `0` feedback) |
| 5 | Total quantity sold | `SELECT SUM(quantity), SUM(sold_quantity), SUM(prepared_quantity) FROM sales;` | `6442` (`sold_qty=6442`, `prepared_qty=7822`) | Yes (exact match to Pandas) |
| 6 | Total revenue (INR) | `SELECT ROUND(SUM(quantity * unit_price), 2) FROM sales;` | `240495.00` | Yes (exact match to Pandas) |
| 7 | Rejected records | `SELECT source_table, COUNT(*) FROM rejected_records GROUP BY source_table;` | `13` total (`feedback`: `5`, `sales`: `8`) | Yes (`5 + 8 = 13`) |
| — | Audit runs logged | `SELECT COUNT(*) FROM pipeline_runs;` | `2` (after double-run idempotency test) | Yes (zero duplicate data rows) |

### Constraint Integrity Verification (Isolated Temp DB)
- [x] Invalid foreign key (`item_id = 999` in `sales`) → rejected with `sqlite3.IntegrityError`.
- [x] Duplicate natural grain (`order_date, time_slot, item_id` with distinct `transaction_id`) → rejected with `sqlite3.IntegrityError`.
- [x] Oversold row (`sold_quantity = 25 > prepared_quantity = 20`) → rejected with `sqlite3.IntegrityError`.
- [x] Out-of-range rating (`rating = 6`) → rejected with `sqlite3.IntegrityError`.
- [x] Invalid time slot (`time_slot = 'Night'`) → rejected with `sqlite3.IntegrityError`.

---

## 6. Grain & Join Caution for Phase 7 Analytics

- Always aggregate `sales` and `feedback` **separately** to `item_id` before joining them (e.g., via `LEFT JOIN` from `menu`), because `feedback` lacks `time_slot` and `transaction_id`.
- `SUM(prepared_quantity)` is strictly accurate only on the deduplicated `(order_date, time_slot, item_id)` grain enforced by `sales`.

---

## 7. Related Documents

- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — High-level pipeline architecture and data flows.
- [data_quality_report.md](file:///D:/Campus_Pulse/docs/data_quality_report.md) — Phase 5 cleaning & rejection summary.
- [data_dictionary.md](file:///D:/Campus_Pulse/docs/data_dictionary.md) — Column definitions and constraints.
