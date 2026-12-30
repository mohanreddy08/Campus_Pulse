"""Integration tests for ``src.database`` and repeated pipeline execution."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src import database
from src.main import run_pipeline


def test_database_insertion_and_verification_counts(tmp_path: Path) -> None:
    temp_db = tmp_path / "campus_pulse_test.db"
    run_id = database.load_all_to_database(db_path=temp_db)
    verify = database.run_verification_queries(db_path=temp_db)

    assert run_id.startswith("run_")
    assert verify["foreign_keys_enabled"] is True
    assert verify["total_menu_items"] == 15
    assert verify["distinct_menu_items"] == 15
    assert verify["total_sales_rows"] == 144
    assert verify["distinct_sales_grain_rows"] == 144
    assert verify["total_feedback_rows"] == 48
    assert verify["rejected_records_total"] == 13
    assert verify["total_quantity_sold"] == 6442
    assert verify["total_prepared_quantity"] == 7822
    assert verify["total_revenue_inr"] == pytest.approx(240495.0)
    assert verify["pipeline_runs_count"] == 1


def test_repeated_pipeline_execution_is_idempotent(tmp_path: Path) -> None:
    temp_db = tmp_path / "idempotent.db"

    first = run_pipeline(
        db_path=temp_db,
        generate_reports=False,
        generate_charts=False,
        save_artifacts=False,
    )
    second = run_pipeline(
        db_path=temp_db,
        generate_reports=False,
        generate_charts=False,
        save_artifacts=False,
    )

    assert first["status"] == "SUCCESS"
    assert second["status"] == "SUCCESS"
    assert first["run_id"] != second["run_id"]

    v2 = second["db_verification"]
    assert v2["total_menu_items"] == 15
    assert v2["total_sales_rows"] == 144
    assert v2["total_feedback_rows"] == 48
    assert v2["rejected_records_total"] == 13
    assert v2["total_prepared_quantity"] == 7822
    assert v2["total_revenue_inr"] == pytest.approx(240495.0)
    assert v2["pipeline_runs_count"] == 2


def test_sqlite_enforces_foreign_keys_grain_and_checks(tmp_path: Path) -> None:
    temp_db = tmp_path / "constraints.db"
    database.initialize_schema(db_path=temp_db)

    with database.get_connection(temp_db) as conn:
        conn.execute(
            "INSERT INTO pipeline_runs (run_id, started_at, status) VALUES ('r1', '2026-12-30T00:00:00Z', 'SUCCESS');"
        )
        conn.execute(
            "INSERT INTO menu (item_id, item, category, standard_price, is_vegetarian, loaded_at) "
            "VALUES (101, 'Veg Meals', 'Meals', 60, 1, '2026-12-30T00:00:00Z');"
        )
        conn.execute(
            "INSERT INTO sales VALUES ('T1', '2026-11-02', '12:00:00', 101, 10, 60, 10, 20, 'Lunch', 'r1');"
        )
        conn.commit()

        # Unknown item_id violates FK
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO sales VALUES ('T_FK', '2026-11-03', '12:00:00', 999, 5, 60, 5, 10, 'Lunch', 'r1');"
            )

        # Duplicate natural key (order_date, time_slot, item_id) prevents double-counting prepared_quantity
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO sales VALUES ('T_GRAIN', '2026-11-02', '12:30:00', 101, 10, 60, 10, 20, 'Lunch', 'r1');"
            )

        # sold_quantity > prepared_quantity violates CHECK
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO sales VALUES ('T_OVER', '2026-11-04', '12:00:00', 101, 25, 60, 25, 20, 'Lunch', 'r1');"
            )

        # rating outside 1..5 violates CHECK
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO feedback VALUES ('F_BAD', '2026-11-02', 101, 9, 5, 'bad', 'r1');"
            )
