# Project Folder Structure & Module Guide

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 2 – Complete Project Folder Structure  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Complete Directory Tree

> `venv/` is omitted below beyond its top-level entry because it contains installed third-party packages.

```text
D:\Campus_Pulse\
├── data\
│   ├── raw\
│   │   ├── feedback.csv
│   │   ├── menu.json
│   │   ├── README.txt
│   │   └── sales.csv
│   ├── processed\
│   │   └── .gitkeep
│   └── rejected\
│       └── .gitkeep
├── database\
│   └── .gitkeep
├── src\
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── file_loader.py
│   ├── data_profiler.py
│   ├── cleaning.py
│   ├── validation.py
│   ├── database.py
│   ├── analysis.py
│   ├── visuals.py
│   ├── report_generator.py
│   └── utils.py
├── output\
│   ├── charts\
│   │   └── .gitkeep
│   ├── reports\
│   │   └── .gitkeep
│   └── logs\
│       └── .gitkeep
├── tests\
│   ├── __init__.py
│   ├── test_cleaning.py
│   ├── test_validation.py
│   ├── test_analysis.py
│   └── test_database.py
├── scripts\
│   ├── generate_dataset.py
│   └── run_pipeline.py
├── docs\
│   ├── problem_statement.md
│   ├── project_requirements.md
│   ├── objectives.md
│   ├── feasibility_study.md
│   ├── solution_approach.md
│   ├── architecture.md
│   ├── business_requirements.md
│   └── folder_structure.md
├── venv\                         # Existing Python 3.13 virtual environment
├── requirements.txt              # Existing pinned dependency list (preserved)
├── .gitignore
└── README.md
```

---

## 2. Directory Responsibilities

| Directory | Purpose | Mutability / Git Policy |
|---|---|---|
| `data/raw/` | Original synthetic source files (`sales.csv`, `feedback.csv`, `menu.json`, `README.txt`). | **Immutable / Read-Only.** Preserved intact. |
| `data/processed/` | Cleaned, standardized, and enriched tabular datasets ready for loading and inspection. | Regenerated per pipeline run (contents ignored in git; `.gitkeep` tracked). |
| `data/rejected/` | Quarantined invalid and duplicate records annotated with rejection reason codes and raw payload. | Regenerated / audited per pipeline run (contents ignored in git; `.gitkeep` tracked). |
| `database/` | Local SQLite relational analytical warehouse (e.g., `campus_pulse.db`). | Transactional local DB (DB files ignored in git; `.gitkeep` tracked). |
| `src/` | Core modular Python package containing one focused module per pipeline stage. | Source-controlled. |
| `output/charts/` | Static Matplotlib PNG/SVG visualizations exported for stakeholder review. | Regenerated per pipeline run (contents ignored in git). |
| `output/reports/` | Exported KPI summary tables and evidence-based Markdown (or optional Excel/PDF) reports. | Regenerated per pipeline run (contents ignored in git). |
| `output/logs/` | Timestamped structured logs capturing stage progress, counts, warnings, and errors. | Local execution logs (contents ignored in git). |
| `tests/` | Automated `pytest` unit, data quality, grain-safety, and SQLite integration tests. | Source-controlled. |
| `scripts/` | Thin command-line entry scripts invoking package functions without duplicating logic. | Source-controlled. |
| `docs/` | Phase 1 requirements/architecture documents plus this folder structure guide. | Source-controlled. |

---

## 3. Reconciliation Note with Phase 1 Docs

