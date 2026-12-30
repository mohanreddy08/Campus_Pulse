# Data Pipeline Architecture & Data Flow

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Architecture Overview

**Campus Pulse** follows a **Medallion-inspired Local Batch Analytics Architecture** (Raw → Validated/Curated & Quarantine → Analytical SQLite Warehouse → Insights, Charts & Recommendations). Every stage is decoupled, deterministic, logged, and verifiable via automated tests.

---

## 2. High-Level System Architecture Diagram

```mermaid
flowchart LR
    subgraph Sources["Raw Zone (Immutable)"]
        M["menu.json (15 items)"]
        S["sales.csv (152 rows)"]
        F["feedback.csv (53 rows)"]
    end

    subgraph Pipeline["Python Data Engineering Pipeline (src/campus_pulse)"]
        ING["Ingestion and Schema Check"]
        VAL["Validation and Deduplication Engine"]
        TRF["Transform, Enrich and Metrics"]
        ANA["Analytics Engine (SQL + Pandas/NumPy)"]
        VIZ["Visualization Engine (Matplotlib)"]
        REC["Recommendation Engine (Rule-Based)"]
    end

    subgraph Curated["Curated and Quarantine Zone"]
        CLN["data/processed/ Clean CSVs"]
        REJ["data/processed/ Rejected CSV"]
    end

    subgraph Warehouse["SQLite Warehouse (campus_pulse.db)"]
        DB["Core Tables: dim_menu, fact_sales, fact_feedback"]
        AUD["Audit Tables: dq_rejected_records, pipeline_runs"]
        VWS["Analytical Views: vw_*"]
    end

    subgraph Outputs["Presentation Layer"]
        CHT["outputs/charts/*.png"]
        RPT["outputs/reports/ KPI and Recs"]
        LOG["logs/pipeline.log"]
    end

    M --> ING
    S --> ING
    F --> ING
    ING --> VAL
    VAL -->|"Valid rows"| TRF
    VAL -->|"Invalid / Duplicate rows"| REJ
    REJ --> AUD
    TRF --> CLN
    TRF --> DB
    DB --> VWS
    VWS --> ANA
    ANA --> VIZ
    ANA --> REC
    VIZ --> CHT
    REC --> RPT
    ING -.-> LOG
    VAL -.-> LOG
    DB -.-> LOG
```

---

## 3. End-to-End Data Flow Explanation

### 3.1 Baseline Row-Count Reconciliation Flow

| Stage | `menu.json` | `sales.csv` | `feedback.csv` | Notes |
|---|---:|---:|---:|---|
| **1. Raw Ingestion** | `15` | `152` | `53` | Loaded read-only from `data/raw/`. |
| **2. Structural Check** | Pass | Pass | Pass | Required headers/keys verified before row rules. |
| **3. Deduplication (`keep='first'`)** | `0` dup | `1` dup (`TXN0001`) | `1` dup (`FB001`) | Duplicates routed to quarantine with `DUPLICATE_ID`. |
| **4. Domain & Ref Validation** | `0` bad | `7` bad (`TXN_BAD001–007`) | `4` bad (`FB_BAD001–004`) | Bad rows tagged with reason code(s) & quarantined. |
| **5. Total Quarantined** | **`0`** | **`8`** | **`5`** | Stored in rejected CSV + `dq_rejected_records`. |
| **6. Clean & Enriched** | **`15`** | **`144`** | **`48`** | Reconciliation invariant: `raw == clean + rejected`. |
| **7. SQLite Warehouse Load** | `15` (`dim_menu`) | `144` (`fact_sales`) | `48` (`fact_feedback`) | Atomic transaction with FK & `CHECK` enforcement. |

### 3.2 Step-by-Step Data Movement

1. **Extract (Read-Only):** Raw CSV and JSON files are read from `data/raw/` with raw text preservation so invalid values remain auditable in quarantine logs.
2. **Validate Master First:** `menu.json` is validated and converted into an in-memory canonical reference dictionary (`item → {item_id, category, standard_price, is_vegetarian}`).
3. **Validate & Split Fact Streams:**
   - `sales.csv` passes through deduplication, type/date/time checks, category/time-slot allowlists, numeric non-negativity checks, `prepared_quantity >= sold_quantity`, natural key uniqueness `(order_date, time_slot, item)`, and menu reference check.
   - `feedback.csv` passes through deduplication, date checks, menu reference check, `rating ∈ {1..5}`, and `wait_minutes >= 0`.
   - Each stream forks into **valid** records and **rejected** records.
4. **Transform & Enrich:** Valid records are standardized (trimmed text, ISO dates, numeric dtypes), enriched with `item_id` and calendar features (`day_of_week`, `is_weekend`), and augmented with derived metrics (`line_revenue`, `unsold_quantity`, `sell_through_rate`, `waste_rate`, `is_stockout_risk`, `unsold_retail_value`, `wait_bucket`).
5. **Persist & Audit:** Clean tables and quarantine records are written to `data/processed/` and loaded atomically into `data/warehouse/campus_pulse.db`. Run statistics and pass/fail status are committed to `pipeline_runs`.
6. **Aggregate & Present:** Analytical SQL views power Pandas/NumPy summaries, Matplotlib `.png` charts, and the evidence-based recommendations brief.

