# Campus Pulse – Smart Canteen & Student Experience Analytics

A fully local, offline Python Data Engineering and Analytics pipeline that transforms raw college canteen sales, menu master, and student feedback datasets into a validated SQLite warehouse, interactive-quality analytical charts, and executive HTML/PDF/CSV reports.

---

## 1. Problem Statement

College canteens face persistent operational challenges—**food wastage**, **food shortages (sell-outs)**, **long waiting times**, **poor menu planning**, and **lack of sales insights**—because raw operational data is fragmented, unvalidated, and never turned into structured analytical evidence. Campus Pulse solves this through a reproducible, tested, end-to-end local data pipeline.

---

## 2. Project Objectives

1. Analyse overall food sales and demand.
2. Identify best-selling and slow-moving food items.
3. Analyse daily and time-slot-wise demand (`Breakfast`, `Lunch`, `Evening`).
4. Calculate category-wise revenue (`Meals`, `Snacks`, `Beverages`).
5. Identify unsold food quantities and stockout-risk observations.
6. Analyse student ratings and waiting times (and their exploratory relationship).
7. Produce evidence-based operational recommendations for the canteen manager.

---

## 3. Pipeline Architecture

```mermaid
flowchart LR
    RAW["data/raw/ (Immutable CSV & JSON)"] --> ING["file_loader.py & data_profiler.py"]
    ING --> VAL["validation.py & cleaning.py"]
    VAL -->|"Valid rows"| PROC["data/processed/*.csv"]
    VAL -->|"Invalid / Duplicate"| REJ["data/rejected/*.csv"]
    PROC --> DB["database.py -> SQLite (campus_pulse.db)"]
    REJ --> DB
    DB --> ANA["analysis.py (Pandas + NumPy + SQL)"]
    ANA --> VIZ["visuals.py (Matplotlib PNG Charts)"]
    ANA --> RPT["report_generator.py (HTML / PDF / CSV)"]
    VIZ --> RPT
```

---

## 4. Technology Stack

- **Language:** Python `3.13.12` (recommended `3.11+` / `3.12+` for new setups)
- **Data Processing & Numerics:** `pandas`, `numpy`
- **Database:** Built-in `sqlite3` (`SQLite 3.50.4`, zero server required)
- **Visualizations:** `matplotlib` (`Agg` backend)
- **Reporting:** Standalone HTML (base64-embedded PNGs), `reportlab` (PDF), CSV (`openpyxl` also pre-installed for optional Excel exports)
- **Testing:** `pytest`
- **Standard Library:** `csv`, `json`, `datetime`, `pathlib`, `logging`, `re`, `hashlib`, `unittest`

---

## 5. Folder Structure

```text
Campus_Pulse/
├── data/
│   ├── raw/            # Immutable raw input files (sales.csv, feedback.csv, menu.json, README.txt)
│   ├── processed/      # Cleaned & standardized CSV outputs (cleaned_sales.csv, cleaned_feedback.csv)
│   └── rejected/       # Quarantined invalid rows & rejection_summary.csv
├── database/
│   ├── schema.sql      # Relational DDL with PK/FK/UNIQUE/CHECK constraints & indexes
│   └── campus_pulse.db # Local SQLite analytical database
├── src/
│   ├── __init__.py
│   ├── main.py             # End-to-end 10-step pipeline orchestrator
│   ├── config.py           # Portable pathlib-based paths & domain constants
│   ├── file_loader.py      # Read-only CSV/JSON loaders with schema checks
│   ├── data_profiler.py    # Non-destructive raw profiling & issue detection
│   ├── cleaning.py         # Whitespace/case standardization & pipeline execution
│   ├── validation.py       # DQ rules, deduplication (keep='first'), & quarantine
│   ├── database.py         # SQLite persistence, idempotency, & SQL verification
│   ├── analysis.py         # Pandas/NumPy KPIs & SQL cross-verification
│   ├── visuals.py          # 5 Matplotlib analytical PNG charts
│   ├── report_generator.py # Manager HTML, PDF, and CSV report builder
│   └── utils.py            # Logging, date/time/numeric parsers, JSON/path helpers
├── output/
│   ├── charts/         # Generated PNG visualizations (5 charts)
│   ├── reports/        # HTML, PDF, CSV, JSON analytical reports
│   └── logs/           # Execution logs (pipeline.log)
├── scripts/
│   ├── run_pipeline.py     # Single-command CLI pipeline runner
│   └── generate_dataset.py # Guarded placeholder (raw data preserved)
├── tests/
│   ├── test_cleaning.py
│   ├── test_validation.py
│   ├── test_analysis.py
│   └── test_database.py
├── docs/               # Phase 1–9 technical & business documentation
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 6. Installation Commands (Windows PowerShell)

```powershell
# Open project root
cd D:\Campus_Pulse

