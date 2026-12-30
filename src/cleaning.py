"""Data cleaning and standardization pipeline for Campus Pulse.

Performs non-destructive standardization on copies of the raw DataFrames,
applies validation/quarantine rules from ``src.validation``, verifies every
accepted record, and writes processed/rejected CSV outputs without modifying
``data/raw/`` or calculating business metrics.

Run directly from project root:
    python -m src.cleaning
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from src import config
from src.file_loader import load_all_raw_datasets
from src.utils import ensure_dir, normalize_whitespace, setup_logger
from src.validation import (
    build_menu_lookup,
    build_rejection_summary,
    validate_feedback,
    validate_sales,
    verify_accepted_feedback,
    verify_accepted_sales,
)

logger = logging.getLogger("campus_pulse.cleaning")


def standardize_text_columns(df: pd.DataFrame, columns: tuple[str, ...]) -> pd.DataFrame:
    """Return a copy of ``df`` with whitespace normalized on specified text columns."""
    cleaned = df.copy()
    for col in columns:
        if col in cleaned.columns:
            cleaned[col] = cleaned[col].apply(normalize_whitespace)
    return cleaned


def clean_sales_dataframe(
    raw_sales_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Standardize whitespace and validate ``sales`` records without mutating input."""
    standardized = standardize_text_columns(raw_sales_df, config.EXPECTED_SALES_COLUMNS)
    accepted_df, rejected_df = validate_sales(standardized, menu_lookup)
    verify_accepted_sales(accepted_df, menu_lookup)
    return accepted_df, rejected_df


def clean_feedback_dataframe(
    raw_feedback_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Standardize whitespace and validate ``feedback`` records without mutating input."""
    standardized = standardize_text_columns(raw_feedback_df, config.EXPECTED_FEEDBACK_COLUMNS)
    accepted_df, rejected_df = validate_feedback(standardized, menu_lookup)
    verify_accepted_feedback(accepted_df, menu_lookup)
    return accepted_df, rejected_df


def run_cleaning_pipeline(save_outputs: bool = True) -> dict[str, Any]:
    """Execute Phase 5 cleaning, validation, verification, and CSV exports."""
    datasets = load_all_raw_datasets()
    menu_lookup = build_menu_lookup(datasets["menu"])

    raw_sales = datasets["sales"]
    raw_feedback = datasets["feedback"]

    accepted_sales, rejected_sales = clean_sales_dataframe(raw_sales, menu_lookup)
    accepted_feedback, rejected_feedback = clean_feedback_dataframe(raw_feedback, menu_lookup)
    rejection_summary = build_rejection_summary(rejected_sales, rejected_feedback)

    if save_outputs:
        ensure_dir(config.PROCESSED_DATA_DIR)
        ensure_dir(config.REJECTED_DATA_DIR)

        accepted_sales.to_csv(config.CLEANED_SALES_PATH, index=False, encoding="utf-8")
        accepted_feedback.to_csv(config.CLEANED_FEEDBACK_PATH, index=False, encoding="utf-8")
        rejected_sales.to_csv(config.REJECTED_SALES_PATH, index=False, encoding="utf-8")
        rejected_feedback.to_csv(config.REJECTED_FEEDBACK_PATH, index=False, encoding="utf-8")
        rejection_summary.to_csv(config.REJECTION_SUMMARY_PATH, index=False, encoding="utf-8")

        logger.info("Saved cleaned datasets to %s", config.PROCESSED_DATA_DIR)
        logger.info("Saved rejected datasets and summary to %s", config.REJECTED_DATA_DIR)

    return {
        "counts": {
            "menu": {
                "original": int(len(datasets["menu"])),
                "accepted": int(len(menu_lookup)),
                "rejected": int(len(datasets["menu"]) - len(menu_lookup)),
            },
            "sales": {
                "original": int(len(raw_sales)),
                "accepted": int(len(accepted_sales)),
                "rejected": int(len(rejected_sales)),
            },
            "feedback": {
                "original": int(len(raw_feedback)),
                "accepted": int(len(accepted_feedback)),
                "rejected": int(len(rejected_feedback)),
            },
        },
        "accepted_sales": accepted_sales,
        "rejected_sales": rejected_sales,
        "accepted_feedback": accepted_feedback,
        "rejected_feedback": rejected_feedback,
        "rejection_summary": rejection_summary,
    }


def main() -> None:
    """CLI entry point for Phase 5 cleaning and validation."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase5_cleaning.log")
    result = run_cleaning_pipeline(save_outputs=True)

    print("\n=== CAMPUS PULSE – CLEANING & VALIDATION SUMMARY ===")
    for name, stats in result["counts"].items():
        pct = (stats["accepted"] / stats["original"] * 100.0) if stats["original"] else 0.0
        print(
            f"[{name.upper():8s}] original={stats['original']:3d} | "
            f"accepted={stats['accepted']:3d} ({pct:5.1f}%) | "
            f"rejected={stats['rejected']:2d}"
        )

    print("\n--- Rejected Sales Records ---")
    for _, row in result["rejected_sales"].iterrows():
        print(
            f"  line {row['source_line']:3d} | {row['transaction_id'] or 'BLANK_ID':10s} | "
            f"{row['rejection_reason']}"
        )

    print("\n--- Rejected Feedback Records ---")
    for _, row in result["rejected_feedback"].iterrows():
        print(
            f"  line {row['source_line']:3d} | {row['feedback_id'] or 'BLANK_ID':10s} | "
            f"{row['rejection_reason']}"
        )

    print("\nPost-validation verification: ALL accepted records satisfy documented rules.")
    print("Outputs written:")
    for path in (
        config.CLEANED_SALES_PATH,
        config.CLEANED_FEEDBACK_PATH,
        config.REJECTED_SALES_PATH,
        config.REJECTED_FEEDBACK_PATH,
        config.REJECTION_SUMMARY_PATH,
    ):
        print(f"  - {path}")


if __name__ == "__main__":
    main()