---

## 4. Logical Storage Zones

| Zone | Planned Path | Purpose | Mutability | Format |
|---|---|---|---|---|
| **Raw Zone** | `data/raw/` | Original source drops (`menu.json`, `sales.csv`, `feedback.csv`, `README.txt`). | **Immutable / Read-Only** | CSV, JSON, TXT |
| **Processed Zone** | `data/processed/` | Cleaned tabular extracts and quarantine rejection files per pipeline run. | Overwritten / versioned by `run_id` | CSV |
| **Warehouse Zone** | `data/warehouse/campus_pulse.db` | Relational analytical store, audit tables, and SQL views. | Transactional updates (idempotent) | SQLite 3 |
| **Presentation Zone** | `outputs/charts/`, `outputs/reports/` | Exported PNG visualizations, KPI CSV tables, recommendations Markdown brief. | Regenerated cleanly per run | PNG, CSV, MD |
| **Observability Zone** | `logs/` | Structured execution logs and validation warning summaries. | Append-only | LOG / TXT |

---

## 5. SQLite Relational Schema & ER Diagram

```mermaid
erDiagram
    dim_menu ||--o{ fact_sales : "item_id"
    dim_menu ||--o{ fact_feedback : "item_id"
    pipeline_runs ||--o{ fact_sales : "run_id"
    pipeline_runs ||--o{ fact_feedback : "run_id"
    pipeline_runs ||--o{ dq_rejected_records : "run_id"

    dim_menu {
        INTEGER item_id PK
        TEXT item UK
        TEXT category
        REAL standard_price
        INTEGER is_vegetarian
    }

    fact_sales {
        TEXT transaction_id PK
        TEXT order_date
        TEXT order_time
        INTEGER item_id FK
        TEXT time_slot
        INTEGER quantity
        REAL unit_price
        INTEGER sold_quantity
        INTEGER prepared_quantity
        REAL line_revenue
        INTEGER unsold_quantity
        REAL sell_through_rate
        REAL waste_rate
        INTEGER is_stockout_risk
        REAL unsold_retail_value
        TEXT day_of_week
        INTEGER is_weekend
        TEXT run_id FK
    }

    fact_feedback {
        TEXT feedback_id PK
        TEXT order_date
        INTEGER item_id FK
        INTEGER rating
        REAL wait_minutes
        TEXT wait_bucket
        TEXT comment
        TEXT run_id FK
    }

    dq_rejected_records {
        INTEGER reject_id PK
        TEXT run_id FK
        TEXT source_table
        TEXT record_id
        TEXT rejection_reason
        TEXT raw_payload
        TEXT rejected_at
    }

    pipeline_runs {
        TEXT run_id PK
        TEXT started_at
        TEXT finished_at
        TEXT status
        INTEGER sales_raw_count
        INTEGER sales_clean_count
        INTEGER sales_rejected_count
        INTEGER feedback_raw_count
        INTEGER feedback_clean_count
        INTEGER feedback_rejected_count
        INTEGER menu_count
        TEXT notes
    }
```

### 5.1 Key Integrity Constraints

- **Foreign Keys:** Enabled on every connection via `PRAGMA foreign_keys = ON`.
- **`dim_menu`:** `item` marked `UNIQUE NOT NULL`; `category IN ('Meals', 'Snacks', 'Beverages')`; `standard_price > 0`; `is_vegetarian IN (0, 1)`.
- **`fact_sales`:**
  - `PRIMARY KEY (transaction_id)`
  - `UNIQUE (order_date, time_slot, item_id)` — enforces the exact observation grain at the database level.
  - `CHECK (time_slot IN ('Breakfast', 'Lunch', 'Evening'))`
  - `CHECK (quantity >= 0 AND sold_quantity >= 0 AND prepared_quantity >= 0 AND unit_price >= 0)`
  - `CHECK (prepared_quantity >= sold_quantity)`
- **`fact_feedback`:**
  - `PRIMARY KEY (feedback_id)`
  - `CHECK (rating BETWEEN 1 AND 5)`
  - `CHECK (wait_minutes >= 0)`
- **Indexes:** Secondary indexes on `fact_sales(order_date)`, `fact_sales(time_slot)`, `fact_sales(item_id)`, and `fact_feedback(item_id)`, `fact_feedback(order_date)` to keep analytical queries fast at larger volumes.

### 5.2 Analytical SQL Views

