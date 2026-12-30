# Objectives and Project Scope

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Primary Project Goal

To design and build a modular, locally executable Python Data Engineering pipeline that transforms raw canteen sales, menu master, and student feedback datasets into a validated SQLite analytical warehouse, reliable KPI summaries, visual insights, and evidence-based operational recommendations aimed at reducing food wastage, improving service efficiency, and aligning menu planning with student demand.

---

## 2. Project Objectives

Each project objective maps directly to measurable analytical outputs, source tables, and validation criteria.

| ID | Objective | Analytical Focus | Source Data | Expected Output | Measurable Success Criterion |
|---|---|---|---|---|---|
| **OBJ-01** | **Analyse food sales and demand** | Measure total units sold, total revenue (INR), active trading days, and item-level demand volume across the observation window. | `sales.csv`, `menu.json` | Item & overall demand summary table, SQL view, summary chart | 100% of valid sales rows (`144/144`) reconciled with zero duplicate inflation. |
| **OBJ-02** | **Identify best-selling and slow-moving food items** | Rank menu items by units sold, revenue contribution, and sell-through rate to distinguish high-velocity staples from underperforming items. | `sales.csv`, `menu.json` | Top-N / Bottom-N item ranking table and horizontal bar chart | Every item in `menu.json` (`15/15`) classified cleanly using documented thresholds. |
| **OBJ-03** | **Analyse daily and time-slot-wise demand** | Compare demand volume and revenue across calendar days (`2026-11-02` to `2026-11-13`), weekday vs. weekend, and slots (`Breakfast`, `Lunch`, `Evening`). | `sales.csv` | Daily trend chart, slot comparison chart, date × slot heatmap/table | All 12 dates and 3 time slots aggregated without missing or double-counted observations. |
| **OBJ-04** | **Calculate category-wise revenue** | Aggregate gross revenue (INR), revenue share (%), units sold, and average price realized across `Meals`, `Snacks`, and `Beverages`. | `sales.csv`, `menu.json` | Category revenue summary table and share/bar visualization | Sum of category revenues equals total line revenue within rounding tolerance (`±0.01 INR`). |
| **OBJ-05** | **Identify unsold food quantities** | Compute `unsold_quantity = prepared_quantity - sold_quantity`, waste rate (%), sell-through (%), and stockout-risk flags (`sold == prepared`) per item and slot. | `sales.csv`, `menu.json` | Waste & stockout analysis table, waste chart, retail-value-at-risk summary | Calculated strictly on validated, deduplicated rows with `prepared_quantity >= sold_quantity`. |
| **OBJ-06** | **Analyse student ratings and waiting times** | Summarize average/median ratings, rating distributions, mean/median/P90 wait times, comment themes, and correlation between wait time and rating. | `feedback.csv`, `menu.json` | Item experience scorecard, wait-time distribution chart, comment summary | Feedback joined safely at `item` level only; items with zero feedback (e.g., `Fruit Bowl`) explicitly flagged as `N/A` / `No feedback`. |
| **OBJ-07** | **Produce evidence-based recommendations** | Translate combined demand, waste, stockout-risk, rating, and wait-time evidence into actionable prep, menu, and queue recommendations. | Curated SQLite views | Structured Markdown/CSV recommendation brief citing exact supporting metrics | Every recommendation references quantified evidence, sample size, and relevant caveats (e.g., sell-out censoring). |

---

## 3. Cross-Cutting Engineering Objectives

Beyond the seven core analytical objectives, the solution must achieve three foundational data engineering objectives:

1. **Data Quality & Auditability:** Detect and quarantine all malformed, duplicated, incomplete, or domain-violating records with explicit rejection reasons—never dropping rows silently.
2. **Storage Reliability & Idempotency:** Persist curated, normalized tables in SQLite with primary keys, foreign keys, and `CHECK` constraints so re-running the pipeline never duplicates records or corrupts aggregates.
3. **Automated Testability:** Protect business logic (deduplication, validation rules, grain-safe revenue/unsold calculations, SQLite integrity, and edge cases) with automated `pytest` tests.

---

## 4. Project Key Performance Indicators (KPIs)

| Category | KPI Name | Target / Benchmark (Pipeline Quality) | Operational Interpretation |
|---|---|---|---|
| **Data Quality** | Raw-to-Clean Reconciliation | `100%` (`clean + rejected == raw`) | Zero unaccounted records during ingestion. |
| **Data Quality** | Intentional Anomaly Capture | `13/13` known bad rows quarantined (`8` sales + `5` feedback) | Confirms validation rules catch documented defects. |
| **Sales & Demand** | Total Units Sold & Gross Revenue (INR) | Computed accurately for `144` valid rows | Baseline throughput and revenue monitoring. |
| **Inventory / Waste** | Unsold Quantity & Waste Rate (%) | Tracked per item, category, date, and slot | Pinpoints over-prepared perishable items. |
| **Service Availability** | Sell-Out / Stockout-Risk Rate (%) | Tracked per item and slot (baseline: `70/144 = 48.6%`) | Flags demand censoring and missed-sale opportunities. |
| **Student Experience** | Mean / Median Rating (1–5) & Avg / P90 Wait (min) | Tracked overall and per item (with sample count `n`) | Balances speed and satisfaction across menu items. |
| **Verification** | Automated Test Pass Rate | `100%` passing `pytest` suite | Guarantees safe refactoring and repeatable results. |

