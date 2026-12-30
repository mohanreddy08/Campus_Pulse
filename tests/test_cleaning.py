"""Unit tests for ``src.cleaning`` and ``src.file_loader`` error handling."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import config, file_loader
from src.cleaning import clean_feedback_dataframe, clean_sales_dataframe, standardize_text_columns
from src.utils import normalize_whitespace
from src.validation import build_menu_lookup


@pytest.fixture
def menu_lookup() -> dict:
    return build_menu_lookup(file_loader.load_menu())


def test_normalize_whitespace_collapses_spaces() -> None:
    assert normalize_whitespace("  Veg   Meals\t ") == "Veg Meals"
    assert normalize_whitespace("   ") == ""
    assert normalize_whitespace(None) == ""


def test_standardize_text_columns_does_not_mutate_input() -> None:
    raw = pd.DataFrame([{"item": "  tea  ", "category": "  beverages "}])
    cleaned = standardize_text_columns(raw, ("item", "category"))
    assert raw.iloc[0]["item"] == "  tea  "
    assert cleaned.iloc[0]["item"] == "tea"
    assert cleaned.iloc[0]["category"] == "beverages"


def test_clean_sales_standardizes_case_and_whitespace(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "transaction_id": "  TXN_STD_1 ",
            "order_date": "2026-11-15",
            "order_time": "07:30:00",
            "item": "  veg   meals  ",
            "category": "  meals ",
            "quantity": "12",
            "unit_price": "60",
            "sold_quantity": "12",
            "prepared_quantity": "20",
            "time_slot": "  breakfast ",
        }
    ])
    accepted, rejected = clean_sales_dataframe(df, menu_lookup)
    assert len(accepted) == 1
    assert len(rejected) == 0
    row = accepted.iloc[0]
    assert row["transaction_id"] == "TXN_STD_1"
    assert row["item"] == "Veg Meals"
    assert row["category"] == "Meals"
    assert row["time_slot"] == "Breakfast"
    assert int(row["item_id"]) == 101


def test_duplicate_id_detection_sales_keeps_first(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "transaction_id": "TXN_DUP",
            "order_date": "2026-11-15",
            "order_time": "07:00:00",
            "item": "Tea",
            "category": "Beverages",
            "quantity": "10",
            "unit_price": "10",
            "sold_quantity": "10",
            "prepared_quantity": "15",
            "time_slot": "Breakfast",
        },
        {
            "transaction_id": "TXN_DUP",
            "order_date": "2026-11-15",
            "order_time": "07:05:00",
            "item": "Tea",
            "category": "Beverages",
            "quantity": "10",
            "unit_price": "10",
            "sold_quantity": "10",
            "prepared_quantity": "15",
            "time_slot": "Breakfast",
        },
    ])
    accepted, rejected = clean_sales_dataframe(df, menu_lookup)
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert "Duplicate transaction_id 'TXN_DUP'" in rejected.iloc[0]["rejection_reason"]


def test_duplicate_id_detection_feedback_keeps_first(menu_lookup: dict) -> None:
    df = pd.DataFrame([
        {
            "feedback_id": "FB_DUP",
            "order_date": "2026-11-15",
            "item": "Dosa",
            "rating": "5",
            "wait_minutes": "8",
            "comment": "First",
        },
        {
            "feedback_id": "FB_DUP",
            "order_date": "2026-11-16",
            "item": "Tea",
            "rating": "3",
            "wait_minutes": "12",
            "comment": "Second conflicting",
        },
    ])
    accepted, rejected = clean_feedback_dataframe(df, menu_lookup)
    assert len(accepted) == 1
    assert accepted.iloc[0]["comment"] == "First"
    assert len(rejected) == 1
    assert "Duplicate feedback_id 'FB_DUP'" in rejected.iloc[0]["rejection_reason"]


def test_missing_input_files_raise_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        file_loader.load_sales(tmp_path / "missing_sales.csv")
    with pytest.raises(FileNotFoundError):
        file_loader.load_feedback(tmp_path / "missing_feedback.csv")
    with pytest.raises(FileNotFoundError):
        file_loader.load_menu(tmp_path / "missing_menu.json")


def test_raw_datasets_reconcile_cleanly(menu_lookup: dict) -> None:
    raw_sales = file_loader.load_sales(config.SALES_RAW_PATH)
    raw_feedback = file_loader.load_feedback(config.FEEDBACK_RAW_PATH)

    acc_s, rej_s = clean_sales_dataframe(raw_sales, menu_lookup)
    acc_f, rej_f = clean_feedback_dataframe(raw_feedback, menu_lookup)

    assert len(acc_s) == 144
    assert len(rej_s) == 8
    assert len(acc_s) + len(rej_s) == len(raw_sales)
    assert len(acc_f) == 48
    assert len(rej_f) == 5
    assert len(acc_f) + len(rej_f) == len(raw_feedback)
