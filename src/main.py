"""End-to-end pipeline orchestrator for Campus Pulse (Phase 10).

Executes all 10 stages in strict sequence using modular components:
  1. Load raw CSV and JSON datasets (read-only; never modified)
  2. Profile raw datasets non-destructively
  3. Validate records and enforce DQ rules
  4. Clean and standardize valid records
  5. Save rejected records and rejection reasons to ``data/rejected/``
  6. Load validated and quarantined records into SQLite (idempotent)
  7. Execute business analysis & SQL cross-verification
  8. Generate Matplotlib PNG charts into ``output/charts/``
  9. Generate HTML, PDF, and CSV analytical reports into ``output/reports/``
 10. Record complete pipeline execution logs in ``output/logs/pipeline.log``

Run from project root:
    python -m src.main
    # or:
    python scripts/run_pipeline.py
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Any

from src import config
from src.analysis import run_analysis
from src.cleaning import clean_feedback_dataframe, clean_sales_dataframe
from src.data_profiler import run_profiling
from src.database import load_all_to_database, run_verification_queries
from src.file_loader import load_all_raw_datasets
from src.report_generator import generate_all_reports
from src.utils import ensure_dir, setup_logger
from src.validation import build_menu_lookup, build_rejection_summary
from src.visuals import (
    _apply_base_style,
    plot_category_revenue,
    plot_daily_sales_trend,
    plot_food_wastage,
    plot_top_selling_items,
    plot_waiting_time_rating,
)

PIPELINE_LOG_PATH: Path = config.LOGS_DIR / "pipeline.log"


def run_pipeline(
    db_path: Path | str | None = None,
    generate_reports: bool = True,
    generate_charts: bool = True,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Execute the complete Campus Pulse data engineering pipeline."""
    config.ensure_runtime_directories()
    logger = setup_logger("campus_pulse", log_file=PIPELINE_LOG_PATH)
    start_ts = time.perf_counter()

    logger.info("============================================================")
    logger.info("PIPELINE STARTED – Campus Pulse End-to-End Workflow")
    logger.info("============================================================")

    try:
        # 1. Load raw CSV and JSON files (read-only)
        logger.info("[Step 1/9] Loading raw datasets from %s", config.RAW_DATA_DIR)
        raw_datasets = load_all_raw_datasets()
        raw_sales = raw_datasets["sales"]
        raw_feedback = raw_datasets["feedback"]
        raw_menu = raw_datasets["menu"]
        logger.info(
            "Files loaded successfully | original counts: menu=%d, sales=%d, feedback=%d",
            len(raw_menu),
            len(raw_sales),
            len(raw_feedback),
        )

        # 2. Profile raw datasets (non-destructive)
        logger.info("[Step 2/9] Profiling raw datasets (non-destructive)")
        profiling_report = run_profiling(save_outputs=save_artifacts)
        logger.info(
            "Profiling completed | total detected field-level issues=%d",
            profiling_report["total_issues"],
        )

        # 3 & 4. Validate, clean, and standardize records
        logger.info("[Step 3-4/9] Validating and cleaning sales, feedback, and menu master")
        menu_lookup = build_menu_lookup(raw_menu)
        accepted_sales, rejected_sales = clean_sales_dataframe(raw_sales, menu_lookup)
        accepted_feedback, rejected_feedback = clean_feedback_dataframe(raw_feedback, menu_lookup)
        rejection_summary = build_rejection_summary(rejected_sales, rejected_feedback)
        logger.info(
            "Cleaning & validation completed | sales: accepted=%d, rejected=%d | "
            "feedback: accepted=%d, rejected=%d | menu: accepted=%d",
            len(accepted_sales),
            len(rejected_sales),
            len(accepted_feedback),
            len(rejected_feedback),
            len(menu_lookup),
        )

        # 5. Save processed & rejected records with rejection reasons
        if save_artifacts:
            logger.info("[Step 5/9] Saving processed and rejected datasets")
            ensure_dir(config.PROCESSED_DATA_DIR)
            ensure_dir(config.REJECTED_DATA_DIR)
            accepted_sales.to_csv(config.CLEANED_SALES_PATH, index=False, encoding="utf-8")
            accepted_feedback.to_csv(config.CLEANED_FEEDBACK_PATH, index=False, encoding="utf-8")
            rejected_sales.to_csv(config.REJECTED_SALES_PATH, index=False, encoding="utf-8")
            rejected_feedback.to_csv(config.REJECTED_FEEDBACK_PATH, index=False, encoding="utf-8")
            rejection_summary.to_csv(config.REJECTION_SUMMARY_PATH, index=False, encoding="utf-8")
            logger.info("Saved processed CSVs to %s and rejected CSVs to %s", config.PROCESSED_DATA_DIR, config.REJECTED_DATA_DIR)

        # 6. Load validated data into SQLite (idempotent, transactional)
        target_db = Path(db_path) if db_path is not None else config.DATABASE_PATH
        logger.info("[Step 6/9] Loading validated and rejected records into SQLite: %s", target_db)
        run_id = load_all_to_database(
            db_path=target_db,
            menu_df=raw_menu,
            cleaned_sales_df=accepted_sales,
            cleaned_feedback_df=accepted_feedback,
            rejected_sales_df=rejected_sales,
            rejected_feedback_df=rejected_feedback,
            notes="End-to-end pipeline run (src.main)",
        )
        db_verify = run_verification_queries(db_path=target_db)
        logger.info(
            "Database load verified (run_id=%s) | menu=%d, sales=%d, feedback=%d, "
            "rejected=%d, total_revenue=INR %.2f",
            run_id,
            db_verify["total_menu_items"],
            db_verify["total_sales_rows"],
            db_verify["total_feedback_rows"],
            db_verify["rejected_records_total"],
            db_verify["total_revenue_inr"],
        )

        # 7. Execute business analysis & SQL cross-verification
        logger.info("[Step 7/9] Executing business analysis and SQL cross-verification")
        analysis_out = run_analysis(db_path=target_db, save_outputs=save_artifacts)
        logger.info(
            "Analysis completed | SQL cross-verification passed=%s",
            analysis_out["summary"]["sql_verification"]["all_passed"],
        )

        # 8. Generate analytical charts
        charts: dict[str, Path] = {}
        if generate_charts:
            logger.info("[Step 8/9] Generating analytical charts in %s", config.CHARTS_DIR)
            _apply_base_style()
            from src.analysis import load_validated_tables

            tables = load_validated_tables(db_path=target_db)
            fb_summary = analysis_out["summary"]["G_student_feedback"]
            charts = {
                "top_selling_items": plot_top_selling_items(analysis_out["top5_df"]),
                "daily_sales_trend": plot_daily_sales_trend(analysis_out["daily_df"]),
                "category_revenue": plot_category_revenue(analysis_out["category_df"]),
                "food_wastage": plot_food_wastage(analysis_out["slot_df"]),
                "waiting_time_rating": plot_waiting_time_rating(
                    tables["feedback"],
                    pearson_r=fb_summary["wait_rating_pearson_r"],
                    spearman_rho=fb_summary["wait_rating_spearman_rho"],
                ),
            }
            logger.info("Chart generation completed | %d PNG charts saved", len(charts))

        # 9. Generate HTML, PDF, and CSV analytical reports
        reports: dict[str, Path] = {}
        if generate_reports:
            if not charts:
                raise RuntimeError("Cannot generate embedded reports without generated charts.")
            logger.info("[Step 9/9] Generating HTML, PDF, and CSV reports in %s", config.REPORTS_DIR)
            reports = generate_all_reports(
                db_path=target_db,
                analysis_out=analysis_out,
                charts=charts,
                save_analysis_outputs=False,
            )
            logger.info("Report generation completed | outputs=%s", list(reports.keys()))

        elapsed = time.perf_counter() - start_ts
        logger.info("PIPELINE COMPLETED SUCCESSFULLY in %.2f seconds (run_id=%s)", elapsed, run_id)

        return {
            "status": "SUCCESS",
            "run_id": run_id,
            "elapsed_seconds": round(elapsed, 2),
            "db_verification": db_verify,
            "analysis_summary": analysis_out["summary"],
            "charts": charts,
            "reports": reports,
        }

    except Exception as exc:
        elapsed = time.perf_counter() - start_ts
        logger.exception("PIPELINE FAILED after %.2f seconds: %s", elapsed, exc)
        raise


