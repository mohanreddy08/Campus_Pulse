# Problem Statement

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Executive Summary

College canteens operate under tight daily demand windows (breakfast, lunch, and evening breaks), perishable inventory, and constrained kitchen capacity. Without structured data engineering and analytical visibility, canteen managers rely on intuition rather than evidence when deciding preparation quantities, menu offerings, and staffing levels.

**Campus Pulse – Smart Canteen & Student Experience Analytics** addresses this gap by establishing a reliable, local, Python-based data engineering pipeline that ingests canteen sales, menu master data, and student feedback, enforces strict data quality validation without silent data loss, persists curated records into SQLite, and produces actionable operational insights.

---

## 2. Background & Context

Campus food service experiences synchronized bursts of student footfall aligned with class timetables. Within `D:\Campus_Pulse`, a synthetic baseline dataset has already been staged in [data/raw/](file:///D:/Campus_Pulse/data/raw/README.txt) representing 12 consecutive days of operations (`2026-11-02` Monday through `2026-11-13` Friday) across three service slots (`Breakfast`, `Lunch`, `Evening`) and 15 menu items priced in Indian Rupees (INR).

Even within this small representative dataset, two real-world operational patterns emerge immediately:

- **High Sell-Out Incidence (Stockout Risk):** 70 of 144 valid item/date/time-slot observations (`48.6%`) sell out completely (`sold_quantity = prepared_quantity`), indicating widespread risk of unmet student demand.
- **Persistent Leftovers & Over-Preparation:** The remaining 74 of 144 valid observations (`51.4%`) end the service slot with unsold units (`sold_quantity < prepared_quantity`).
- **Wide Service-Time Variance:** Valid student feedback records show waiting times ranging from `2` minutes to `24` minutes, with ratings between `2` and `5`.
- **Unreliable Raw Data:** Both transactional (`sales.csv`) and qualitative (`feedback.csv`) feeds contain realistic anomalies—duplicates, blank keys/items, malformed dates, negative quantities/prices/wait times, out-of-range ratings, invalid time slots, and impossible inventory relationships (`sold_quantity > prepared_quantity`).

---

## 3. Core Problem Statement

> **College canteens face persistent operational inefficiencies—food wastage, food shortages, long waiting times, poor menu planning, and lack of reliable sales insights—because operational sales, menu, and student feedback data are fragmented, unvalidated, and never transformed into structured analytical outputs. A reproducible data pipeline is required to ingest, validate, clean, integrate, and analyze these datasets to produce evidence-based recommendations for canteen operations.**

### 3.1 Breakdown of Operational Problems

| # | Problem Area | Operational Manifestation | Evidence in Staged Dataset | Business Impact |
|---|---|---|---|---|
| 1 | **Food Wastage** | Over-preparation of perishable items leads to unsold food at the end of a service slot. | 74 of 144 valid sales observations (`51.4%`) have `sold_quantity < prepared_quantity`. | Direct material loss, disposal effort, lower sustainability, reduced profitability. |
| 2 | **Food Shortages & Stockouts** | Popular items run out before the slot ends; true demand is censored when stock hits zero. | 70 of 144 valid sales observations (`48.6%`) have `sold_quantity == prepared_quantity`. | Lost revenue, disappointed students, queue churn during short lecture breaks. |
| 3 | **Long Waiting Times** | Bottlenecks during peak slots cause unpredictable wait durations and lower satisfaction. | Valid `wait_minutes` span `2–24` minutes, with `"Waiting time was high"` present in comments. | Students miss classes or skip meals; degraded perception of canteen quality. |
| 4 | **Poor Menu Planning** | Uniform or guesswork prep quantities ignore item popularity, day-of-week shifts, and category mix. | 15 menu items span 3 categories (`Meals`, `Snacks`, `Beverages`), yet prep rarely matches demand closely. | Simultaneous over-stocking of slow movers and stockouts of best sellers. |
| 5 | **Lack of Sales & Experience Insights** | Raw CSV/JSON files cannot answer daily, slot-wise, category-wise, or satisfaction questions reliably. | No database, no standardized metrics, and no link between sales anomalies and feedback exists yet. | Decisions remain reactive, anecdotal, and non-auditable. |
| 6 | **Poor Data Quality & Fragmentation** | Duplicate IDs, invalid dates, negative numbers, missing values, and unmatched grain corrupt naive spreadsheets. | `sales.csv` has 8 invalid rows (`152` total, `144` valid); `feedback.csv` has 5 invalid rows (`53` total, `48` valid). | Silent double-counting of `prepared_quantity` or revenue; misleading averages and charts. |

---

## 4. Root Cause Analysis

```mermaid
flowchart TD
    A["No Structured Data Pipeline"] --> B["Fragmented CSV and JSON Files"]
    A --> C["No Automated Data Quality Checks"]
    B --> D["No Integrated Sales, Menu, and Feedback View"]
    C --> E["Duplicates, Invalid Dates, Negative Values, Missing Fields"]
    D --> F["Guesswork-Based Preparation Quantities"]
    E --> G["Unreliable Manual Calculations"]
    F --> H["Food Wastage (Over-Preparation)"]
    F --> I["Food Shortages (Stockouts)"]
    F --> J["Poor Menu Planning"]
    G --> K["Lack of Trusted Sales Insights"]
    D --> L["Uncorrelated Wait Times and Ratings"]
    L --> M["Slow Peak-Slot Service and Dissatisfaction"]
```

Key root causes identified during workspace discovery:

1. **Absence of a Validated Ingestion Layer:** Raw extracts are accepted without schema enforcement, reference checks against [menu.json](file:///D:/Campus_Pulse/data/raw/menu.json), or quarantine logging.
2. **Grain Confusion Risk:** Because `prepared_quantity` and `sold_quantity` sit at the `(order_date, time_slot, item)` grain, accidental duplicate rows (such as duplicate `TXN0001`) inflate both revenue and prepared quantities if summed directly.
3. **Unlinked Feedback Grain:** [feedback.csv](file:///D:/Campus_Pulse/data/raw/feedback.csv) lacks `transaction_id`, `order_time`, and `time_slot`, meaning naive joins to `sales.csv` would create Cartesian fan-out and double-counted metrics.
4. **No Standardized Operational KPIs:** Metrics such as sell-through rate, unsold ratio, stockout-risk frequency, and P90 wait time are not formally defined or tracked over time.

---

## 5. Stakeholder Impact Analysis

| Stakeholder | Current Pain Point | Impact of Unresolved Problem | Expected Benefit from Campus Pulse |
|---|---|---|---|
| **Canteen Manager** | Plans daily prep and procurement by intuition; lacks category revenue visibility. | Chronic waste on slow movers and missed sales on fast movers. | Daily/slot demand profiles, waste hot-spots, and evidence-based prep guidance. |
| **Kitchen & Prep Staff** | Sudden mid-slot stockouts or large end-of-slot leftovers; uneven workload. | Stress, rushed cooking, high wait times, unnecessary prep effort. | Clearer batch-sizing targets per item and time slot. |
| **Students** | Favorite items sell out early; wait times reach up to 24 minutes. | Dissatisfaction, rushed breaks, inconsistent food quality/value. | Better availability of preferred items, shorter queues, more responsive menu. |
| **College Administration** | Cannot audit food waste, service SLAs, or canteen performance objectively. | Student complaints without quantitative baseline data. | Transparent, repeatable KPI reports and sustainability tracking. |
| **Data Engineer / Analyst** | Raw files contain silent defects and mismatched grains. | Brittle ad-hoc scripts and inconsistent reporting numbers. | Clean, tested, idempotent SQLite pipeline with quarantine auditability. |

---

## 6. Current State vs. Desired State

| Dimension | Current State (As-Is) | Desired State (To-Be) |
|---|---|---|
| **Data Storage** | Static raw files (`sales.csv`, `feedback.csv`, `menu.json`) with no database. | Immutable raw zone + validated SQLite warehouse with enforced constraints and audit tables. |
| **Data Quality** | 8 invalid sales rows and 5 invalid feedback rows mixed with valid data. | Automated validation rules; invalid rows quarantined with explicit reason codes and never silently dropped. |
| **Analytics** | No repeatable KPI calculations or aggregations. | Standardized SQL views and Pandas/NumPy analytics covering sales, revenue, waste, ratings, and wait times. |
| **Reporting** | No visual or structured summaries. | Automated Matplotlib visualizations and concise, evidence-based operational recommendations. |
| **Verification** | No automated tests. | Comprehensive `pytest` suite validating parsing, DQ rules, grain safety, SQLite loads, and calculations. |
| **Decision-Making** | Reactive, anecdotal, guesswork-based. | Repeatable, auditable, data-driven menu and preparation planning. |

---

## 7. Key Analytical Constraints & Clarifications

1. **Synthetic Baseline Data:** All files in [data/raw/](file:///D:/Campus_Pulse/data/raw/README.txt) are deterministically generated synthetic records for development and validation; insights derived from them must be treated as analytical demonstrations rather than real campus outcomes.
2. **Retail Value vs. True Cost:** Only selling prices (`unit_price` / `standard_price` in INR) are available—no recipe cost or COGS data exists. Unsold food impact is therefore measured in **units** and **estimated unsold retail value (INR)**, not actual profit loss.
3. **Demand Censoring on Sell-Outs:** When `sold_quantity == prepared_quantity`, actual student demand may have been higher than recorded sales. Downstream recommendations must flag this explicitly rather than treating capped sales as unconstrained demand.
4. **No Application Code in Phase 1:** This document defines the problem boundaries only; pipeline implementation begins in subsequent phases.

---

## 8. Related Documents

- [objectives.md](file:///D:/Campus_Pulse/docs/objectives.md) — Objectives, KPIs, scope, and phased roadmap.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Functional, non-functional, and data quality requirements.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions, formulas, limitations, and future enhancements.
