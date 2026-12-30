# Proposed Solution Approach

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Solution Overview

**Campus Pulse** will be implemented as a **modular, batch-oriented Python Data Engineering pipeline** operating entirely on the local laptop. Instead of putting ingestion, cleaning, SQL, plotting, and reporting into a single brittle script (or a notebook), the solution separates each lifecycle responsibility into clean, testable modules backed by a configuration layer and a structured SQLite analytical warehouse.

---

## 2. Guiding Engineering Principles

1. **Immutable Raw Zone:** Files in `data/raw/` are never modified, renamed, or overwritten. Every transformation writes downstream artifacts to dedicated directories.
2. **Fail-Loud Schema, Quarantine Rows:** Structural errors (missing files/columns, corrupt menu master) stop the run immediately; row-level data defects are quarantined with clear reason codes—never silently dropped.
3. **Grain Discipline:** Every calculation explicitly respects dataset grain—`sales` at `(order_date, time_slot, item)`, `menu` at `item_id`, and `feedback` at `feedback_id`. Cross-table joins never mix incompatible grains directly.
4. **Idempotent Execution:** Re-running the pipeline produces identical SQLite tables, CSV exports, and KPI totals without accumulating duplicate records.
5. **Single Source of Truth for Rules & Paths:** File paths, domain enumerations, rating bounds, and analytical classification thresholds live in centralized configuration rather than scattered constants.
6. **Explainable Analytics:** Every recommendation links directly to underlying metrics, sample counts, and data caveats (such as sell-out demand censoring).
7. **Test-First Confidence:** Core validation, transformation, aggregation, and SQLite load behaviors are verified via automated `pytest` suites.

---

## 3. End-to-End Stage-by-Stage Approach

### Stage 1: Configuration & Ingestion
- Initialize a unique `run_id` and timestamped structured logger.
- Read `menu.json` (JSON), `sales.csv` (CSV), and `feedback.csv` (CSV) using explicit string/safe parsing so malformed values like `2026/35/12` or `not-a-date` are captured cleanly as validation errors instead of crashing the parser.
- Assert presence of mandatory headers/keys before row validation proceeds.

### Stage 2: Data Quality Validation, Deduplication & Quarantine
- **Menu Master Check:** Validate all 15 `menu.json` records first so canonical `(item, category, item_id, standard_price, is_vegetarian)` lookup maps are trustworthy.
- **Sales Validation (`152` raw rows):**
  - Trim string fields; check non-blank `transaction_id`.
  - Apply deterministic deduplication on `transaction_id` (`keep='first'`); route subsequent duplicates (e.g., duplicate `TXN0001`) to quarantine with `DUPLICATE_ID`.
  - Parse `order_date` (`YYYY-MM-DD` strict) and `order_time` (`HH:MM:SS` strict).
  - Verify `item` exists in `menu.json`, `category` is allowed and matches `menu.json`, and `time_slot` is in `{'Breakfast', 'Lunch', 'Evening'}`.
  - Verify `quantity`, `sold_quantity`, `prepared_quantity`, and `unit_price` are present, numeric, and non-negative.
  - Verify `prepared_quantity >= sold_quantity` and enforce unique natural key `(order_date, time_slot, item)`.
  - Verify `quantity == sold_quantity` consistency.
- **Feedback Validation (`53` raw rows):**
  - Trim strings; check non-blank `feedback_id`.
  - Apply deterministic deduplication on `feedback_id` (`keep='first'`); route conflicting duplicate `FB001` to quarantine with `DUPLICATE_ID`.
  - Parse `order_date` strictly (`YYYY-MM-DD`).
  - Verify `item` exists in `menu.json`.
  - Verify `rating` is an integer in `[1, 5]` and `wait_minutes` is present, numeric, and `>= 0`.
- **Quarantine Export:** Write all rejected rows (`8` sales + `5` feedback on baseline data) with `run_id`, `source_table`, `record_id`, `rejection_reason`, and serialized `raw_payload` to both CSV and SQLite.