def main() -> int:
    """CLI entry point returning OS exit code (0 on success, 1 on failure)."""
    try:
        result = run_pipeline()
    except Exception as exc:
        print(f"\n[ERROR] Campus Pulse pipeline failed: {exc}", file=sys.stderr)
        print(f"See log for details: {PIPELINE_LOG_PATH}", file=sys.stderr)
        return 1

    dbv = result["db_verification"]
    ov = result["analysis_summary"]["A_overall_sales"]
    fw = result["analysis_summary"]["F_food_wastage"]
    fb = result["analysis_summary"]["G_student_feedback"]

    print("\n=== CAMPUS PULSE – END-TO-END PIPELINE COMPLETED ===")
    print(f"Status          : {result['status']} ({result['elapsed_seconds']}s)")
    print(f"Run ID          : {result['run_id']}")
    print(
        f"Database Counts : menu={dbv['total_menu_items']}, sales={dbv['total_sales_rows']}, "
        f"feedback={dbv['total_feedback_rows']}, rejected={dbv['rejected_records_total']}"
    )
    print(
        f"Key Metrics     : Revenue=INR {ov['total_revenue_inr']:,.2f} | "
        f"Sold={ov['total_quantity_sold']:,} | Unsold={fw['total_unsold_quantity']:,} "
        f"({fw['overall_waste_rate_pct']:.2f}%) | Avg Rating={fb['average_rating']:.2f}/5 | "
        f"Avg Wait={fb['average_wait_minutes']:.2f} min"
    )
    print(f"Charts Saved    : {len(result['charts'])} PNG files in {config.CHARTS_DIR}")
    print(f"Reports Saved   : HTML, PDF, CSV in {config.REPORTS_DIR}")
    print(f"Execution Log   : {PIPELINE_LOG_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