---

## 5. Project Scope

### 5.1 In-Scope

- Local laptop execution using Python `3.13`, Pandas, NumPy, SQLite, Matplotlib, Pytest, CSV, and JSON (per [requirements.txt](file:///D:/Campus_Pulse/requirements.txt)).
- Ingestion of the three existing raw source files in `data/raw/`:
  - `sales.csv` (152 rows: 144 valid, 8 invalid)
  - `feedback.csv` (53 rows: 48 valid, 5 invalid)
  - `menu.json` (15 master items)
- Schema validation, type coercion, reference integrity checks against `menu.json`, deduplication (`keep='first'`), and quarantine export with reason codes.
- Creation of derived analytical attributes: `line_revenue`, `unsold_quantity`, `sell_through_rate`, `waste_rate`, `is_stockout_risk`, `unsold_retail_value`, `day_of_week`, `is_weekend`, `wait_bucket`.
- Local SQLite analytical database with star-friendly dimension/fact tables, audit tables, and reusable analytical SQL views.
- Static Matplotlib visualizations saved to disk for executive/stakeholder review.
- Structured, rule-based, evidence-backed recommendations report.
- Automated `pytest` test suite verifying data quality, calculations, database constraints, and pipeline idempotency.
- Complete Phase 1 technical and business documentation in `docs/`.

### 5.2 Out-of-Scope (Current Project Baseline)

- Real-time POS integration, payment gateway hooks, or live streaming ingestion (Kafka/MQTT).
- Web application, mobile app, or interactive BI dashboard (e.g., Streamlit, Dash, Power BI, Tableau).
- Machine learning demand forecasting, clustering, or predictive time-series models (documented as future enhancements).
- Natural language processing (NLP) / sentiment modeling beyond exact-match/keyword grouping of synthetic comment strings.
- Cloud infrastructure deployment (AWS/GCP/Azure), Docker orchestration, or multi-user authentication.
- Cost-of-goods-sold (COGS), ingredient/recipe explosion, supplier purchasing, or true net-profit calculations (absent from raw data).
- Student-level profiling or personally identifiable information (PII) processing.
- Multi-canteen federation across multiple campus buildings.

---

## 6. Phased Delivery Roadmap

```mermaid
flowchart LR
    P1["Phase 1: Init and Requirements (Current)"] --> P2["Phase 2: Project Setup and Config"]
    P2 --> P3["Phase 3: Ingestion, DQ and Cleaning"]
    P3 --> P4["Phase 4: SQLite Warehouse and Views"]
    P4 --> P5["Phase 5: Analytics, Charts and Recommendations"]
    P5 --> P6["Phase 6: Pytest Verification and Final Report"]
```

| Phase | Core Focus | Key Deliverables | Status |
|---|---|---|---|
| **Phase 1** | Initialization & Requirement Analysis | 7 Markdown docs inside `docs/` | **In Progress (No App Code)** |
| **Phase 2** | Scaffolding & Configuration | Modular package layout (`src/`, `tests/`, `config/`), logging setup | Planned |
| **Phase 3** | Ingestion, Validation & Quarantine | Loaders, validators, deduplication, cleaned & rejected datasets | Planned |
| **Phase 4** | SQLite Warehouse & SQL Views | Schema DDL, idempotent loader, analytical views, run audit table | Planned |
| **Phase 5** | Analytics, Visuals & Recommendations | KPI tables, Matplotlib charts, evidence-based recommendations brief | Planned |
| **Phase 6** | Verification & Packaging | Full `pytest` suite, end-to-end validation, user guide & README | Planned |

---

## 7. Dependencies & Key Assumptions

- **Existing Virtual Environment:** Project runs inside the existing `D:\Campus_Pulse\venv` (Python `3.13.12`) with all core packages pre-installed.
- **Data Stability:** Phase 2–6 implementation assumes raw files in `data/raw/` remain immutable and follow the contract documented in [data/raw/README.txt](file:///D:/Campus_Pulse/data/raw/README.txt).
- **Currency & Locale:** All monetary metrics are reported in Indian Rupees (INR / ₹); timestamps represent local canteen operating time without timezone conversions.
- **Sample Size Awareness:** Recommendations generated from a 12-day synthetic window (and 48 valid feedback rows across 14 of 15 items) represent directional demonstrations, not statistically definitive seasonal forecasts.

---

## 8. Related Documents

- [problem_statement.md](file:///D:/Campus_Pulse/docs/problem_statement.md) — Detailed operational problem context.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Full functional and non-functional specifications.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions, KPI definitions, and future enhancements.
