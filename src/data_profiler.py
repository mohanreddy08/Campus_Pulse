"""Non-destructive raw data profiling module for Campus Pulse.

Inspects raw ``sales.csv``, ``feedback.csv``, and ``menu.json`` DataFrames
without cleaning, dropping, or mutating any source record. Exports:
- ``output/reports/data_profiling_summary.json``
- ``output/reports/data_profiling_issues.csv``
- ``output/reports/data_profiling_report.md``

Run directly from project root:
    python -m src.data_profiler
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from src import config
from src.file_loader import load_all_raw_datasets
from src.utils import (
    get_utc_timestamp_iso,
    is_blank_value,
    is_valid_iso_date,
    is_valid_time_hms,
    parse_float_safe,
    parse_int_strict,
    save_json,
    setup_logger,
    write_text,
)

logger = logging.getLogger("campus_pulse.data_profiler")


def _describe_numeric_values(values: list[float]) -> dict[str, Any]:
    """Compute descriptive statistics for valid numeric values without mutating raw data."""
    if not values:
        return {"valid_count": 0}
    arr = np.asarray(values, dtype=float)
    return {
        "valid_count": int(arr.size),
        "min": round(float(np.min(arr)), 2),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "median": round(float(np.median(arr)), 2),
        "mean": round(float(np.mean(arr)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
        "max": round(float(np.max(arr)), 2),
        "std": round(float(np.std(arr, ddof=1)), 2) if arr.size > 1 else 0.0,
    }


def _missing_counts(df: pd.DataFrame) -> dict[str, int]:
    """Count missing/null or whitespace-only entries per column."""
    return {col: int(df[col].apply(is_blank_value).sum()) for col in df.columns}


def _find_duplicate_ids(df: pd.DataFrame, id_column: str) -> dict[str, Any]:
    """Identify duplicate non-blank values in ``id_column`` without removing rows."""
    trimmed = df[id_column].apply(lambda v: "" if is_blank_value(v) else str(v).strip())
    non_blank = trimmed[trimmed != ""]
    dup_mask = non_blank.duplicated(keep=False)
    dup_values = sorted(non_blank[dup_mask].unique().tolist())
    extra_rows_mask = non_blank.duplicated(keep="first")
    return {
        "id_column": id_column,
        "unique_non_blank_count": int(non_blank.nunique()),
        "duplicate_id_values": dup_values,
        "duplicate_extra_row_count": int(extra_rows_mask.sum()),
        "duplicate_row_indices": [int(i) for i in extra_rows_mask[extra_rows_mask].index.tolist()],
    }


def _add_issue(
    issues: list[dict[str, Any]],
    dataset: str,
    row_index: int,
    record_id: str,
    field: str,
    issue_type: str,
    raw_value: Any,
    detail: str,
) -> None:
    """Append one structured data-quality issue entry (non-destructive)."""
    issues.append(
        {
            "dataset": dataset,
            "row_index": int(row_index),
            "source_line_approx": int(row_index) + 2,  # +1 header, +1 for 1-based line
            "record_id": record_id,
            "field": field,
            "issue_type": issue_type,
            "raw_value": "" if raw_value is None else str(raw_value),
            "detail": detail,
        }
    )


def profile_menu(menu_df: pd.DataFrame) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Profile raw ``menu.json`` master records."""
    issues: list[dict[str, Any]] = []
    missing = _missing_counts(menu_df)
    dup_ids = _find_duplicate_ids(menu_df, "item_id")
    dup_items = _find_duplicate_ids(menu_df, "item")

    categories = sorted(
        {str(v).strip() for v in menu_df["category"].tolist() if not is_blank_value(v)}
    )
    veg_counts = {
        str(k): int(v) for k, v in menu_df["is_vegetarian"].value_counts(dropna=False).items()
    }
    category_counts = {
        str(k).strip(): int(v)
        for k, v in menu_df["category"].value_counts(dropna=False).items()
    }

    valid_prices: list[float] = []
    for idx, row in menu_df.iterrows():
        rec_id = str(row["item_id"]).strip()
        item_name = "" if is_blank_value(row["item"]) else str(row["item"]).strip()
        cat = "" if is_blank_value(row["category"]) else str(row["category"]).strip()
        price = parse_float_safe(row["standard_price"])
        is_veg = row["is_vegetarian"]

        if item_name == "":
            _add_issue(issues, "menu", idx, rec_id, "item", "MISSING_ITEM", row["item"], "Blank item name")
        if cat not in config.ALLOWED_CATEGORIES:
            _add_issue(
                issues, "menu", idx, rec_id, "category", "INVALID_CATEGORY", row["category"],
                f"Expected one of {sorted(config.ALLOWED_CATEGORIES)}"
            )
        if price is None:
            _add_issue(
                issues, "menu", idx, rec_id, "standard_price", "INVALID_NUMERIC",
                row["standard_price"], "Missing or non-numeric standard_price"
            )
        elif price <= 0:
            _add_issue(
                issues, "menu", idx, rec_id, "standard_price", "NON_POSITIVE_PRICE",
                row["standard_price"], "standard_price must be > 0"
            )
        else:
            valid_prices.append(price)

        if not isinstance(is_veg, bool):
            _add_issue(
                issues, "menu", idx, rec_id, "is_vegetarian", "INVALID_BOOLEAN",
                is_veg, "is_vegetarian must be a boolean"
            )

    summary = {
        "dataset": "menu",
        "row_count": int(len(menu_df)),
        "column_count": int(len(menu_df.columns)),
        "columns": list(menu_df.columns),
        "raw_dtypes": {col: str(dtype) for col, dtype in menu_df.dtypes.items()},
        "missing_values": missing,
        "duplicate_ids": dup_ids,
        "duplicate_items": dup_items,
        "unique_categories": categories,
        "category_counts": category_counts,
        "vegetarian_counts": veg_counts,
        "descriptive_stats": {
            "standard_price": _describe_numeric_values(valid_prices),
        },
        "issue_count": len(issues),
    }
    return summary, issues


