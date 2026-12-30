"""Unit tests for ``src.validation`` data quality rules."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import file_loader
from src.validation import build_menu_lookup, validate_feedback, validate_sales


@pytest.fixture
def menu_lookup() -> dict:
    return build_menu_lookup(file_loader.load_menu())


def test_invalid_rating_detection(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {"feedback_id": "FB1", "order_date": "2026-11-05", "item": "Tea", "rating": "8", "wait_minutes": "5", "comment": "too high"},
        {"feedback_id": "FB2", "order_date": "2026-11-05", "item": "Tea", "rating": "0", "wait_minutes": "5", "comment": "too low"},
        {"feedback_id": "FB3", "order_date": "2026-11-05", "item": "Tea", "rating": "3.5", "wait_minutes": "5", "comment": "decimal"},
        {"feedback_id": "FB4", "order_date": "2026-11-05", "item": "Tea", "rating": "4", "wait_minutes": "5", "comment": "valid"},
    ])
    accepted, rejected = validate_feedback(df, menu_lookup)
    assert len(accepted) == 1
    assert accepted.iloc[0]["feedback_id"] == "FB4"
    assert len(rejected) == 3
    assert all("rating" in r.lower() for r in rejected["rejection_reason"])


def test_negative_quantity_and_price_detection(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "transaction_id": "T1",
            "order_date": "2026-11-05",
            "order_time": "12:00:00",
            "item": "Veg Meals",
            "category": "Meals",
            "quantity": "-4",
            "unit_price": "60",
            "sold_quantity": "-4",
            "prepared_quantity": "20",
            "time_slot": "Lunch",
        },
        {
            "transaction_id": "T2",
            "order_date": "2026-11-05",
            "order_time": "12:10:00",
            "item": "Samosa",
            "category": "Snacks",
            "quantity": "5",
            "unit_price": "-15",
            "sold_quantity": "5",
            "prepared_quantity": "20",
            "time_slot": "Lunch",
        },
    ])
    accepted, rejected = validate_sales(df, menu_lookup)
    assert accepted.empty
    assert len(rejected) == 2
    assert "Negative quantity (-4)" in rejected.iloc[0]["rejection_reason"]
    assert "Negative sold_quantity (-4)" in rejected.iloc[0]["rejection_reason"]
    assert "Negative unit_price (-15.0)" in rejected.iloc[1]["rejection_reason"]


def test_invalid_date_detection_sales_and_feedback(menu_lookup: dict) -> None:
    sales_df = pd.DataFrame([
        {
            "transaction_id": "T_BAD_DATE",
            "order_date": "2026/35/12",
            "order_time": "12:00:00",
            "item": "Tea",
            "category": "Beverages",
            "quantity": "5",
            "unit_price": "10",
            "sold_quantity": "5",
            "prepared_quantity": "10",
            "time_slot": "Lunch",
        }
    ])
    fb_df = pd.DataFrame([
        {
            "feedback_id": "FB_BAD_DATE",
            "order_date": "not-a-date",
            "item": "Tea",
            "rating": "4",
            "wait_minutes": "5",
            "comment": "x",
        },
        {
            "feedback_id": "FB_BAD_CAL",
            "order_date": "2026-02-30",
            "item": "Tea",
            "rating": "4",
            "wait_minutes": "5",
            "comment": "invalid calendar day",
        },
    ])
    acc_s, rej_s = validate_sales(sales_df, menu_lookup)
    acc_f, rej_f = validate_feedback(fb_df, menu_lookup)
    assert acc_s.empty and len(rej_s) == 1
    assert "Invalid order_date" in rej_s.iloc[0]["rejection_reason"]
    assert acc_f.empty and len(rej_f) == 2
    assert all("Invalid order_date" in r for r in rej_f["rejection_reason"])


def test_sold_exceeds_prepared_and_invalid_time_slot(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "transaction_id": "T_OVER",
            "order_date": "2026-11-08",
            "order_time": "12:00:00",
            "item": "Tea",
            "category": "Beverages",
            "quantity": "5",
            "unit_price": "10",
            "sold_quantity": "5",
            "prepared_quantity": "3",
            "time_slot": "Lunch",
        },
        {
            "transaction_id": "T_NIGHT",
            "order_date": "2026-11-09",
            "order_time": "22:00:00",
            "item": "Coffee",
            "category": "Beverages",
            "quantity": "4",
            "unit_price": "15",
            "sold_quantity": "4",
            "prepared_quantity": "10",
            "time_slot": "Night",
        },
    ])
    accepted, rejected = validate_sales(df, menu_lookup)
    assert accepted.empty
    assert len(rejected) == 2
    assert "exceeds prepared quantity" in rejected.iloc[0]["rejection_reason"]
    assert "Invalid time_slot 'Night'" in rejected.iloc[1]["rejection_reason"]


def test_category_mismatch_against_menu_master(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "transaction_id": "T_MISMATCH",
            "order_date": "2026-11-10",
            "order_time": "12:00:00",
            "item": "Tea",
            "category": "Snacks",
            "quantity": "5",
            "unit_price": "10",
            "sold_quantity": "5",
            "prepared_quantity": "10",
            "time_slot": "Lunch",
        }
    ])
    accepted, rejected = validate_sales(df, menu_lookup)
    assert accepted.empty
    assert len(rejected) == 1
    assert "does not match menu master category" in rejected.iloc[0]["rejection_reason"]


def test_negative_wait_time_and_blank_item_feedback(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {"feedback_id": "F1", "order_date": "2026-11-05", "item": "Samosa", "rating": "4", "wait_minutes": "-3", "comment": "neg"},
        {"feedback_id": "F2", "order_date": "2026-11-06", "item": "", "rating": "4", "wait_minutes": "6", "comment": "blank"},
    ])
    accepted, rejected = validate_feedback(df, menu_lookup)
    assert accepted.empty
    assert len(rejected) == 2
    assert "Negative wait_minutes" in rejected.iloc[0]["rejection_reason"]
    assert "Blank item name" in rejected.iloc[1]["rejection_reason"]


def test_malformed_json_and_csv_raise_value_error(tmp_path: Path) -> None:
    bad_json = tmp_path / "menu.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError):
        file_loader.load_menu(bad_json)

    empty_csv = tmp_path / "sales.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        file_loader.load_sales(empty_csv)