Phase 1 documentation ([solution_approach.md](file:///D:/Campus_Pulse/docs/solution_approach.md), [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md)) described logical zone names before the final directory layout was locked. Phase 2 standardizes the physical paths below—existing Phase 1 documents are preserved unchanged:

| Logical Zone (Phase 1 Draft) | Canonical Physical Path (Phase 2) |
|---|---|
| `src/campus_pulse/` | `src/` |
| `data/processed/` (rejected CSVs) | `data/rejected/` |
| `data/warehouse/` | `database/` |
| `outputs/charts/` & `outputs/reports/` | `output/charts/` & `output/reports/` |
| `logs/` | `output/logs/` |

---

## 4. Module Responsibilities

### 4.1 Core Package (`src/`)

| Module | Single Responsibility |
|---|---|
| `src/__init__.py` | Marks `src` as a Python package and exposes package version metadata (`0.1.0`). |
| `src/main.py` | Thin pipeline orchestrator coordinating module calls in order; holds no heavy business logic. |
| `src/config.py` | Central source of truth for project-relative paths, allowed enums, rating bounds, and analytical thresholds. |
| `src/file_loader.py` | Read-only ingestion of `menu.json`, `sales.csv`, and `feedback.csv` with UTF-8 encoding and schema header checks. |
| `src/data_profiler.py` | Computes raw and post-cleaning data profiles (row counts, dtypes, nulls, duplicates, distributions, ranges). |
| `src/cleaning.py` | Text/date/time/numeric standardization, deterministic `keep='first'` deduplication, menu enrichment, and derived metrics. |
| `src/validation.py` | Enforces `DQ-01`–`DQ-14` rules, checks referential integrity against `menu.json`, and splits valid vs. quarantined rows with reason codes. |
| `src/database.py` | Manages SQLite connections (`PRAGMA foreign_keys = ON`), schema DDL, constraints, idempotent loads, and analytical SQL views. |
| `src/analysis.py` | Queries SQLite views and computes Pandas/NumPy KPIs, grain-safe item scorecards, and evidence-based recommendations. |
| `src/visuals.py` | Generates labeled, static Matplotlib charts under `output/charts/` using the non-interactive `Agg` backend. |
| `src/report_generator.py` | Exports processed CSVs, quarantine CSVs, KPI summary tables, and Markdown/optional reports to `data/` and `output/reports/`. |
| `src/utils.py` | Shared helpers: logging setup (`output/logs/`), `run_id` generation, timestamps, safe paths, JSON payload helpers, and assertions. |

### 4.2 Scripts (`scripts/`)

| Script | Single Responsibility |
|---|---|
| `scripts/generate_dataset.py` | Guarded placeholder for reproducible synthetic data generation. Disabled by default so existing `data/raw/` files are never overwritten. |
| `scripts/run_pipeline.py` | Convenience CLI wrapper that sets up imports and delegates execution cleanly to `src.main.main()`. |

### 4.3 Test Suite (`tests/`)

| Test Module | Planned Coverage |
|---|---|
| `tests/__init__.py` | Marks `tests` as a Python package for clean import resolution. |
| `tests/test_cleaning.py` | Standardization, `keep='first'` deduplication, derived column math, division-by-zero guards. |
| `tests/test_validation.py` | Menu master validation, all 8 sales + 5 feedback anomaly rules, multi-defect tagging, reconciliation invariants. |
| `tests/test_analysis.py` | Grain safety, best/slow mover rankings, category revenue share, anti-fan-out joins, `Fruit Bowl` zero-feedback edge case, recommendation rules. |
| `tests/test_database.py` | DDL constraints, `PRAGMA foreign_keys = ON`, idempotent double-runs, transaction rollback, and `pipeline_runs` logging. |

### 4.4 Root Configuration Files

| File | Purpose |
|---|---|
| `requirements.txt` | Preserved pinned Python dependencies for local virtual environment reproducibility. |
| `README.md` | High-level project summary, stack overview, directory map, and environment activation command. |
| `.gitignore` | Excludes `venv/`, caches, local SQLite DB files, and generated outputs while keeping `data/raw/`, code, docs, and `.gitkeep` tracked. |

---

## 5. Related Documents

- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Functional, non-functional, and DQ requirements.
- [solution_approach.md](file:///D:/Campus_Pulse/docs/solution_approach.md) — End-to-end technical design approach.
- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — Pipeline architecture, ER diagram, and data flow.