def profile_sales(
    sales_df: pd.DataFrame, menu_df: pd.DataFrame
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Profile raw ``sales.csv`` without removing or altering any row."""
    issues: list[dict[str, Any]] = []
    missing = _missing_counts(sales_df)
    dup_ids = _find_duplicate_ids(sales_df, "transaction_id")
    dup_id_indices = set(dup_ids["duplicate_row_indices"])

    menu_map = {
        str(row["item"]).strip(): str(row["category"]).strip()
        for _, row in menu_df.iterrows()
        if not is_blank_value(row["item"])
    }
    menu_items = set(menu_map.keys())

    unique_categories = sorted(
        {str(v).strip() for v in sales_df["category"].tolist() if not is_blank_value(v)}
    )
    unexpected_categories = sorted(set(unique_categories) - config.ALLOWED_CATEGORIES)
    unique_time_slots = sorted(
        {str(v).strip() for v in sales_df["time_slot"].tolist() if not is_blank_value(v)}
    )
    unexpected_time_slots = sorted(set(unique_time_slots) - config.ALLOWED_TIME_SLOTS)

    invalid_dates: list[dict[str, Any]] = []
    invalid_times: list[dict[str, Any]] = []
    valid_dates: list[str] = []
    numeric_cols = ("quantity", "unit_price", "sold_quantity", "prepared_quantity")
    valid_numerics: dict[str, list[float]] = {c: [] for c in numeric_cols}
    invalid_numerics: dict[str, int] = {c: 0 for c in numeric_cols}
    sold_gt_prepared = 0
    qty_ne_sold = 0
    sellout_eq_count = 0
    unsold_lt_count = 0
    seen_items: set[str] = set()
    natural_keys_seen: dict[tuple[str, str, str], int] = {}

    for idx, row in sales_df.iterrows():
        rec_id = "" if is_blank_value(row["transaction_id"]) else str(row["transaction_id"]).strip()
        if rec_id == "":
            _add_issue(issues, "sales", idx, "", "transaction_id", "MISSING_ID", row["transaction_id"], "Blank transaction_id")
        elif idx in dup_id_indices:
            _add_issue(
                issues, "sales", idx, rec_id, "transaction_id", "DUPLICATE_ID",
                row["transaction_id"], f"Duplicate transaction_id '{rec_id}'"
            )

        # Date & time checks
        raw_date = row["order_date"]
        date_ok = is_valid_iso_date(raw_date)
        if not date_ok:
            invalid_dates.append({"row_index": int(idx), "record_id": rec_id, "raw_value": str(raw_date)})
            _add_issue(
                issues, "sales", idx, rec_id, "order_date", "INVALID_DATE",
                raw_date, "Invalid date (expected strict YYYY-MM-DD)"
            )
        else:
            valid_dates.append(str(raw_date).strip())

        raw_time = row["order_time"]
        if not is_valid_time_hms(raw_time):
            invalid_times.append({"row_index": int(idx), "record_id": rec_id, "raw_value": str(raw_time)})
            _add_issue(
                issues, "sales", idx, rec_id, "order_time", "INVALID_TIME",
                raw_time, "Invalid time (expected strict HH:MM:SS)"
            )

        # Item & category checks
        item_name = "" if is_blank_value(row["item"]) else str(row["item"]).strip()
        cat_name = "" if is_blank_value(row["category"]) else str(row["category"]).strip()
        slot_name = "" if is_blank_value(row["time_slot"]) else str(row["time_slot"]).strip()

        if item_name == "":
            _add_issue(issues, "sales", idx, rec_id, "item", "MISSING_ITEM", row["item"], "Blank item name")
        elif item_name not in menu_items:
            _add_issue(
                issues, "sales", idx, rec_id, "item", "UNKNOWN_MENU_ITEM",
                row["item"], f"Item '{item_name}' not found in menu.json"
            )
        else:
            seen_items.add(item_name)
            if cat_name in config.ALLOWED_CATEGORIES and menu_map[item_name] != cat_name:
                _add_issue(
                    issues, "sales", idx, rec_id, "category", "CATEGORY_MISMATCH",
                    row["category"], f"Category '{cat_name}' != menu category '{menu_map[item_name]}'"
                )

        if cat_name not in config.ALLOWED_CATEGORIES:
            _add_issue(
                issues, "sales", idx, rec_id, "category", "INVALID_CATEGORY",
                row["category"], f"Allowed: {sorted(config.ALLOWED_CATEGORIES)}"
            )
        if slot_name not in config.ALLOWED_TIME_SLOTS:
            _add_issue(
                issues, "sales", idx, rec_id, "time_slot", "INVALID_TIME_SLOT",
                row["time_slot"], f"Allowed: {sorted(config.ALLOWED_TIME_SLOTS)}"
            )

        # Numeric checks
        parsed_nums: dict[str, float | None] = {}
        for col in numeric_cols:
            raw_val = row[col]
            val = parse_float_safe(raw_val)
            parsed_nums[col] = val
            if val is None:
                invalid_numerics[col] += 1
                issue_type = "MISSING_NUMERIC" if is_blank_value(raw_val) else "NON_NUMERIC"
                _add_issue(
                    issues, "sales", idx, rec_id, col, issue_type,
                    raw_val, f"{col} is missing or non-numeric"
                )
            elif val < 0:
                invalid_numerics[col] += 1
                _add_issue(
                    issues, "sales", idx, rec_id, col, "NEGATIVE_VALUE",
                    raw_val, f"{col} must be non-negative"
                )
            else:
                if idx not in dup_id_indices:
                    valid_numerics[col].append(val)

        qty = parsed_nums["quantity"]
        sold = parsed_nums["sold_quantity"]
        prep = parsed_nums["prepared_quantity"]

        if sold is not None and prep is not None and sold >= 0 and prep >= 0:
            if sold > prep:
                sold_gt_prepared += 1
                _add_issue(
                    issues, "sales", idx, rec_id, "sold_quantity", "SOLD_EXCEEDS_PREPARED",
                    f"sold={row['sold_quantity']}, prepared={row['prepared_quantity']}",
                    "sold_quantity cannot exceed prepared_quantity"
                )
            elif idx not in dup_id_indices and sold == prep:
                sellout_eq_count += 1
            elif idx not in dup_id_indices and sold < prep:
                unsold_lt_count += 1

        if qty is not None and sold is not None and qty != sold:
            qty_ne_sold += 1
            _add_issue(
                issues, "sales", idx, rec_id, "quantity", "QTY_SOLD_MISMATCH",
                f"qty={row['quantity']}, sold={row['sold_quantity']}",
                "quantity differs from sold_quantity"
            )

        # Natural key uniqueness diagnostic (excluding already flagged duplicate IDs)
        if date_ok and item_name and slot_name in config.ALLOWED_TIME_SLOTS and idx not in dup_id_indices:
            nat_key = (str(raw_date).strip(), slot_name, item_name)
            if nat_key in natural_keys_seen:
                _add_issue(
                    issues, "sales", idx, rec_id, "(order_date,time_slot,item)",
                    "DUPLICATE_NATURAL_KEY", str(nat_key),
                    f"Matches earlier row_index={natural_keys_seen[nat_key]}"
                )
            else:
                natural_keys_seen[nat_key] = int(idx)

    # Line-level row validity summary (non-destructive count only)
    bad_row_indices = {item["row_index"] for item in issues if item["dataset"] == "sales"}
    valid_date_range = (
        {"min": min(valid_dates), "max": max(valid_dates), "unique_days": len(set(valid_dates))}
        if valid_dates else {}
    )
    menu_items_missing_sales = sorted(menu_items - seen_items)

    summary = {
        "dataset": "sales",
        "row_count": int(len(sales_df)),
        "column_count": int(len(sales_df.columns)),
        "columns": list(sales_df.columns),
        "raw_dtypes": {col: str(dtype) for col, dtype in sales_df.dtypes.items()},
        "missing_values": missing,
        "duplicate_ids": dup_ids,
        "unique_categories": unique_categories,
        "unexpected_categories": unexpected_categories,
        "unique_time_slots": unique_time_slots,
        "unexpected_time_slots": unexpected_time_slots,
        "valid_date_range": valid_date_range,
        "invalid_dates": invalid_dates,
        "invalid_times": invalid_times,
        "invalid_numeric_counts": invalid_numerics,
        "sold_exceeds_prepared_count": sold_gt_prepared,
        "quantity_sold_mismatch_count": qty_ne_sold,
        "sellout_eq_prepared_non_dup_count": sellout_eq_count,
        "leftover_lt_prepared_non_dup_count": unsold_lt_count,
        "menu_items_with_no_sales": menu_items_missing_sales,
        "flagged_row_count": len(bad_row_indices),
        "clean_candidate_row_count": int(len(sales_df) - len(bad_row_indices)),
        "issue_count": len(issues),
        "descriptive_stats": {
            col: _describe_numeric_values(vals) for col, vals in valid_numerics.items()
        },
    }
    return summary, issues


def profile_feedback(
    feedback_df: pd.DataFrame, menu_df: pd.DataFrame
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Profile raw ``feedback.csv`` without removing or altering any row."""
    issues: list[dict[str, Any]] = []
    missing = _missing_counts(feedback_df)
    dup_ids = _find_duplicate_ids(feedback_df, "feedback_id")
    dup_id_indices = set(dup_ids["duplicate_row_indices"])

    menu_items = {
        str(row["item"]).strip()
        for _, row in menu_df.iterrows()
        if not is_blank_value(row["item"])
    }

    invalid_dates: list[dict[str, Any]] = []
    valid_dates: list[str] = []
    valid_ratings: list[float] = []
    valid_waits: list[float] = []
    invalid_numeric_counts = {"rating": 0, "wait_minutes": 0}
    seen_items: set[str] = set()

    for idx, row in feedback_df.iterrows():
        rec_id = "" if is_blank_value(row["feedback_id"]) else str(row["feedback_id"]).strip()
        if rec_id == "":
            _add_issue(issues, "feedback", idx, "", "feedback_id", "MISSING_ID", row["feedback_id"], "Blank feedback_id")
        elif idx in dup_id_indices:
            _add_issue(
                issues, "feedback", idx, rec_id, "feedback_id", "DUPLICATE_ID",
                row["feedback_id"], f"Duplicate feedback_id '{rec_id}'"
            )

        raw_date = row["order_date"]
        if not is_valid_iso_date(raw_date):
            invalid_dates.append({"row_index": int(idx), "record_id": rec_id, "raw_value": str(raw_date)})
            _add_issue(
                issues, "feedback", idx, rec_id, "order_date", "INVALID_DATE",
                raw_date, "Invalid date (expected strict YYYY-MM-DD)"
            )
        else:
            valid_dates.append(str(raw_date).strip())

        item_name = "" if is_blank_value(row["item"]) else str(row["item"]).strip()
        if item_name == "":
            _add_issue(issues, "feedback", idx, rec_id, "item", "MISSING_ITEM", row["item"], "Blank item name")
        elif item_name not in menu_items:
            _add_issue(
                issues, "feedback", idx, rec_id, "item", "UNKNOWN_MENU_ITEM",
                row["item"], f"Item '{item_name}' not found in menu.json"
            )
        else:
            seen_items.add(item_name)

        rating_val = parse_int_strict(row["rating"])
        if rating_val is None:
            invalid_numeric_counts["rating"] += 1
            _add_issue(
                issues, "feedback", idx, rec_id, "rating", "INVALID_RATING_TYPE",
                row["rating"], "rating must be an integer between 1 and 5"
            )
        elif not (config.RATING_MIN <= rating_val <= config.RATING_MAX):
            invalid_numeric_counts["rating"] += 1
            _add_issue(
                issues, "feedback", idx, rec_id, "rating", "RATING_OUT_OF_RANGE",
                row["rating"], f"rating must be between {config.RATING_MIN} and {config.RATING_MAX}"
            )
        elif idx not in dup_id_indices:
            valid_ratings.append(float(rating_val))

        wait_val = parse_float_safe(row["wait_minutes"])
        if wait_val is None:
            invalid_numeric_counts["wait_minutes"] += 1
            _add_issue(
                issues, "feedback", idx, rec_id, "wait_minutes", "INVALID_NUMERIC",
                row["wait_minutes"], "wait_minutes is missing or non-numeric"
            )
        elif wait_val < 0:
            invalid_numeric_counts["wait_minutes"] += 1
            _add_issue(
                issues, "feedback", idx, rec_id, "wait_minutes", "NEGATIVE_VALUE",
                row["wait_minutes"], "wait_minutes must be non-negative"
            )
        elif idx not in dup_id_indices:
            valid_waits.append(wait_val)

    bad_row_indices = {item["row_index"] for item in issues if item["dataset"] == "feedback"}
    valid_date_range = (
        {"min": min(valid_dates), "max": max(valid_dates), "unique_days": len(set(valid_dates))}
        if valid_dates else {}
    )
    comment_counts = {
        str(k).strip(): int(v)
        for k, v in feedback_df["comment"].value_counts(dropna=False).items()
    }
    menu_items_missing_feedback = sorted(menu_items - seen_items)

    summary = {
        "dataset": "feedback",
        "row_count": int(len(feedback_df)),
        "column_count": int(len(feedback_df.columns)),
        "columns": list(feedback_df.columns),
        "raw_dtypes": {col: str(dtype) for col, dtype in feedback_df.dtypes.items()},
        "missing_values": missing,
        "duplicate_ids": dup_ids,
        "valid_date_range": valid_date_range,
        "invalid_dates": invalid_dates,
        "invalid_numeric_counts": invalid_numeric_counts,
        "menu_items_with_no_feedback": menu_items_missing_feedback,
        "comment_value_counts": comment_counts,
        "flagged_row_count": len(bad_row_indices),
        "clean_candidate_row_count": int(len(feedback_df) - len(bad_row_indices)),
        "issue_count": len(issues),
        "descriptive_stats": {
            "rating": _describe_numeric_values(valid_ratings),
            "wait_minutes": _describe_numeric_values(valid_waits),
        },
    }
    return summary, issues


def _render_markdown_report(report: dict[str, Any]) -> str:
    """Format the profiling report as readable Markdown."""
    menu_s = report["datasets"]["menu"]
    sales_s = report["datasets"]["sales"]
    fb_s = report["datasets"]["feedback"]
    issues = report["issues"]

    lines = [
        "# Campus Pulse – Raw Data Profiling Report",
        "",
        f"**Generated (UTC):** `{report['profiled_at_utc']}`  ",
        "**Mode:** Non-destructive raw inspection (no records modified or removed)",
        "",
        "## 1. Dataset Overview",
        "",
        "| Dataset | Rows | Columns | Duplicate Extra Rows | Flagged Rows | Clean Candidate Rows | Total Issues |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| `menu.json` | {menu_s['row_count']} | {menu_s['column_count']} | {menu_s['duplicate_ids']['duplicate_extra_row_count']} | 0 | {menu_s['row_count']} | {menu_s['issue_count']} |",
        f"| `sales.csv` | {sales_s['row_count']} | {sales_s['column_count']} | {sales_s['duplicate_ids']['duplicate_extra_row_count']} | {sales_s['flagged_row_count']} | {sales_s['clean_candidate_row_count']} | {sales_s['issue_count']} |",
        f"| `feedback.csv` | {fb_s['row_count']} | {fb_s['column_count']} | {fb_s['duplicate_ids']['duplicate_extra_row_count']} | {fb_s['flagged_row_count']} | {fb_s['clean_candidate_row_count']} | {fb_s['issue_count']} |",
        "",
        "## 2. Categorical & Coverage Checks",
        "",
        f"- **Menu categories:** `{menu_s['unique_categories']}` ({menu_s['category_counts']})",
        f"- **Sales unique categories:** `{sales_s['unique_categories']}` (unexpected: `{sales_s['unexpected_categories']}`)",
        f"- **Sales unique time slots:** `{sales_s['unique_time_slots']}` (unexpected: `{sales_s['unexpected_time_slots']}`)",
        f"- **Sales valid date range:** `{sales_s['valid_date_range']}`",
        f"- **Feedback valid date range:** `{fb_s['valid_date_range']}`",
        f"- **Menu items with no sales:** `{sales_s['menu_items_with_no_sales']}`",
        f"- **Menu items with no feedback:** `{fb_s['menu_items_with_no_feedback']}`",
        f"- **Sales sell-out observations (`sold == prepared`, raw non-dup):** `{sales_s['sellout_eq_prepared_non_dup_count']}`",
        f"- **Sales leftover observations (`sold < prepared`, raw non-dup):** `{sales_s['leftover_lt_prepared_non_dup_count']}`",
        "",
        "## 3. Descriptive Statistics (Field-Level Valid Values, Excluding Duplicate IDs)",
        "",
        "| Dataset | Field | Valid Count | Min | P25 | Median | Mean | P75 | P90 | Max | Std |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for ds_name, ds in (("menu", menu_s), ("sales", sales_s), ("feedback", fb_s)):
        for field, st in ds["descriptive_stats"].items():
            if st.get("valid_count", 0) > 0:
                lines.append(
                    f"| `{ds_name}` | `{field}` | {st['valid_count']} | {st['min']} | {st['p25']} | "
                    f"{st['median']} | {st['mean']} | {st['p75']} | {st['p90']} | {st['max']} | {st['std']} |"
                )

    lines.extend([
        "",
        "## 4. Detected Data-Quality Issues",
        "",
        "| Dataset | Line | Record ID | Field | Issue Type | Raw Value | Detail |",
        "|---|---:|---|---|---|---|---|",
    ])

    for item in issues:
        lines.append(
            f"| `{item['dataset']}` | {item['source_line_approx']} | `{item['record_id']}` | "
            f"`{item['field']}` | `{item['issue_type']}` | `{item['raw_value']}` | {item['detail']} |"
        )

    lines.append("")
    return "\n".join(lines)


def run_profiling(save_outputs: bool = True) -> dict[str, Any]:
    """Load all raw datasets, profile non-destructively, and optionally save reports."""
    datasets = load_all_raw_datasets()
    menu_summary, menu_issues = profile_menu(datasets["menu"])
    sales_summary, sales_issues = profile_sales(datasets["sales"], datasets["menu"])
    fb_summary, fb_issues = profile_feedback(datasets["feedback"], datasets["menu"])

    all_issues = menu_issues + sales_issues + fb_issues
    report = {
        "profiled_at_utc": get_utc_timestamp_iso(),
        "mode": "non_destructive_raw_profiling",
        "datasets": {
            "menu": menu_summary,
            "sales": sales_summary,
            "feedback": fb_summary,
        },
        "total_issues": len(all_issues),
        "issues": all_issues,
    }

    if save_outputs:
        save_json(report, config.PROFILING_JSON_PATH)
        issues_df = pd.DataFrame(
            all_issues,
            columns=[
                "dataset",
                "row_index",
                "source_line_approx",
                "record_id",
                "field",
                "issue_type",
                "raw_value",
                "detail",
            ],
        )
        config.PROFILING_ISSUES_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
        issues_df.to_csv(config.PROFILING_ISSUES_CSV_PATH, index=False, encoding="utf-8")
        write_text(_render_markdown_report(report), config.PROFILING_REPORT_MD_PATH)
        logger.info(
            "Saved profiling outputs to %s",
            config.REPORTS_DIR,
        )

    return report


def main() -> None:
    """CLI entry point for non-destructive raw dataset profiling."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase4_profiling.log")
    report = run_profiling(save_outputs=True)

    print("\n=== CAMPUS PULSE – RAW DATA PROFILING SUMMARY ===")
    for name, summary in report["datasets"].items():
        print(
            f"\n[{name.upper()}] rows={summary['row_count']}, cols={summary['column_count']}, "
            f"columns={summary['columns']}"
        )
        print(f"  raw_dtypes      : {summary['raw_dtypes']}")
        print(f"  missing_values  : {summary['missing_values']}")
        print(f"  duplicate_ids   : {summary['duplicate_ids']}")
        if "unique_categories" in summary:
            print(f"  unique_cats     : {summary['unique_categories']}")
        if "unique_time_slots" in summary:
            print(f"  unique_slots    : {summary['unique_time_slots']}")
        print(f"  issue_count     : {summary['issue_count']}")

    print(f"\nTotal detected issues: {report['total_issues']}")
    for issue in report["issues"]:
        print(
            f"  - [{issue['dataset']}] line {issue['source_line_approx']} "
            f"({issue['record_id'] or 'BLANK_ID'}) {issue['field']}: "
            f"{issue['issue_type']} | raw={issue['raw_value']!r} ({issue['detail']})"
        )
    print("\nSaved reports:")
    print(f"  - {config.PROFILING_JSON_PATH}")
    print(f"  - {config.PROFILING_ISSUES_CSV_PATH}")
    print(f"  - {config.PROFILING_REPORT_MD_PATH}")


if __name__ == "__main__":
    main()