### Stage 3: Transformation, Enrichment & Grain-Safe Calculations
- Join `menu.json` metadata (`item_id`, `standard_price`, `is_vegetarian`) onto valid sales (`144` rows) and feedback (`48` rows) using exact trimmed item names.
- Derive core analytical columns:
  - `line_revenue = quantity * unit_price` (INR)
  - `unsold_quantity = prepared_quantity - sold_quantity` (units)
  - `sell_through_rate = sold_quantity / prepared_quantity` (ratio, guarded against division by zero)
  - `waste_rate = unsold_quantity / prepared_quantity` (ratio, guarded against division by zero)
  - `is_stockout_risk = (sold_quantity == prepared_quantity)` (boolean flag indicating censored demand / sell-out risk)
  - `unsold_retail_value = unsold_quantity * unit_price` (INR, explicitly labeled as *retail value*, not COGS)
  - `price_variance = unit_price - standard_price`
  - `day_of_week` (Monday–Sunday) and `is_weekend` flag
  - `wait_bucket` (e.g., `Fast (≤10 min)`, `Moderate (11–18 min)`, `High (>18 min)`)
- Save curated processed CSV snapshots (`data/processed/`) for human inspection and traceability.

### Stage 4: SQLite Analytical Warehouse Loading
- Create the SQLite database (`data/warehouse/campus_pulse.db`) using explicit DDL with `PRAGMA foreign_keys = ON`.
- Load in dependency order inside a single transaction (rollback on failure):
  1. `dim_menu` (upsert/replace reference records)
  2. `fact_sales` (replace current batch or upsert by `transaction_id` with unique `(order_date, time_slot, item_id)` constraint)
  3. `fact_feedback` (replace current batch or upsert by `feedback_id`)
  4. `dq_rejected_records` (append per `run_id`, or replace per identical run policy)
  5. `pipeline_runs` (record audit metadata & reconciliation status: `SUCCESS` / `FAILED`)
- Create/refresh reusable analytical SQL views (`vw_*`) so KPIs are queryable directly with SQLite tools as well as Python.

### Stage 5: Analytical Computation Layer (SQL + Pandas/NumPy)
- Execute structured queries against the curated views and compute derived summaries with Pandas & NumPy:
  - Overall Executive Summary KPIs
  - Item-level Demand, Revenue, Best-Selling vs. Slow-Moving Classification
  - Daily & Weekday-vs-Weekend Demand Trend
  - Time-Slot Demand & Revenue Comparison (`Breakfast`, `Lunch`, `Evening`)
  - Category-Wise Revenue & Share (`Meals`, `Snacks`, `Beverages`)
  - Unsold Quantity, Waste Rate, Unsold Retail Value & Stockout-Risk Incidence
  - Student Experience Scorecard (`item`-level LEFT JOIN so `Fruit Bowl` appears explicitly with `feedback_count = 0`, `avg_rating = NULL`)
  - Waiting Time Percentiles (mean, median, P90), Rating Correlation (Pearson/Spearman), and Comment Theme Frequencies

### Stage 6: Visualization Layer (Matplotlib)
Export clean, labeled, static `.png` charts (non-interactive `Agg` backend) to `outputs/charts/`:

| Chart ID | Chart Type | Title / Purpose | Objective |
|---|---|---|---|
| `CH-01` | Horizontal Bar | Top & Bottom Selling Items by Units Sold and Revenue (INR) | `OBJ-01, OBJ-02` |
| `CH-02` | Grouped Bar / Donut | Revenue Share & Units Sold by Category (`Meals`, `Snacks`, `Beverages`) | `OBJ-04` |
| `CH-03` | Line + Bar Chart | Daily Revenue & Units Sold Trend (`2026-11-02` to `2026-11-13`) | `OBJ-03` |
| `CH-04` | Stacked/Grouped Bar | Time-Slot Demand: Sold vs. Unsold Quantities (`Breakfast`, `Lunch`, `Evening`) | `OBJ-03, OBJ-05` |
| `CH-05` | Heatmap / Matrix | Item × Time-Slot Demand or Unsold Rate Matrix | `OBJ-02, OBJ-03, OBJ-05` |
| `CH-06` | Diverging / Ranked Bar | Top Waste Items (Unsold Units & Waste Rate %) vs. Stockout-Risk % | `OBJ-05` |
| `CH-07` | Scatter / Box Plot | Waiting Time (min) vs. Student Rating (1–5) & Distribution | `OBJ-06` |
| `CH-08` | Horizontal Bar | Item-Level Average Rating & Feedback Volume (highlighting `n` and `Fruit Bowl` = no feedback) | `OBJ-06` |