# Create virtual environment (fresh setup only; venv already exists here)
py -3.12 -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Upgrade pip and install pinned dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt
```

See [docs/environment_setup.md](file:///D:/Campus_Pulse/docs/environment_setup.md) for VS Code configuration and Windows troubleshooting.

---

## 7. Execution Commands (Single Command)

Run the **entire end-to-end pipeline** (ingest → profile → validate → clean → quarantine → SQLite load → analyze → charts → HTML/PDF/CSV reports → log) with one command:

```powershell
.\venv\Scripts\python.exe scripts/run_pipeline.py
```
*(Equivalently: `.\venv\Scripts\python.exe -m src.main`)*

Individual modules can also be run standalone:
```powershell
.\venv\Scripts\python.exe -m src.data_profiler
.\venv\Scripts\python.exe -m src.cleaning
.\venv\Scripts\python.exe -m src.database
.\venv\Scripts\python.exe -m src.analysis
.\venv\Scripts\python.exe -m src.visuals
.\venv\Scripts\python.exe -m src.report_generator
```

---

## 8. Dataset Information (`data/raw/` — Read-Only Synthetic Data)

| File | Raw Rows | Valid Rows | Rejected Rows | Notes |
|---|---:|---:|---:|---|
| `menu.json` | `15` | `15` | `0` | 3 categories (`Meals`: 6, `Snacks`: 5, `Beverages`: 4); 14 veg, 1 non-veg. |
| `sales.csv` | `152` | `144` | `8` | Unique `(order_date, time_slot, item)` grain (`2026-11-02` to `2026-11-13`). |
| `feedback.csv` | `53` | `48` | `5` | Covers `14/15` items (`Fruit Bowl` has `0` reviews); lacks `time_slot`/`transaction_id`. |

Original raw files are **never modified or overwritten**.

---

## 9. Database Information (`database/campus_pulse.db`)

- **Schema:** [database/schema.sql](file:///D:/Campus_Pulse/database/schema.sql)
- **Tables:** `menu` (`15`), `sales` (`144`), `feedback` (`48`), `rejected_records` (`13`), `pipeline_runs` (audit history)
- **Integrity:** `PRAGMA foreign_keys = ON`, `UNIQUE(order_date, time_slot, item_id)` anti-double-counting grain guard, `CHECK` constraints, parameterized SQL, SHA-256 idempotent quarantine hashing, atomic transactions.

---

## 10. Visual Insights (`output/charts/`)

### Top 5 Best-Selling Items
![Top 5 Best-Selling Food Items](output/charts/top_selling_items.png)

### Daily Revenue Trend
![Daily Canteen Revenue Trend](output/charts/daily_sales_trend.png)

### Category-Wise Revenue
![Category-Wise Revenue Contribution](output/charts/category_revenue.png)

### Prepared vs. Sold vs. Unsold Food Quantities
![Prepared vs Sold vs Unsold Quantities](output/charts/food_wastage.png)

### Waiting Time vs. Student Rating
![Waiting Time vs Student Rating](output/charts/waiting_time_rating.png)

---

## 11. Report & Output Locations

- **Executive HTML Report (offline, embedded charts):** [output/reports/campus_pulse_report.html](file:///D:/Campus_Pulse/output/reports/campus_pulse_report.html)
- **Executive PDF Report (6 pages, embedded charts):** [output/reports/campus_pulse_report.pdf](file:///D:/Campus_Pulse/output/reports/campus_pulse_report.pdf)
- **Analytical Summary CSV:** [output/reports/analysis_summary.csv](file:///D:/Campus_Pulse/output/reports/analysis_summary.csv)
- **Charts (`output/charts/`):** `top_selling_items.png`, `daily_sales_trend.png`, `category_revenue.png`, `food_wastage.png`, `waiting_time_rating.png`
- **Pipeline Execution Log:** `output/logs/pipeline.log`
- **Documentation (`docs/`):** requirements, architecture, feasibility, data dictionary, profiling, data quality, database design, analysis methodology, visualization guide, report docs.

---

## 12. Testing Instructions

Run the complete `pytest` test suite covering duplicate detection, invalid ratings, negative quantities, invalid dates, revenue & unsold calculations, SQLite insertion, constraints, repeated idempotent runs, missing input files, and report generation:

```powershell
.\venv\Scripts\python.exe -m pytest -v
```