| View Name | Grain | Primary Contents |
|---|---|---|
| `vw_item_performance` | 1 row per `item_id` (15 rows) | Total sold, total prepared, total revenue (INR), unsold units, waste rate %, sell-through %, stockout-risk observations & %. |
| `vw_daily_slot_demand` | 1 row per `(order_date, time_slot)` (36 rows) | Daily/slot units sold, prepared, unsold, gross revenue, stockout-risk item count, `day_of_week`, `is_weekend`. |
| `vw_category_revenue` | 1 row per `category` (3 rows) | Total units sold, gross revenue (INR), revenue share %, total unsold units, category waste rate %. |
| `vw_item_feedback` | 1 row per `item_id` (15 rows) | Feedback count `n`, avg/min/max rating, avg/max wait time (`LEFT JOIN` preserves `Fruit Bowl` with `n = 0`, `NULL` averages). |
| `vw_waste_and_stockout` | 1 row per `(item_id, time_slot)` | Item × slot breakdown of prepared vs. sold, unsold units, waste %, unsold retail value (INR), and sell-out incidence. |
| `vw_item_scorecard` | 1 row per `item_id` (15 rows) | Safe join of **pre-aggregated** `vw_item_performance` + **pre-aggregated** `vw_item_feedback` (zero fan-out). |

---

## 6. Data Grain & Anti-Fan-Out Join Strategy

> **Critical Architectural Rule:** Never join raw `fact_sales` directly to raw `fact_feedback`.

Why? Because:
1. `fact_sales` has grain **`(order_date, time_slot, item_id)`** (e.g., 144 rows).
2. `fact_feedback` has grain **`feedback_id`** and lacks both `transaction_id` and `time_slot` (e.g., 48 rows).
3. Joining them directly on `item_id` (or even `(order_date, item_id)`) multiplies rows (many-to-many), silently inflating `SUM(line_revenue)` and `SUM(prepared_quantity)` and distorting `AVG(rating)`.

**Safe Pattern Enforced by Architecture:**
- Aggregate `fact_sales` → `item_id` grain (`vw_item_performance`: 15 rows).
- Aggregate `fact_feedback` → `item_id` grain (`vw_item_feedback`: 15 rows via `LEFT JOIN dim_menu`).
- Join the two **1-row-per-item** views on `item_id` (`vw_item_scorecard`: strictly 15 rows).

---

## 7. Execution Sequence & Idempotency Flow

```mermaid
sequenceDiagram
    participant CLI as Pipeline Runner
    participant RAW as data/raw/
    participant VAL as Validation Engine
    participant DB as SQLite Warehouse
    participant OUT as Outputs (Charts/Reports)

    CLI->>DB: Create tables/views if not exist (PRAGMA foreign_keys=ON)
    CLI->>DB: Insert pipeline_runs (status=RUNNING)
    CLI->>RAW: Read menu.json, sales.csv, feedback.csv
    CLI->>VAL: Validate menu master (fail fast if invalid)
    CLI->>VAL: Validate & deduplicate sales + feedback
    VAL-->>CLI: Clean DataFrames + Rejected DataFrame
    CLI->>CLI: Assert raw == clean + rejected
    CLI->>DB: BEGIN TRANSACTION
    CLI->>DB: Refresh dim_menu, fact_sales, fact_feedback (idempotent)
    CLI->>DB: Record dq_rejected_records for run_id
    CLI->>DB: COMMIT
    alt Validation / DB Error
        CLI->>DB: ROLLBACK & mark pipeline_runs FAILED
    end
    CLI->>DB: Query analytical SQL views (vw_*)
    CLI->>OUT: Export processed CSVs, PNG charts, recs brief
    CLI->>DB: Update pipeline_runs (status=SUCCESS, counts)
```

---

## 8. Error Handling, Logging & Recovery

- **Structured Log Format:** `TIMESTAMP | LEVEL | run_id | module | message`.
- **Transactional Atomicity:** SQLite loads wrap all core table writes in a single transaction so partial/corrupt database states cannot occur if an error interrupts execution.
- **Deterministic Re-Runs:** Because `data/raw/` is untouched and database writes replace/upsert keyed by canonical PKs (`item_id`, `transaction_id`, `feedback_id`), recovering from any failure simply means fixing the issue and re-running the pipeline.

---

## 9. Scalability & Evolution Path

| Scale / Maturity Stage | Current Local Baseline | Evolved Production Architecture |
|---|---|---|
| **Volume** | Hundreds of rows (`~14 KB`) | Millions of rows → partitioned Parquet + DuckDB or PostgreSQL |
| **Scheduling** | Manual CLI run on laptop | Automated daily schedule (Windows Task Scheduler / cron / Airflow) |
| **Data Capture** | Batch CSV/JSON drops | POS API / QR feedback form emitting `transaction_id` & `time_slot` |
| **Consumption** | Static PNG charts + Markdown briefs | Interactive BI dashboard (Streamlit / Power BI / Metabase) |
| **Analytics** | Descriptive KPIs + rule-based recs | Time-series demand forecasting + COGS margin optimization + NLP sentiment |

---

## 10. Related Documents

- [solution_approach.md](file:///D:/Campus_Pulse/docs/solution_approach.md) — Stage-by-stage implementation plan & design trade-offs.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — DQ rules, source schemas, and NFRs.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions, KPI formulas, and limitations.