### Stage 7: Evidence-Based Recommendation Engine
A deterministic, transparent rule-based engine classifies each item/slot using configurable thresholds and emits prioritized recommendations covering:
- **Prep Reduction Candidates** (high waste rate + low stockout-risk frequency)
- **Prep Expansion / Safety-Buffer Candidates** (high sell-out / stockout-risk rate + strong demand/rating)
- **Menu Review / Trial Candidates** (slow movers with low demand or weak ratings)
- **Queue / Service-Speed Priorities** (items with elevated P90/mean wait times or `"Waiting time was high"` complaints)
- **Data Collection Gaps** (items with missing feedback such as `Fruit Bowl`; need for `time_slot` & `COGS` capture)

### Stage 8: Automated Testing Strategy (`pytest`)
Test suites will validate:
- **Unit Tests:** Date/time parsing, derived metric formulas, division-by-zero guards, recommendation rule triggers.
- **Data Quality Tests:** Synthetic fixtures verifying every DQ rule (`DQ-01` through `DQ-14`), multi-defect tagging, and `keep='first'` deduplication.
- **Grain & Math Tests:** Exact verification that duplicate `TXN0001` does **not** inflate `prepared_quantity` or revenue; exact verification that `LEFT JOIN` to feedback never causes sales fan-out; explicit check that `Fruit Bowl` keeps zero feedback without errors.
- **SQLite Integration Tests:** FK enforcement, `CHECK` constraints, idempotent double-run yielding identical row counts and KPI sums.
- **End-to-End Smoke Test:** Running the full pipeline against temporary test directories leaves `data/raw/` untouched and satisfies `raw == clean + rejected`.

---

## 4. Planned Repository Structure (For Future Phases Only)

> **Phase 1 Constraint:** None of the code directories below are created during Phase 1. Only `docs/` is created now.

```text
D:\Campus_Pulse\
├── docs\                        # Phase 1 deliverables (CREATED NOW)
│   ├── problem_statement.md
│   ├── project_requirements.md
│   ├── objectives.md
│   ├── feasibility_study.md
│   ├── solution_approach.md
│   ├── architecture.md
│   └── business_requirements.md
├── data\
│   ├── raw\                     # Existing immutable raw data (DO NOT MODIFY)
│   ├── processed\               # Planned: curated clean CSVs + rejected/quarantine CSV
│   └── warehouse\               # Planned: campus_pulse.db (SQLite)
├── config\                      # Planned: central settings & validation thresholds
├── src\                         # Planned: modular Python pipeline package
│   └── campus_pulse\
│       ├── config.py
│       ├── ingestion.py
│       ├── validation.py
│       ├── transformation.py
│       ├── database.py
│       ├── analytics.py
│       ├── visualization.py
│       ├── recommendations.py
│       └── pipeline.py
├── outputs\                     # Planned: charts/, reports/
├── logs\                        # Planned: structured execution logs
├── tests\                       # Planned: pytest test suite
├── requirements.txt             # Existing dependency lock list
└── venv\                        # Existing Python 3.13 virtual environment
```

---

## 5. Key Design Decisions & Trade-offs

| Decision | Chosen Option | Rejected Alternative | Rationale |
|---|---|---|---|
| **Storage Engine** | SQLite | CSV-only / PostgreSQL | SQLite enforces relational integrity (`PK`/`FK`/`CHECK`), supports SQL views, requires zero server setup, and outperforms CSV-only pipelines. |
| **Execution Mode** | Local Batch Pipeline | Streaming / Kafka | Matches static daily/end-of-shift CSV/JSON files and laptop-based constraints without unnecessary infrastructure overhead. |
| **Invalid Data Handling** | Quarantine with Reason Codes | Silent Drop / Auto-Imputation | Preserves auditability and prevents masking real canteen data-entry bugs or fabricating sales/ratings. |
| **Duplicate Resolution** | Deterministic `keep='first'` + Quarantine Remainder | Keep Last / Sum Duplicates | Matches `README.txt` warning against summing `prepared_quantity`; explicitly records conflicting duplicate `FB001` for human review. |
| **Recommendation Method** | Transparent Rule-Based Matrix | Black-Box ML Model | With only 12 days of synthetic data (`144` rows), ML models would overfit severely; rule-based thresholds are auditable and trustworthy. |
| **Visualization** | Static Matplotlib PNGs | Live Web Dashboard | Satisfies stack requirements, exports portable stakeholder artifacts, and runs cleanly offline with zero server maintenance. |

---

## 6. Related Documents

- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — System diagram, data flow, ER diagram, and SQLite schema.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Detailed DQ rules and functional requirements.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions, formulas, and recommendation quadrant definitions.
