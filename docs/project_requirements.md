# Project Requirements Specification

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Document Purpose

This document defines the complete environment baseline, source data contracts, functional requirements, data quality validation policies, non-functional requirements, traceability matrix, and acceptance criteria for **Campus Pulse – Smart Canteen & Student Experience Analytics**. No application code is implemented during Phase 1.

---

## 2. Workspace & Environment Inventory

Inspection of `D:\Campus_Pulse` confirmed the following existing assets (all preserved unchanged in Phase 1):

| Asset | Path / Version | Notes |
|---|---|---|
| **Python Runtime** | `3.13.12` (`venv\Scripts\python.exe`) | Isolated local virtual environment already created. |
| **SQLite Engine** | `3.50.4` (Python stdlib `sqlite3`) | No external DB server required. |
| **Core Data Libraries** | `pandas==3.1.2`, `numpy==2.6.0` | Tabular processing, DQ checks, numerical aggregations. |
| **Visualization Library** | `matplotlib==3.11.2`, `pillow==13.0.0` | Static publication-ready PNG/SVG charts. |
| **Testing Framework** | `pytest==9.2.0` | Automated unit, DQ, DB, and integration tests. |
| **Supporting Pre-installed Packages** | `openpyxl==3.1.5`, `reportlab==5.2.0`, `python-dateutil==4.0.0`, `tzdata==2026.6` | Available in [requirements.txt](file:///D:/Campus_Pulse/requirements.txt); optional for future Excel/PDF exports. |
| **Raw Data Files** | [data/raw/](file:///D:/Campus_Pulse/data/raw/README.txt) | `sales.csv`, `feedback.csv`, `menu.json`, `README.txt`. |

> **Note:** `data/raw/` is strictly **read-only / immutable** and must never be modified or overwritten by the pipeline.

---

## 3. Source Data Specifications

### 3.1 `menu.json` — Menu Master Reference

- **Format:** JSON array of objects | **Encoding:** UTF-8 | **Record Count:** `15` records (`item_id` 101–115).
- **Category Breakdown:** `Meals` (`6`), `Snacks` (`5`), `Beverages` (`4`).
- **Dietary Breakdown:** Vegetarian (`14`), Non-Vegetarian (`1` — `Chicken Biryani`, ₹110).
- **Price Range:** ₹10 (`Tea`) to ₹110 (`Chicken Biryani`).

| Field | Type | Required | Constraints |
|---|---|---|---|
| `item_id` | Integer | Yes | Primary key, unique, positive integer (`101–115`). |
| `item` | String | Yes | Unique after trimming whitespace; canonical item name. |
| `category` | String | Yes | Enum: `{'Meals', 'Snacks', 'Beverages'}`. |
| `standard_price` | Numeric | Yes | Price in INR; strictly positive (`> 0`). |
| `is_vegetarian` | Boolean | Yes | `true` or `false`. |

### 3.2 `sales.csv` — Daily Item/Time-Slot Sales Observations

- **Format:** CSV with header | **Total Rows:** `152` (`144` valid + `8` intentionally invalid).
- **Valid Date Range:** `2026-11-02` (Monday) through `2026-11-13` (Friday) — `12` calendar days (`10` weekdays, `2` weekend days).
- **Time-Slot Observed Windows (valid rows):** `Breakfast` (`07:00:00–07:59:00`), `Lunch` (`12:03:00–12:53:00`), `Evening` (`16:00:00–16:58:00`).
- **Grain:** Exactly **one item observation per `(order_date, time_slot, item)`**. Across all `144` valid rows, `(order_date, time_slot, item)` is strictly unique, `quantity == sold_quantity`, `unit_price == standard_price`, and `category` matches `menu.json`.

| Column | Type | Required | Constraints |
|---|---|---|---|
| `transaction_id` | String | Yes | Unique non-blank identifier (e.g., `TXN0001`). |
| `order_date` | Date (`YYYY-MM-DD`) | Yes | Strict ISO calendar date parse. |
| `order_time` | Time (`HH:MM:SS`) | Yes | Valid 24-hour time string. |
| `item` | String | Yes | Trimmed; must exist in `menu.json`. |
| `category` | String | Yes | Enum `{'Meals', 'Snacks', 'Beverages'}`; must match `menu.json`. |
| `quantity` | Integer | Yes | Non-negative (`>= 0`). |
| `unit_price` | Numeric | Yes | Non-negative (`>= 0`) INR. |
| `sold_quantity` | Integer | Yes | Non-negative (`>= 0`); must satisfy `sold_quantity <= prepared_quantity`. |
| `prepared_quantity` | Integer | Yes | Non-negative (`>= 0`); **never sum across duplicate rows**. |
| `time_slot` | String | Yes | Enum: `{'Breakfast', 'Lunch', 'Evening'}`. |

**Documented Invalid Rows in Raw `sales.csv` (8 rows):**

| `transaction_id` | Anomaly Description |
|---|---|
| `TXN0001` (2nd occurrence, line 145) | Exact duplicate `transaction_id` and payload of line 1. |
| `TXN_BAD001` | Blank `item` name. |
| `TXN_BAD002` | Negative `quantity` (`-4`) and `sold_quantity` (`-4`). |
| `TXN_BAD003` | Invalid date format/value (`2026/35/12`). |
| `TXN_BAD004` | Negative `unit_price` (`-15`). |
| `TXN_BAD005` | `sold_quantity` (`5`) greater than `prepared_quantity` (`3`). |
| `TXN_BAD006` | Invalid `time_slot` value (`Night`). |
| `TXN_BAD007` | Missing / null `unit_price`. |

### 3.3 `feedback.csv` — Student Experience Feedback

- **Format:** CSV with header | **Total Rows:** `53` (`48` valid + `5` intentionally invalid).
- **Valid Date Range:** `2026-11-02` through `2026-11-13`.
- **Item Coverage:** `14` of `15` menu items appear in valid feedback (`Fruit Bowl` has `0` feedback rows).
- **Valid Observed Ranges:** `rating` in `2–5`; `wait_minutes` in `2–24`.
- **Important Grain Constraint:** Does **not** contain `transaction_id`, `order_time`, or `time_slot`; safe joins to `dim_menu` are by `item` only.

| Column | Type | Required | Constraints |
|---|---|---|---|
| `feedback_id` | String | Yes | Unique non-blank identifier (e.g., `FB001`). |
| `order_date` | Date (`YYYY-MM-DD`) | Yes | Strict ISO calendar date parse. |
| `item` | String | Yes | Trimmed; must exist in `menu.json`. |
| `rating` | Integer | Yes | Integer strictly within `1..5` inclusive. |
| `wait_minutes` | Numeric/Integer | Yes | Non-negative (`>= 0`). |
| `comment` | String | No (nullable) | Trimmed free-text feedback string (6 distinct synthetic values in valid rows). |

**Documented Invalid Rows in Raw `feedback.csv` (5 rows):**

| `feedback_id` | Anomaly Description |
|---|---|
| `FB001` (2nd occurrence, line 49) | Duplicate `feedback_id` (`2026-11-03, Tea, 5, 4` conflicting with first `FB001` row). |
| `FB_BAD001` | `rating` (`8`) outside allowed `1–5` scale. |
| `FB_BAD002` | Negative `wait_minutes` (`-3`). |
| `FB_BAD003` | Invalid date (`not-a-date`). |
| `FB_BAD004` | Blank `item` name. |

---

## 4. Functional Requirements

| ID | Priority | Requirement Description |
|---|---|---|
| **FR-01** | Must | **Configurable Path & Rule Management:** Load input/output paths, allowed categories, allowed time slots, rating bounds, and analytical thresholds from a central configuration module/file rather than hardcoded literals. |
| **FR-02** | Must | **Raw Data Ingestion:** Read `menu.json`, `sales.csv`, and `feedback.csv` from `data/raw/` using UTF-8 encoding without modifying or deleting any raw file. |
| **FR-03** | Must | **Schema Verification:** Verify presence of all mandatory columns/keys prior to row validation; fail fast with a clear, actionable error message if a required file or column is missing. |
| **FR-04** | Must | **Row-Level Data Quality Validation:** Validate every record against domain, type, nullability, cross-field, and `menu.json` referential rules defined in Section 5. |
| **FR-05** | Must | **Deduplication & Quarantine Logging:** Deduplicate `transaction_id` and `feedback_id` keeping the first occurrence (`keep='first'`), and write **all** rejected/duplicate rows—with `source_table`, `record_id`, `rejection_reason`, `raw_payload`, and `run_id`—to a quarantine CSV and SQLite audit table. Never silently discard invalid records. |
| **FR-06** | Must | **Standardization & Enrichment:** Trim whitespace on strings, normalize dates/times, attach `item_id` and `is_vegetarian` from `menu.json`, and compute derived fields: `line_revenue`, `unsold_quantity`, `sell_through_rate`, `waste_rate`, `is_stockout_risk`, `unsold_retail_value`, `day_of_week`, `is_weekend`, `price_variance`, and `wait_bucket`. |
| **FR-07** | Must | **Grain-Safe SQLite Persistence:** Create and load normalized SQLite tables (`dim_menu`, `fact_sales`, `fact_feedback`, `dq_rejected_records`, `pipeline_runs`) with primary keys, foreign keys (`PRAGMA foreign_keys = ON`), uniqueness constraints, and `CHECK` constraints using idempotent load semantics (safe to re-run repeatedly). |
| **FR-08** | Must | **Analytical SQL Views & Aggregations:** Compute and expose reusable SQL views and Pandas/NumPy aggregations for all 7 project objectives (item demand, best/slow movers, daily & time-slot trends, category revenue, unsold quantities & stockout risk, ratings & wait times). |
| **FR-09** | Must | **Visualization Generation:** Generate and export clear, labeled, color-accessible static Matplotlib charts (`.png`) covering demand, category revenue, daily/slot patterns, unsold quantities, ratings vs. wait times, and sell-through performance. |
| **FR-10** | Must | **Evidence-Based Recommendations:** Produce a structured recommendation output (Markdown/CSV) grounded in quantified metrics from curated views, including explicit sample-size counts and sell-out censoring notes. |
| **FR-11** | Must | **Reconciliation & Run Logging:** Record execution metadata (`run_id`, timestamps, status, raw/clean/rejected row counts per dataset) in structured application logs and the `pipeline_runs` table, asserting `raw == clean + rejected` for every dataset. |
| **FR-12** | Should | **Single-Command Orchestration:** Provide a clean CLI entry point to execute the entire pipeline end-to-end (with optional dry-run or full-rebuild flag) and print a concise run summary. |
| **FR-13** | Should | **Processed Data & Report Exports:** Export curated CSVs and summary KPI tables alongside charts for easy inspection by non-technical stakeholders. |
| **FR-14** | Could | **Optional Excel/PDF Executive Export:** Leverage pre-installed `openpyxl`/`reportlab` in later phases if formatted stakeholder workbooks or PDF reports are requested. |

---

## 5. Data Quality & Validation Policy Matrix

| Rule ID | Dataset(s) | Validation Check | Failure Handling | Reason Code |
|---|---|---|---|---|
| **DQ-01** | `menu` | Required keys present, unique `item_id`, unique trimmed `item`, valid `category`, `standard_price > 0`, boolean `is_vegetarian`. | Halt pipeline (master data is authoritative). | `INVALID_MENU_MASTER` |
| **DQ-02** | `sales`, `feedback` | ID (`transaction_id` / `feedback_id`) is non-null and non-blank after trimming. | Reject & quarantine row. | `MISSING_ID` |
| **DQ-03** | `sales`, `feedback` | ID is unique within source dataset (`keep='first'`). | Quarantine subsequent duplicate row(s). | `DUPLICATE_ID` |
| **DQ-04** | `sales`, `feedback` | `item` is non-blank after trimming and matches a canonical `menu.json` item. | Reject & quarantine row. | `MISSING_OR_UNKNOWN_ITEM` |
| **DQ-05** | `sales`, `feedback` | `order_date` parses strictly as a valid `YYYY-MM-DD` calendar date. | Reject & quarantine row. | `INVALID_DATE` |
| **DQ-06** | `sales` | `order_time` parses strictly as a valid `HH:MM:SS` 24-hour time. | Reject & quarantine row. | `INVALID_TIME` |
| **DQ-07** | `sales` | `category` in `{'Meals', 'Snacks', 'Beverages'}` and matches `menu.json` category for `item`. | Reject & quarantine row. | `INVALID_OR_MISMATCHED_CATEGORY` |
| **DQ-08** | `sales` | `time_slot` in `{'Breakfast', 'Lunch', 'Evening'}`. | Reject & quarantine row. | `INVALID_TIME_SLOT` |
| **DQ-09** | `sales` | `quantity`, `sold_quantity`, `prepared_quantity`, `unit_price` are present, numeric, and `>= 0`. | Reject & quarantine row. | `MISSING_OR_NEGATIVE_NUMERIC` |
| **DQ-10** | `sales` | `prepared_quantity >= sold_quantity`. | Reject & quarantine row. | `SOLD_EXCEEDS_PREPARED` |
| **DQ-11** | `sales` | Natural business key `(order_date, time_slot, item)` is unique across clean rows. | Quarantine duplicate observation row. | `DUPLICATE_NATURAL_KEY` |
| **DQ-12** | `sales` | `quantity == sold_quantity` (consistency check noted in README). | Flag warning (or reject if configured strict). | `QTY_SOLD_MISMATCH` |
| **DQ-13** | `feedback` | `rating` is an exact integer in `[1, 5]`. | Reject & quarantine row. | `RATING_OUT_OF_RANGE` |
| **DQ-14** | `feedback` | `wait_minutes` is present, numeric, and `>= 0`. | Reject & quarantine row. | `INVALID_WAIT_MINUTES` |

> **Multi-Defect Policy:** If a single row violates multiple rules, all applicable reason codes should be concatenated (e.g., `INVALID_DATE;NEGATIVE_QUANTITY`) so analysts see every defect in one pass.

---

## 6. Non-Functional Requirements

| ID | Category | Requirement | Target / Standard |
|---|---|---|---|
| **NFR-01** | **Performance** | Complete end-to-end execution (ingest, validate, load, analyze, chart export) on baseline dataset on a standard laptop. | `< 10 seconds` end-to-end. |
| **NFR-02** | **Scalability** | Maintain smooth local execution if raw volume grows 100× (e.g., ~15,000 sales rows / multi-semester history) via vectorized Pandas operations and indexed SQLite tables. | `< 60 seconds` at 100× scale without memory exhaustion. |
| **NFR-03** | **Reliability & Idempotency** | Re-running the pipeline on unchanged inputs must yield identical curated tables, identical KPI values, and zero duplicate database rows. | `100%` deterministic & idempotent. |
| **NFR-04** | **Maintainability** | Modular separation of concerns (config, ingestion, validation, transformation, storage, analytics, visualization, recommendations) following PEP 8, type hints, and clear docstrings. | No monolithic script; small testable functions. |
| **NFR-05** | **Testability** | Automated `pytest` coverage across positive paths, all 13 documented DQ defects, grain/fan-out safeguards, zero-feedback edge cases (`Fruit Bowl`), and idempotent SQLite reloads. | `100%` passing suite; `>= 85%` core logic coverage target. |
| **NFR-06** | **Portability** | Use `pathlib.Path` relative to project root; avoid OS-specific shell assumptions or hardcoded drive paths so it runs on Windows, macOS, and Linux. | Cross-platform Python `3.13+`. |
| **NFR-07** | **Security** | Use parameterized SQL statements (`?` placeholders) exclusively; never interpolate raw strings into SQL queries. Zero hardcoded credentials or external network calls. | Offline-capable, SQL-injection safe. |
| **NFR-08** | **Data Privacy** | Dataset contains zero student names, IDs, emails, or payment identifiers. Schema documentation must prohibit PII ingestion without explicit governance approval. | Privacy-by-design (zero PII). |
| **NFR-09** | **Observability** | Structured logging to console and rotating/dated log file showing stage transitions, record counts, warnings, and errors with timestamps. | Clear audit trail per `run_id`. |
| **NFR-10** | **Usability** | Outputs (charts, tables, recommendations) must include units (`INR`, `units`, `min`, `%`), titles, date ranges, and sample sizes so non-technical readers interpret them correctly. | Self-explanatory analytical outputs. |

---

## 7. Requirements Traceability Matrix

| Objective | Functional Requirements | Business Questions (see `business_requirements.md`) | Planned Verification |
|---|---|---|---|
| **OBJ-01** (Sales & demand) | `FR-02, FR-04, FR-06, FR-07, FR-08, FR-09` | `BQ-01, BQ-02` | Row-count & sum reconciliation tests |
| **OBJ-02** (Best/slow movers) | `FR-06, FR-08, FR-09` | `BQ-03, BQ-04` | Ranking order & classification threshold tests |
| **OBJ-03** (Daily & slot demand) | `FR-06, FR-08, FR-09` | `BQ-05, BQ-06, BQ-07` | Date/slot completeness & weekday flag tests |
| **OBJ-04** (Category revenue) | `FR-06, FR-07, FR-08, FR-09` | `BQ-08` | Category sum == total revenue invariant test |
| **OBJ-05** (Unsold quantities) | `FR-05, FR-06, FR-08, FR-09` | `BQ-09, BQ-10, BQ-11` | `prepared - sold` & duplicate non-inflation tests |
| **OBJ-06** (Ratings & wait times) | `FR-04, FR-05, FR-07, FR-08, FR-09` | `BQ-12, BQ-13, BQ-14` | Non-fan-out join & `Fruit Bowl` null-handling test |
| **OBJ-07** (Recommendations) | `FR-08, FR-10, FR-13` | `BQ-15` | Evidence grounding & rule-trigger unit tests |

---

## 8. Phase Acceptance Criteria

- **Phase 1 (Current):** All 7 Markdown deliverables exist in `docs/`, accurately reflect the inspected workspace data, contain zero contradictions, and include zero application code changes.
- **Future Implementation Phases:** Pipeline executes cleanly from a single command in `venv`, quarantines exactly 8 sales + 5 feedback bad rows on baseline data, loads 15 menu / 144 sales / 48 feedback clean rows into SQLite, generates all KPI views, charts, and recommendations, and passes 100% of `pytest` checks.

---

## 9. Related Documents

- [objectives.md](file:///D:/Campus_Pulse/docs/objectives.md) — Goals, KPIs, and scope boundaries.
- [solution_approach.md](file:///D:/Campus_Pulse/docs/solution_approach.md) — Technical implementation approach.
- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — Pipeline architecture, ER schema, and data flows.
