"""Data quality validation and quarantine module for Campus Pulse.

Enforces menu master integrity and row-level domain rules for ``sales.csv`` and
``feedback.csv``, separating accepted records from rejected records with clear,
human-readable rejection reasons. Never silently deletes invalid records and
does not compute business metrics.
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from src import config
from src.utils import (
    assert_reconciliation,
    is_blank_value,
    normalize_whitespace,
    parse_float_safe,
    parse_int_strict,
    parse_strict_iso_date,
    parse_strict_time_hms,
)

logger = logging.getLogger("campus_pulse.validation")


def build_menu_lookup(menu_df: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Validate ``menu.json`` master data and return a case-insensitive item lookup."""
    missing_cols = [col for col in config.EXPECTED_MENU_COLUMNS if col not in menu_df.columns]
    if missing_cols:
        raise ValueError(f"Menu master is missing required columns: {missing_cols}")

    if menu_df.empty:
        raise ValueError("Menu master dataset is empty.")

    lookup: dict[str, dict[str, Any]] = {}
    seen_ids: set[int] = set()
    category_lookup = {cat.lower(): cat for cat in config.ALLOWED_CATEGORIES}

    for idx, row in menu_df.iterrows():
        item_id = parse_int_strict(row["item_id"])
        item_name = normalize_whitespace(row["item"])
        raw_cat = normalize_whitespace(row["category"])
        canonical_cat = category_lookup.get(raw_cat.lower())
        price = parse_float_safe(row["standard_price"])
        is_veg = row["is_vegetarian"]

        errors: list[str] = []
        if item_id is None or item_id <= 0:
            errors.append(f"invalid item_id={row['item_id']!r}")
        elif item_id in seen_ids:
            errors.append(f"duplicate item_id={item_id}")

        if not item_name:
            errors.append("blank item name")
        elif item_name.lower() in lookup:
            errors.append(f"duplicate item name={item_name!r}")

        if canonical_cat is None:
            errors.append(f"invalid category={raw_cat!r}")

        if price is None or price <= 0:
            errors.append(f"invalid standard_price={row['standard_price']!r}")

        if not isinstance(is_veg, bool):
            errors.append(f"invalid is_vegetarian={is_veg!r}")

        if errors:
            raise ValueError(f"Invalid menu master row at index {idx}: {'; '.join(errors)}")

        assert item_id is not None and canonical_cat is not None and price is not None
        seen_ids.add(item_id)
        lookup[item_name.lower()] = {
            "item_id": item_id,
            "item": item_name,
            "category": canonical_cat,
            "standard_price": price,
            "is_vegetarian": is_veg,
        }

    return lookup


