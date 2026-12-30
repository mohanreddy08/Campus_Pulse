"""Centralized configuration for Campus Pulse.

Defines portable, project-relative filesystem paths using ``pathlib.Path`` so
no module needs hardcoded machine-specific paths (e.g., drive letters or user
directories), along with authoritative raw schema contracts and domain rules.
"""

from pathlib import Path

# Resolve project root dynamically: <PROJECT_ROOT>/src/config.py -> <PROJECT_ROOT>
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

# Data zones
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
REJECTED_DATA_DIR: Path = DATA_DIR / "rejected"

# Raw input file paths (read-only; never overwritten by the pipeline)
SALES_RAW_PATH: Path = RAW_DATA_DIR / "sales.csv"
FEEDBACK_RAW_PATH: Path = RAW_DATA_DIR / "feedback.csv"
MENU_RAW_PATH: Path = RAW_DATA_DIR / "menu.json"
RAW_README_PATH: Path = RAW_DATA_DIR / "README.txt"

# Local SQLite database location
DATABASE_DIR: Path = PROJECT_ROOT / "database"
DATABASE_PATH: Path = DATABASE_DIR / "campus_pulse.db"
SCHEMA_SQL_PATH: Path = DATABASE_DIR / "schema.sql"

# Output directories
OUTPUT_DIR: Path = PROJECT_ROOT / "output"
CHARTS_DIR: Path = OUTPUT_DIR / "charts"
REPORTS_DIR: Path = OUTPUT_DIR / "reports"
LOGS_DIR: Path = OUTPUT_DIR / "logs"

# Profiling report output paths
PROFILING_JSON_PATH: Path = REPORTS_DIR / "data_profiling_summary.json"
PROFILING_ISSUES_CSV_PATH: Path = REPORTS_DIR / "data_profiling_issues.csv"
PROFILING_REPORT_MD_PATH: Path = REPORTS_DIR / "data_profiling_report.md"

# Phase 5 cleaned & rejected output paths
CLEANED_SALES_PATH: Path = PROCESSED_DATA_DIR / "cleaned_sales.csv"
CLEANED_FEEDBACK_PATH: Path = PROCESSED_DATA_DIR / "cleaned_feedback.csv"
REJECTED_SALES_PATH: Path = REJECTED_DATA_DIR / "rejected_sales.csv"
REJECTED_FEEDBACK_PATH: Path = REJECTED_DATA_DIR / "rejected_feedback.csv"
REJECTION_SUMMARY_PATH: Path = REJECTED_DATA_DIR / "rejection_summary.csv"

# Phase 7 analytical output paths
ANALYSIS_SUMMARY_JSON_PATH: Path = REPORTS_DIR / "analysis_summary.json"
ITEM_ANALYSIS_CSV_PATH: Path = REPORTS_DIR / "item_analysis.csv"
TOP5_ITEMS_CSV_PATH: Path = REPORTS_DIR / "top5_best_selling.csv"
BOTTOM5_ITEMS_CSV_PATH: Path = REPORTS_DIR / "bottom5_slow_moving.csv"
TIME_SLOT_ANALYSIS_CSV_PATH: Path = REPORTS_DIR / "time_slot_analysis.csv"
DAILY_ANALYSIS_CSV_PATH: Path = REPORTS_DIR / "daily_analysis.csv"
CATEGORY_ANALYSIS_CSV_PATH: Path = REPORTS_DIR / "category_analysis.csv"
WASTAGE_ITEM_SLOT_CSV_PATH: Path = REPORTS_DIR / "wastage_item_slot.csv"
FEEDBACK_ITEM_CSV_PATH: Path = REPORTS_DIR / "feedback_item_analysis.csv"
FEEDBACK_WAIT_BUCKETS_CSV_PATH: Path = REPORTS_DIR / "feedback_wait_buckets.csv"

# Phase 8 chart output paths
CHART_TOP_SELLING_PATH: Path = CHARTS_DIR / "top_selling_items.png"
CHART_DAILY_TREND_PATH: Path = CHARTS_DIR / "daily_sales_trend.png"
CHART_CATEGORY_REVENUE_PATH: Path = CHARTS_DIR / "category_revenue.png"
CHART_FOOD_WASTAGE_PATH: Path = CHARTS_DIR / "food_wastage.png"
CHART_WAIT_RATING_PATH: Path = CHARTS_DIR / "waiting_time_rating.png"

# Phase 9 manager report output paths
REPORT_HTML_PATH: Path = REPORTS_DIR / "campus_pulse_report.html"
REPORT_PDF_PATH: Path = REPORTS_DIR / "campus_pulse_report.pdf"
REPORT_SUMMARY_CSV_PATH: Path = REPORTS_DIR / "analysis_summary.csv"

# Supporting project directories
DOCS_DIR: Path = PROJECT_ROOT / "docs"
SCRIPTS_DIR: Path = PROJECT_ROOT / "scripts"
TESTS_DIR: Path = PROJECT_ROOT / "tests"

# Authoritative raw schemas
EXPECTED_SALES_COLUMNS: tuple[str, ...] = (
    "transaction_id",
    "order_date",
    "order_time",
    "item",
    "category",
    "quantity",
    "unit_price",
    "sold_quantity",
    "prepared_quantity",
    "time_slot",
)

EXPECTED_FEEDBACK_COLUMNS: tuple[str, ...] = (
    "feedback_id",
    "order_date",
    "item",
    "rating",
    "wait_minutes",
    "comment",
)

EXPECTED_MENU_COLUMNS: tuple[str, ...] = (
    "item_id",
    "item",
    "category",
    "standard_price",
    "is_vegetarian",
)

# Domain rules & allowed values
ALLOWED_CATEGORIES: frozenset[str] = frozenset({"Meals", "Snacks", "Beverages"})
ALLOWED_TIME_SLOTS: frozenset[str] = frozenset({"Breakfast", "Lunch", "Evening"})
RATING_MIN: int = 1
RATING_MAX: int = 5
ISO_DATE_FORMAT: str = "%Y-%m-%d"
ISO_TIME_FORMAT: str = "%H:%M:%S"


def ensure_runtime_directories() -> None:
    """Create writable runtime directories if they do not already exist."""
    for directory in (
        PROCESSED_DATA_DIR,
        REJECTED_DATA_DIR,
        DATABASE_DIR,
        CHARTS_DIR,
        REPORTS_DIR,
        LOGS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


