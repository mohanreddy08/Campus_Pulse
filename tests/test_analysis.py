"""Unit and integration tests for ``src.analysis`` and report generation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src import config, report_generator
from src.analysis import (
    analyze_categories,
    analyze_feedback,
    analyze_items,
    analyze_overall_sales,
    analyze_wastage,
    run_analysis,
)
from src.database import load_all_to_database
from src.visuals import (
    _apply_base_style,
    plot_category_revenue,
    plot_daily_sales_trend,
    plot_food_wastage,
    plot_top_selling_items,
    plot_waiting_time_rating,
)


def _sample_menu_sales() -> tuple[pd.DataFrame, pd.DataFrame]:
    menu_df = pd.DataFrame([
        {"item_id": 101, "item": "Veg Meals", "category": "Meals", "standard_price": 60.0, "is_vegetarian": 1},
        {"item_id": 105, "item": "Samosa", "category": "Snacks", "standard_price": 15.0, "is_vegetarian": 1},
        {"item_id": 109, "item": "Tea", "category": "Beverages", "standard_price": 10.0, "is_vegetarian": 1},
    ])
    sales_df = pd.DataFrame([
        {
            "transaction_id": "T1", "order_date": "2026-11-02", "order_time": "12:00:00",
            "item_id": 101, "item": "Veg Meals", "category": "Meals", "is_vegetarian": 1,
            "quantity": 10, "unit_price": 60.0, "sold_quantity": 10, "prepared_quantity": 15,
            "time_slot": "Lunch", "revenue": 600.0, "unsold_quantity": 5,
            "unsold_retail_value": 300.0, "is_stockout_risk": 0, "day_of_week": "Monday", "is_weekend": 0,
        },
        {
            "transaction_id": "T2", "order_date": "2026-11-02", "order_time": "16:00:00",
            "item_id": 105, "item": "Samosa", "category": "Snacks", "is_vegetarian": 1,
            "quantity": 20, "unit_price": 15.0, "sold_quantity": 20, "prepared_quantity": 20,
            "time_slot": "Evening", "revenue": 300.0, "unsold_quantity": 0,
            "unsold_retail_value": 0.0, "is_stockout_risk": 1, "day_of_week": "Monday", "is_weekend": 0,
        },
        {
            "transaction_id": "T3", "order_date": "2026-11-02", "order_time": "07:30:00",
            "item_id": 109, "item": "Tea", "category": "Beverages", "is_vegetarian": 1,
            "quantity": 30, "unit_price": 10.0, "sold_quantity": 30, "prepared_quantity": 40,
            "time_slot": "Breakfast", "revenue": 300.0, "unsold_quantity": 10,
            "unsold_retail_value": 100.0, "is_stockout_risk": 0, "day_of_week": "Monday", "is_weekend": 0,
        },
    ])
    return menu_df, sales_df


def test_revenue_calculation_accuracy() -> None:
    menu_df, sales_df = _sample_menu_sales()
    item_res = analyze_items(sales_df, menu_df)
    overall = analyze_overall_sales(sales_df, item_res["item_df"])
    cat_res = analyze_categories(sales_df)

    # 10*60 + 20*15 + 30*10 = 1200.0
    assert overall["total_revenue_inr"] == pytest.approx(1200.0)
    assert overall["total_quantity_sold"] == 60
    assert overall["best_selling_item_by_units"]["item"] == "Tea"
    assert overall["highest_revenue_item"]["item"] == "Veg Meals"
    assert cat_res["category_df"]["revenue_share_pct"].sum() == pytest.approx(100.0, abs=0.05)


def test_unsold_quantity_calculation_accuracy() -> None:
    _, sales_df = _sample_menu_sales()
    wastage = analyze_wastage(sales_df)["summary"]

    # Prepared: 15+20+40=75 | Sold: 10+20+30=60 | Unsold: 5+0+10=15
    assert wastage["total_prepared_quantity"] == 75
    assert wastage["total_sold_quantity"] == 60
    assert wastage["total_unsold_quantity"] == 15
    assert wastage["overall_waste_rate_pct"] == pytest.approx(20.0)
    assert wastage["overall_sell_through_rate_pct"] == pytest.approx(80.0)
    assert wastage["estimated_unsold_retail_value_inr"] == pytest.approx(400.0)
    assert wastage["stockout_risk_observations"] == 1


def test_analysis_preserves_zero_feedback_item_and_matches_sql() -> None:
    res = run_analysis(db_path=config.DATABASE_PATH, save_outputs=False)
    scorecard = res["item_scorecard_df"]
    assert len(scorecard) == 15  # no fan-out from feedback join
    fruit_row = scorecard[scorecard["item"] == "Fruit Bowl"].iloc[0]
    assert int(fruit_row["feedback_count"]) == 0
    assert pd.isna(fruit_row["avg_rating"])
    assert res["summary"]["sql_verification"]["all_passed"] is True


def test_report_generation_creates_html_pdf_and_csv(tmp_path: Path) -> None:
    temp_db = tmp_path / "test_report.db"
    load_all_to_database(db_path=temp_db)
    analysis_out = run_analysis(db_path=temp_db, save_outputs=False)

    _apply_base_style()
    charts = {
        "top_selling_items": plot_top_selling_items(analysis_out["top5_df"], tmp_path / "top.png"),
        "daily_sales_trend": plot_daily_sales_trend(analysis_out["daily_df"], tmp_path / "daily.png"),
        "category_revenue": plot_category_revenue(analysis_out["category_df"], tmp_path / "cat.png"),
        "food_wastage": plot_food_wastage(analysis_out["slot_df"], tmp_path / "waste.png"),
        "waiting_time_rating": plot_waiting_time_rating(
            pd.read_csv(config.CLEANED_FEEDBACK_PATH),
            output_path=tmp_path / "wait.png",
        ),
    }
    obs, recs = report_generator._build_observations_and_recommendations(
        analysis_out["summary"],
        analysis_out["item_slot_df"],
        analysis_out["wait_bucket_df"],
    )
    from src.database import run_verification_queries

    dbv = run_verification_queries(db_path=temp_db)
    html_out = report_generator.generate_html_report(
        analysis_out, dbv, charts, obs, recs, output_path=tmp_path / "report.html"
    )
    pdf_out = report_generator.generate_pdf_report(
        analysis_out, dbv, charts, obs, recs, output_path=tmp_path / "report.pdf"
    )
    csv_df = report_generator._build_summary_csv_df(analysis_out["summary"], dbv, obs, recs)
    csv_out = tmp_path / "summary.csv"
    csv_df.to_csv(csv_out, index=False, encoding="utf-8")

    assert html_out.exists() and html_out.read_text(encoding="utf-8").count("data:image/png;base64,") == 5
    assert pdf_out.exists() and pdf_out.stat().st_size > 10_000
    assert pdf_out.read_bytes().startswith(b"%PDF")
    assert csv_out.exists() and len(csv_df) >= 30