def validate_sales(
    sales_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate standardized sales records and split into accepted and rejected DataFrames.

    Note: Does NOT compute business metrics (revenue, unsold quantity, etc.).
    """
    accepted_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    seen_txn_ids: set[str] = set()
    seen_natural_keys: set[tuple[str, str, str]] = set()
    category_lookup = {cat.lower(): cat for cat in config.ALLOWED_CATEGORIES}
    slot_lookup = {slot.lower(): slot for slot in config.ALLOWED_TIME_SLOTS}

    for idx, row in sales_df.iterrows():
        reasons: list[str] = []

        txn_id = normalize_whitespace(row["transaction_id"])
        raw_date = normalize_whitespace(row["order_date"])
        raw_time = normalize_whitespace(row["order_time"])
        raw_item = normalize_whitespace(row["item"])
        raw_category = normalize_whitespace(row["category"])
        raw_slot = normalize_whitespace(row["time_slot"])

        # 1. Transaction ID must be present and unique (keep='first')
        is_duplicate_id = False
        if not txn_id:
            reasons.append("Missing transaction_id")
        elif txn_id in seen_txn_ids:
            is_duplicate_id = True
            reasons.append(f"Duplicate transaction_id '{txn_id}'")

        # 2. Item name must not be blank and must exist in menu master
        menu_entry = menu_lookup.get(raw_item.lower()) if raw_item else None
        canonical_item = ""
        if not raw_item:
            reasons.append("Blank item name")
        elif menu_entry is None:
            reasons.append(f"Unknown item '{raw_item}' not found in menu master")
        else:
            canonical_item = menu_entry["item"]

        # 3. Date (and time) must be valid
        parsed_date = parse_strict_iso_date(raw_date)
        date_str = ""
        if parsed_date is None:
            reasons.append(f"Invalid order_date '{raw_date}' (expected YYYY-MM-DD)")
        else:
            date_str = parsed_date.strftime(config.ISO_DATE_FORMAT)

        parsed_time = parse_strict_time_hms(raw_time)
        time_str = ""
        if parsed_time is None:
            reasons.append(f"Invalid order_time '{raw_time}' (expected HH:MM:SS)")
        else:
            time_str = parsed_time.strftime(config.ISO_TIME_FORMAT)

        # 4. Quantities must be valid non-negative integers
        qty = parse_int_strict(row["quantity"])
        if qty is None:
            reasons.append(f"Invalid or missing quantity '{row['quantity']}'")
        elif qty < 0:
            reasons.append(f"Negative quantity ({qty})")

        sold_qty = parse_int_strict(row["sold_quantity"])
        if sold_qty is None:
            reasons.append(f"Invalid or missing sold_quantity '{row['sold_quantity']}'")
        elif sold_qty < 0:
            reasons.append(f"Negative sold_quantity ({sold_qty})")

        prep_qty = parse_int_strict(row["prepared_quantity"])
        if prep_qty is None:
            reasons.append(f"Invalid or missing prepared_quantity '{row['prepared_quantity']}'")
        elif prep_qty < 0:
            reasons.append(f"Negative prepared_quantity ({prep_qty})")

        # 5. Unit price must be valid and non-negative
        unit_price = parse_float_safe(row["unit_price"])
        if unit_price is None:
            reasons.append(f"Invalid or missing unit_price '{row['unit_price']}'")
        elif unit_price < 0:
            reasons.append(f"Negative unit_price ({unit_price})")

        # 6. Sold quantity must not exceed prepared quantity
        if sold_qty is not None and prep_qty is not None and sold_qty >= 0 and prep_qty >= 0:
            if sold_qty > prep_qty:
                reasons.append(f"Sold quantity ({sold_qty}) exceeds prepared quantity ({prep_qty})")

        # Consistency check between quantity and sold_quantity
        if qty is not None and sold_qty is not None and qty != sold_qty:
            reasons.append(f"Quantity ({qty}) does not match sold_quantity ({sold_qty})")

        # 7. Category must be valid and match menu master
        canonical_category = category_lookup.get(raw_category.lower())
        if canonical_category is None:
            reasons.append(
                f"Invalid category '{raw_category}' (allowed: {sorted(config.ALLOWED_CATEGORIES)})"
            )
        elif menu_entry is not None and canonical_category != menu_entry["category"]:
            reasons.append(
                f"Category '{canonical_category}' does not match menu master category "
                f"'{menu_entry['category']}' for item '{canonical_item}'"
            )

        # 8. Time slot must be Breakfast, Lunch, or Evening
        canonical_slot = slot_lookup.get(raw_slot.lower())
        if canonical_slot is None:
            reasons.append(
                f"Invalid time_slot '{raw_slot}' (allowed: Breakfast, Lunch, Evening)"
            )

        # Natural key uniqueness guard: (order_date, time_slot, item)
        nat_key: tuple[str, str, str] | None = None
        if not is_duplicate_id and date_str and canonical_slot and canonical_item:
            nat_key = (date_str, canonical_slot, canonical_item)
            if nat_key in seen_natural_keys:
                reasons.append(
                    f"Duplicate observation for (order_date={date_str}, "
                    f"time_slot={canonical_slot}, item={canonical_item})"
                )

        if reasons:
            rejected_record = row.to_dict()
            rejected_record["row_index"] = int(idx)
            rejected_record["source_line"] = int(idx) + 2
            rejected_record["rejection_reason"] = "; ".join(reasons)
            rejected_rows.append(rejected_record)
            continue

        # Record accepted identifiers & natural key only for accepted rows
        seen_txn_ids.add(txn_id)
        assert nat_key is not None and canonical_category is not None and canonical_slot is not None
        assert qty is not None and sold_qty is not None and prep_qty is not None and unit_price is not None
        assert menu_entry is not None
        seen_natural_keys.add(nat_key)

        accepted_rows.append(
            {
                "transaction_id": txn_id,
                "order_date": date_str,
                "order_time": time_str,
                "item_id": menu_entry["item_id"],
                "item": canonical_item,
                "category": canonical_category,
                "quantity": qty,
                "unit_price": unit_price,
                "sold_quantity": sold_qty,
                "prepared_quantity": prep_qty,
                "time_slot": canonical_slot,
            }
        )

    accepted_columns = [
        "transaction_id",
        "order_date",
        "order_time",
        "item_id",
        "item",
        "category",
        "quantity",
        "unit_price",
        "sold_quantity",
        "prepared_quantity",
        "time_slot",
    ]
    rejected_columns = list(sales_df.columns) + ["row_index", "source_line", "rejection_reason"]

    accepted_df = pd.DataFrame(accepted_rows, columns=accepted_columns)
    rejected_df = pd.DataFrame(rejected_rows, columns=rejected_columns)
    assert_reconciliation(len(sales_df), len(accepted_df), len(rejected_df), "sales")
    return accepted_df, rejected_df


def validate_feedback(
    feedback_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate standardized feedback records and split into accepted and rejected DataFrames."""
    accepted_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []
    seen_fb_ids: set[str] = set()

    for idx, row in feedback_df.iterrows():
        reasons: list[str] = []

        fb_id = normalize_whitespace(row["feedback_id"])
        raw_date = normalize_whitespace(row["order_date"])
        raw_item = normalize_whitespace(row["item"])
        comment = normalize_whitespace(row["comment"])

        # 1. Feedback ID must be present and unique (keep='first')
        if not fb_id:
            reasons.append("Missing feedback_id")
        elif fb_id in seen_fb_ids:
            reasons.append(f"Duplicate feedback_id '{fb_id}'")

        # 2. Item name must be present and match menu master
        menu_entry = menu_lookup.get(raw_item.lower()) if raw_item else None
        canonical_item = ""
        if not raw_item:
            reasons.append("Blank item name")
        elif menu_entry is None:
            reasons.append(f"Unknown item '{raw_item}' not found in menu master")
        else:
            canonical_item = menu_entry["item"]

        # 3. Date must be valid
        parsed_date = parse_strict_iso_date(raw_date)
        date_str = ""
        if parsed_date is None:
            reasons.append(f"Invalid order_date '{raw_date}' (expected YYYY-MM-DD)")
        else:
            date_str = parsed_date.strftime(config.ISO_DATE_FORMAT)

        # 4. Rating must be an integer from 1 to 5
        rating = parse_int_strict(row["rating"])
        if rating is None:
            reasons.append(f"Invalid rating '{row['rating']}' (must be an integer from 1 to 5)")
        elif not (config.RATING_MIN <= rating <= config.RATING_MAX):
            reasons.append(
                f"Rating {rating} out of valid range ({config.RATING_MIN} to {config.RATING_MAX})"
            )

        # 5. Waiting time must be valid and non-negative
        wait_minutes = parse_float_safe(row["wait_minutes"])
        if wait_minutes is None:
            reasons.append(f"Invalid or missing wait_minutes '{row['wait_minutes']}'")
        elif wait_minutes < 0:
            reasons.append(f"Negative wait_minutes ({wait_minutes})")

        if reasons:
            rejected_record = row.to_dict()
            rejected_record["row_index"] = int(idx)
            rejected_record["source_line"] = int(idx) + 2
            rejected_record["rejection_reason"] = "; ".join(reasons)
            rejected_rows.append(rejected_record)
            continue

        seen_fb_ids.add(fb_id)
        assert rating is not None and wait_minutes is not None and menu_entry is not None
        accepted_rows.append(
            {
                "feedback_id": fb_id,
                "order_date": date_str,
                "item_id": menu_entry["item_id"],
                "item": canonical_item,
                "rating": rating,
                "wait_minutes": int(wait_minutes) if wait_minutes.is_integer() else wait_minutes,
                "comment": comment,
            }
        )

    accepted_columns = [
        "feedback_id",
        "order_date",
        "item_id",
        "item",
        "rating",
        "wait_minutes",
        "comment",
    ]
    rejected_columns = list(feedback_df.columns) + ["row_index", "source_line", "rejection_reason"]

    accepted_df = pd.DataFrame(accepted_rows, columns=accepted_columns)
    rejected_df = pd.DataFrame(rejected_rows, columns=rejected_columns)
    assert_reconciliation(len(feedback_df), len(accepted_df), len(rejected_df), "feedback")
    return accepted_df, rejected_df


def verify_accepted_sales(
    accepted_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> None:
    """Assert every accepted sales row satisfies all documented Phase 5 rules."""
    if accepted_df.empty:
        raise ValueError("Accepted sales DataFrame is unexpectedly empty.")
    if (accepted_df["transaction_id"].astype(str).str.strip() == "").any():
        raise AssertionError("Blank transaction_id found in accepted sales.")
    if accepted_df["transaction_id"].duplicated().any():
        raise AssertionError("Duplicate transaction_id found in accepted sales.")
    if (accepted_df["item"].astype(str).str.strip() == "").any():
        raise AssertionError("Blank item name found in accepted sales.")
    if not accepted_df["order_date"].apply(lambda d: parse_strict_iso_date(d) is not None).all():
        raise AssertionError("Invalid order_date found in accepted sales.")
    if not accepted_df["order_time"].apply(lambda t: parse_strict_time_hms(t) is not None).all():
        raise AssertionError("Invalid order_time found in accepted sales.")
    for col in ("quantity", "sold_quantity", "prepared_quantity", "unit_price"):
        if accepted_df[col].isna().any() or (accepted_df[col] < 0).any():
            raise AssertionError(f"Null or negative value found in accepted sales.{col}.")
    if (accepted_df["sold_quantity"] > accepted_df["prepared_quantity"]).any():
        raise AssertionError("sold_quantity > prepared_quantity found in accepted sales.")
    if not accepted_df["time_slot"].isin(config.ALLOWED_TIME_SLOTS).all():
        raise AssertionError("Invalid time_slot found in accepted sales.")
    if accepted_df.duplicated(subset=["order_date", "time_slot", "item"]).any():
        raise AssertionError("Duplicate (order_date, time_slot, item) found in accepted sales.")
    for _, row in accepted_df.iterrows():
        entry = menu_lookup.get(str(row["item"]).lower())
        if entry is None or entry["category"] != row["category"]:
            raise AssertionError(f"Menu/category mismatch on accepted row {row['transaction_id']}.")


def verify_accepted_feedback(
    accepted_df: pd.DataFrame,
    menu_lookup: dict[str, dict[str, Any]],
) -> None:
    """Assert every accepted feedback row satisfies all documented Phase 5 rules."""
    if accepted_df.empty:
        raise ValueError("Accepted feedback DataFrame is unexpectedly empty.")
    if (accepted_df["feedback_id"].astype(str).str.strip() == "").any():
        raise AssertionError("Blank feedback_id found in accepted feedback.")
    if accepted_df["feedback_id"].duplicated().any():
        raise AssertionError("Duplicate feedback_id found in accepted feedback.")
    if (accepted_df["item"].astype(str).str.strip() == "").any():
        raise AssertionError("Blank item name found in accepted feedback.")
    if not accepted_df["item"].apply(lambda v: str(v).lower() in menu_lookup).all():
        raise AssertionError("Unknown item found in accepted feedback.")
    if not accepted_df["order_date"].apply(lambda d: parse_strict_iso_date(d) is not None).all():
        raise AssertionError("Invalid order_date found in accepted feedback.")
    if not accepted_df["rating"].apply(
        lambda r: isinstance(r, (int,)) and not isinstance(r, bool) and config.RATING_MIN <= r <= config.RATING_MAX
    ).all():
        raise AssertionError("Invalid rating found in accepted feedback.")
    if accepted_df["wait_minutes"].isna().any() or (accepted_df["wait_minutes"] < 0).any():
        raise AssertionError("Null or negative wait_minutes found in accepted feedback.")


def build_rejection_summary(
    rejected_sales_df: pd.DataFrame,
    rejected_feedback_df: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize rejected record counts grouped by dataset and individual reason."""
    summary_rows: list[dict[str, Any]] = []

    for dataset_name, rej_df in (
        ("sales", rejected_sales_df),
        ("feedback", rejected_feedback_df),
    ):
        reason_counts: dict[str, int] = {}
        for reason_str in rej_df["rejection_reason"].tolist():
            for part in str(reason_str).split(";"):
                reason = part.strip()
                if reason:
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1
        for reason, count in sorted(reason_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            summary_rows.append(
                {
                    "dataset": dataset_name,
                    "rejection_reason": reason,
                    "occurrence_count": count,
                }
            )

    return pd.DataFrame(
        summary_rows,
        columns=["dataset", "rejection_reason", "occurrence_count"],
    )
