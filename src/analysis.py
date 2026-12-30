"""Business analytics and SQL verification module for Campus Pulse (Phase 7).

Loads strictly validated data from ``database/campus_pulse.db``, computes all
required analytical dimensions using Pandas, NumPy, and SQLite, cross-checks
results against direct SQL queries, and exports CSV/JSON reports into
``output/reports/``.

Run directly from project root:
    python -m src.analysis
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src import config
from src.database import get_connection
from src.utils import ensure_dir, get_utc_timestamp_iso, save_json, setup_logger

logger = logging.getLogger("campus_pulse.analysis")


def load_validated_tables(db_path: Path | str | None = None) -> dict[str, pd.DataFrame]:
    """Read validated ``menu``, ``sales``, and ``feedback`` tables from SQLite."""
    with get_connection(db_path) as conn:
        menu_df = pd.read_sql_query(
            "SELECT item_id, item, category, standard_price, is_vegetarian FROM menu ORDER BY item_id;",
            conn,
        )
        sales_df = pd.read_sql_query(
            """
            SELECT
                s.transaction_id,
                s.order_date,
                s.order_time,
                s.item_id,
                m.item,
                m.category,
                m.is_vegetarian,
                s.quantity,
                s.unit_price,
                s.sold_quantity,
                s.prepared_quantity,
                s.time_slot
            FROM sales s
            JOIN menu m ON s.item_id = m.item_id
            ORDER BY s.order_date, s.time_slot, s.item_id;
            """,
            conn,
        )
        feedback_df = pd.read_sql_query(
            """
            SELECT
                f.feedback_id,
                f.order_date,
                f.item_id,
                m.item,
                m.category,
                f.rating,
                f.wait_minutes,
                f.comment
            FROM feedback f
            JOIN menu m ON f.item_id = m.item_id
            ORDER BY f.order_date, f.feedback_id;
            """,
            conn,
        )

    # Guardrails ensuring valid, comparable records only
    if (sales_df["sold_quantity"] > sales_df["prepared_quantity"]).any():
        raise ValueError("Invalid sales record found: sold_quantity > prepared_quantity.")
    if sales_df.duplicated(subset=["order_date", "time_slot", "item_id"]).any():
        raise ValueError("Duplicate (order_date, time_slot, item_id) grain found in sales.")

    # Derived grain-safe observation columns
    sales_df = sales_df.copy()
    sales_df["revenue"] = sales_df["quantity"].astype(float) * sales_df["unit_price"].astype(float)
    sales_df["unsold_quantity"] = (
        sales_df["prepared_quantity"].astype(int) - sales_df["sold_quantity"].astype(int)
    )
    sales_df["unsold_retail_value"] = (
        sales_df["unsold_quantity"].astype(float) * sales_df["unit_price"].astype(float)
    )
    sales_df["is_stockout_risk"] = (sales_df["sold_quantity"] == sales_df["prepared_quantity"]).astype(int)
    order_dt = pd.to_datetime(sales_df["order_date"])
    sales_df["day_of_week"] = order_dt.dt.day_name()
    sales_df["is_weekend"] = (order_dt.dt.day_of_week >= 5).astype(int)

    feedback_df = feedback_df.copy()
    feedback_df["wait_bucket"] = np.select(
        [
            feedback_df["wait_minutes"] <= 10,
            feedback_df["wait_minutes"] <= 18,
        ],
        [
            "Fast (<=10 min)",
            "Moderate (11-18 min)",
        ],
        default="High (>18 min)",
    )

    return {"menu": menu_df, "sales": sales_df, "feedback": feedback_df}


def _safe_pct(numerator: float | np.ndarray, denominator: float | np.ndarray) -> float:
    """Safely calculate percentage with zero-denominator guard."""
    if denominator == 0:
        return 0.0
    return round(float((numerator / denominator) * 100.0), 2)


def analyze_overall_sales(sales_df: pd.DataFrame, item_df: pd.DataFrame) -> dict[str, Any]:
    """A. Compute overall sales KPIs using NumPy/Pandas."""
    total_revenue = float(np.sum(sales_df["revenue"].to_numpy(dtype=float)))
    total_qty_sold = int(np.sum(sales_df["quantity"].to_numpy(dtype=int)))
    total_records = int(len(sales_df))
    avg_unit_price_row = float(np.mean(sales_df["unit_price"].to_numpy(dtype=float)))
    weighted_avg_unit_price = (total_revenue / total_qty_sold) if total_qty_sold else 0.0

    best_by_qty = item_df.sort_values(
        ["total_quantity_sold", "total_revenue_inr"], ascending=[False, False]
    ).iloc[0]
    slow_by_qty = item_df.sort_values(
        ["total_quantity_sold", "total_revenue_inr"], ascending=[True, True]
    ).iloc[0]
    best_by_rev = item_df.sort_values("total_revenue_inr", ascending=False).iloc[0]
    slow_by_rev = item_df.sort_values("total_revenue_inr", ascending=True).iloc[0]

    return {
        "total_revenue_inr": round(total_revenue, 2),
        "total_quantity_sold": total_qty_sold,
        "total_valid_sales_records": total_records,
        "average_unit_price_per_record_inr": round(avg_unit_price_row, 2),
        "weighted_average_unit_price_inr": round(weighted_avg_unit_price, 2),
        "best_selling_item_by_units": {
            "item": str(best_by_qty["item"]),
            "quantity_sold": int(best_by_qty["total_quantity_sold"]),
            "revenue_inr": round(float(best_by_qty["total_revenue_inr"]), 2),
        },
        "slow_moving_item_by_units": {
            "item": str(slow_by_qty["item"]),
            "quantity_sold": int(slow_by_qty["total_quantity_sold"]),
            "revenue_inr": round(float(slow_by_qty["total_revenue_inr"]), 2),
        },
        "highest_revenue_item": {
            "item": str(best_by_rev["item"]),
            "revenue_inr": round(float(best_by_rev["total_revenue_inr"]), 2),
            "quantity_sold": int(best_by_rev["total_quantity_sold"]),
        },
        "lowest_revenue_item": {
            "item": str(slow_by_rev["item"]),
            "revenue_inr": round(float(slow_by_rev["total_revenue_inr"]), 2),
            "quantity_sold": int(slow_by_rev["total_quantity_sold"]),
        },
    }


def analyze_items(sales_df: pd.DataFrame, menu_df: pd.DataFrame) -> dict[str, Any]:
    """B. Compute item-wise sales, revenue, wastage, and top/bottom 5 rankings."""
    agg = (
        sales_df.groupby("item_id", as_index=False)
        .agg(
            observations=("transaction_id", "count"),
            total_quantity_sold=("quantity", "sum"),
            total_prepared_quantity=("prepared_quantity", "sum"),
            total_unsold_quantity=("unsold_quantity", "sum"),
            total_revenue_inr=("revenue", "sum"),
            unsold_retail_value_inr=("unsold_retail_value", "sum"),
            stockout_risk_observations=("is_stockout_risk", "sum"),
            avg_unit_price_inr=("unit_price", "mean"),
        )
    )
    item_df = menu_df.merge(agg, on="item_id", how="left")
    total_rev = float(item_df["total_revenue_inr"].sum())

    item_df["total_revenue_inr"] = item_df["total_revenue_inr"].round(2)
    item_df["unsold_retail_value_inr"] = item_df["unsold_retail_value_inr"].round(2)
    item_df["avg_unit_price_inr"] = item_df["avg_unit_price_inr"].round(2)
    item_df["avg_sold_per_obs"] = (item_df["total_quantity_sold"] / item_df["observations"]).round(2)
    item_df["revenue_share_pct"] = np.where(
        total_rev > 0, (item_df["total_revenue_inr"] / total_rev) * 100.0, 0.0
    ).round(2)
    item_df["sell_through_rate_pct"] = np.where(
        item_df["total_prepared_quantity"] > 0,
        (item_df["total_quantity_sold"] / item_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    item_df["waste_rate_pct"] = np.where(
        item_df["total_prepared_quantity"] > 0,
        (item_df["total_unsold_quantity"] / item_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    item_df["stockout_risk_rate_pct"] = np.where(
        item_df["observations"] > 0,
        (item_df["stockout_risk_observations"] / item_df["observations"]) * 100.0,
        0.0,
    ).round(2)

    item_df = item_df.sort_values(
        ["total_quantity_sold", "total_revenue_inr"], ascending=[False, False]
    ).reset_index(drop=True)

    top5_by_units = item_df.head(5).copy().reset_index(drop=True)
    bottom5_by_units = (
        item_df.sort_values(["total_quantity_sold", "total_revenue_inr"], ascending=[True, True])
        .head(5)
        .copy()
        .reset_index(drop=True)
    )

    return {
        "item_df": item_df,
        "top5_df": top5_by_units,
        "bottom5_df": bottom5_by_units,
    }


def analyze_time_slots(sales_df: pd.DataFrame) -> dict[str, Any]:
    """C. Compute Breakfast, Lunch, and Evening demand and wastage metrics."""
    slot_order = {"Breakfast": 1, "Lunch": 2, "Evening": 3}
    slot_df = (
        sales_df.groupby("time_slot", as_index=False)
        .agg(
            observations=("transaction_id", "count"),
            total_quantity_sold=("quantity", "sum"),
            total_prepared_quantity=("prepared_quantity", "sum"),
            total_unsold_quantity=("unsold_quantity", "sum"),
            total_revenue_inr=("revenue", "sum"),
            unsold_retail_value_inr=("unsold_retail_value", "sum"),
            stockout_risk_observations=("is_stockout_risk", "sum"),
        )
    )
    total_rev = float(slot_df["total_revenue_inr"].sum())
    total_qty = float(slot_df["total_quantity_sold"].sum())
    slot_df["total_revenue_inr"] = slot_df["total_revenue_inr"].round(2)
    slot_df["unsold_retail_value_inr"] = slot_df["unsold_retail_value_inr"].round(2)
    slot_df["unit_share_pct"] = np.where(
        total_qty > 0, (slot_df["total_quantity_sold"] / total_qty) * 100.0, 0.0
    ).round(2)
    slot_df["revenue_share_pct"] = np.where(
        total_rev > 0, (slot_df["total_revenue_inr"] / total_rev) * 100.0, 0.0
    ).round(2)
    slot_df["sell_through_rate_pct"] = np.where(
        slot_df["total_prepared_quantity"] > 0,
        (slot_df["total_quantity_sold"] / slot_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    slot_df["waste_rate_pct"] = np.where(
        slot_df["total_prepared_quantity"] > 0,
        (slot_df["total_unsold_quantity"] / slot_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    slot_df["stockout_risk_rate_pct"] = np.where(
        slot_df["observations"] > 0,
        (slot_df["stockout_risk_observations"] / slot_df["observations"]) * 100.0,
        0.0,
    ).round(2)
    slot_df["_order"] = slot_df["time_slot"].map(slot_order).fillna(99)
    slot_df = slot_df.sort_values("_order").drop(columns="_order").reset_index(drop=True)

    highest_by_qty = slot_df.sort_values("total_quantity_sold", ascending=False).iloc[0]
    highest_by_rev = slot_df.sort_values("total_revenue_inr", ascending=False).iloc[0]

    return {
        "slot_df": slot_df,
        "highest_demand_slot_by_units": str(highest_by_qty["time_slot"]),
        "highest_demand_slot_by_revenue": str(highest_by_rev["time_slot"]),
    }


def analyze_daily(sales_df: pd.DataFrame) -> dict[str, Any]:
    """D. Compute daily revenue, daily units sold, peak day, and trend metrics."""
    daily_df = (
        sales_df.groupby(["order_date", "day_of_week", "is_weekend"], as_index=False)
        .agg(
            observations=("transaction_id", "count"),
            total_units_sold=("quantity", "sum"),
            total_prepared_quantity=("prepared_quantity", "sum"),
            total_unsold_quantity=("unsold_quantity", "sum"),
            total_revenue_inr=("revenue", "sum"),
            unsold_retail_value_inr=("unsold_retail_value", "sum"),
            stockout_risk_observations=("is_stockout_risk", "sum"),
        )
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    daily_df["total_revenue_inr"] = daily_df["total_revenue_inr"].round(2)
    daily_df["unsold_retail_value_inr"] = daily_df["unsold_retail_value_inr"].round(2)
    daily_df["waste_rate_pct"] = np.where(
        daily_df["total_prepared_quantity"] > 0,
        (daily_df["total_unsold_quantity"] / daily_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    daily_df["dod_revenue_change_pct"] = (daily_df["total_revenue_inr"].pct_change() * 100.0).round(2)
    daily_df["dod_units_change_pct"] = (daily_df["total_units_sold"].pct_change() * 100.0).round(2)

    highest_rev_day = daily_df.sort_values("total_revenue_inr", ascending=False).iloc[0]
    highest_units_day = daily_df.sort_values("total_units_sold", ascending=False).iloc[0]
    lowest_rev_day = daily_df.sort_values("total_revenue_inr", ascending=True).iloc[0]

    # Linear trend slopes across ordered trading days using NumPy
    x = np.arange(len(daily_df), dtype=float)
    rev_slope = float(np.polyfit(x, daily_df["total_revenue_inr"].to_numpy(dtype=float), 1)[0])
    units_slope = float(np.polyfit(x, daily_df["total_units_sold"].to_numpy(dtype=float), 1)[0])

    wkday = daily_df[daily_df["is_weekend"] == 0]
    wkend = daily_df[daily_df["is_weekend"] == 1]

    return {
        "daily_df": daily_df,
        "highest_sales_day_by_revenue": {
            "order_date": str(highest_rev_day["order_date"]),
            "day_of_week": str(highest_rev_day["day_of_week"]),
            "revenue_inr": round(float(highest_rev_day["total_revenue_inr"]), 2),
            "units_sold": int(highest_rev_day["total_units_sold"]),
        },
        "highest_sales_day_by_units": {
            "order_date": str(highest_units_day["order_date"]),
            "day_of_week": str(highest_units_day["day_of_week"]),
            "units_sold": int(highest_units_day["total_units_sold"]),
            "revenue_inr": round(float(highest_units_day["total_revenue_inr"]), 2),
        },
        "lowest_sales_day_by_revenue": {
            "order_date": str(lowest_rev_day["order_date"]),
            "day_of_week": str(lowest_rev_day["day_of_week"]),
            "revenue_inr": round(float(lowest_rev_day["total_revenue_inr"]), 2),
            "units_sold": int(lowest_rev_day["total_units_sold"]),
        },
        "trend_summary": {
            "num_days": int(len(daily_df)),
            "avg_daily_revenue_inr": round(float(np.mean(daily_df["total_revenue_inr"])), 2),
            "avg_daily_units_sold": round(float(np.mean(daily_df["total_units_sold"])), 2),
            "revenue_trend_slope_per_day_inr": round(rev_slope, 2),
            "units_trend_slope_per_day": round(units_slope, 2),
            "weekday_avg_revenue_inr": round(float(np.mean(wkday["total_revenue_inr"])), 2) if len(wkday) else 0.0,
            "weekend_avg_revenue_inr": round(float(np.mean(wkend["total_revenue_inr"])), 2) if len(wkend) else 0.0,
            "weekday_avg_units": round(float(np.mean(wkday["total_units_sold"])), 2) if len(wkday) else 0.0,
            "weekend_avg_units": round(float(np.mean(wkend["total_units_sold"])), 2) if len(wkend) else 0.0,
        },
    }


def analyze_categories(sales_df: pd.DataFrame) -> dict[str, Any]:
    """E. Compute category-wise revenue, units, share, and wastage."""
    cat_df = (
        sales_df.groupby("category", as_index=False)
        .agg(
            observations=("transaction_id", "count"),
            total_quantity_sold=("quantity", "sum"),
            total_prepared_quantity=("prepared_quantity", "sum"),
            total_unsold_quantity=("unsold_quantity", "sum"),
            total_revenue_inr=("revenue", "sum"),
            unsold_retail_value_inr=("unsold_retail_value", "sum"),
            stockout_risk_observations=("is_stockout_risk", "sum"),
        )
        .sort_values("total_revenue_inr", ascending=False)
        .reset_index(drop=True)
    )
    total_rev = float(cat_df["total_revenue_inr"].sum())
    cat_df["total_revenue_inr"] = cat_df["total_revenue_inr"].round(2)
    cat_df["unsold_retail_value_inr"] = cat_df["unsold_retail_value_inr"].round(2)
    cat_df["revenue_share_pct"] = np.where(
        total_rev > 0, (cat_df["total_revenue_inr"] / total_rev) * 100.0, 0.0
    ).round(2)
    cat_df["waste_rate_pct"] = np.where(
        cat_df["total_prepared_quantity"] > 0,
        (cat_df["total_unsold_quantity"] / cat_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    cat_df["sell_through_rate_pct"] = np.where(
        cat_df["total_prepared_quantity"] > 0,
        (cat_df["total_quantity_sold"] / cat_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)

    highest_cat = cat_df.iloc[0]
    return {
        "category_df": cat_df,
        "highest_revenue_category": str(highest_cat["category"]),
    }


def analyze_wastage(sales_df: pd.DataFrame) -> dict[str, Any]:
    """F. Compute overall and item/time-slot food wastage and stockout risk."""
    total_prepared = int(np.sum(sales_df["prepared_quantity"].to_numpy(dtype=int)))
    total_sold = int(np.sum(sales_df["sold_quantity"].to_numpy(dtype=int)))
    total_unsold = int(np.sum(sales_df["unsold_quantity"].to_numpy(dtype=int)))
    unsold_retail_value = float(np.sum(sales_df["unsold_retail_value"].to_numpy(dtype=float)))
    stockout_obs = int(np.sum(sales_df["is_stockout_risk"].to_numpy(dtype=int)))
    total_obs = int(len(sales_df))

    item_slot_df = (
        sales_df.groupby(["item_id", "item", "category", "time_slot"], as_index=False)
        .agg(
            observations=("transaction_id", "count"),
            total_prepared_quantity=("prepared_quantity", "sum"),
            total_sold_quantity=("sold_quantity", "sum"),
            total_unsold_quantity=("unsold_quantity", "sum"),
            unsold_retail_value_inr=("unsold_retail_value", "sum"),
            stockout_risk_observations=("is_stockout_risk", "sum"),
        )
    )
    item_slot_df["unsold_retail_value_inr"] = item_slot_df["unsold_retail_value_inr"].round(2)
    item_slot_df["waste_rate_pct"] = np.where(
        item_slot_df["total_prepared_quantity"] > 0,
        (item_slot_df["total_unsold_quantity"] / item_slot_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    item_slot_df["sell_through_rate_pct"] = np.where(
        item_slot_df["total_prepared_quantity"] > 0,
        (item_slot_df["total_sold_quantity"] / item_slot_df["total_prepared_quantity"]) * 100.0,
        0.0,
    ).round(2)
    item_slot_df["stockout_risk_rate_pct"] = np.where(
        item_slot_df["observations"] > 0,
        (item_slot_df["stockout_risk_observations"] / item_slot_df["observations"]) * 100.0,
        0.0,
    ).round(2)
    item_slot_df = item_slot_df.sort_values(
        ["total_unsold_quantity", "waste_rate_pct"], ascending=[False, False]
    ).reset_index(drop=True)

    return {
        "summary": {
            "total_observations": total_obs,
            "total_prepared_quantity": total_prepared,
            "total_sold_quantity": total_sold,
            "total_unsold_quantity": total_unsold,
            "overall_waste_rate_pct": _safe_pct(total_unsold, total_prepared),
            "overall_sell_through_rate_pct": _safe_pct(total_sold, total_prepared),
            "estimated_unsold_retail_value_inr": round(unsold_retail_value, 2),
            "stockout_risk_observations": stockout_obs,
            "stockout_risk_rate_pct": _safe_pct(stockout_obs, total_obs),
            "leftover_observations": int(total_obs - stockout_obs),
            "note": (
                "Estimated unsold retail value uses unit selling price, not recipe cost/COGS. "
                "Observations with sold_quantity == prepared_quantity indicate potential demand censoring."
            ),
        },
        "item_slot_df": item_slot_df,
    }


def analyze_feedback(feedback_df: pd.DataFrame, menu_df: pd.DataFrame) -> dict[str, Any]:
    """G. Compute ratings, waiting times, item-level experience, and wait-rating correlation."""
    ratings = feedback_df["rating"].to_numpy(dtype=float)
    waits = feedback_df["wait_minutes"].to_numpy(dtype=float)

    pearson_r = (
        float(np.corrcoef(waits, ratings)[0, 1])
        if len(feedback_df) >= 2 and np.std(waits) > 0 and np.std(ratings) > 0
        else None
    )
    spearman_rho: float | None = None
    if len(feedback_df) >= 2:
        wait_ranks = feedback_df["wait_minutes"].rank(method="average").to_numpy(dtype=float)
        rating_ranks = feedback_df["rating"].rank(method="average").to_numpy(dtype=float)
        if np.std(wait_ranks) > 0 and np.std(rating_ranks) > 0:
            spearman_rho = float(np.corrcoef(wait_ranks, rating_ranks)[0, 1])

    fb_agg = (
        feedback_df.groupby("item_id", as_index=False)
        .agg(
            feedback_count=("feedback_id", "count"),
            avg_rating=("rating", "mean"),
            median_rating=("rating", "median"),
            min_rating=("rating", "min"),
            max_rating=("rating", "max"),
            avg_wait_minutes=("wait_minutes", "mean"),
            median_wait_minutes=("wait_minutes", "median"),
            p90_wait_minutes=("wait_minutes", lambda s: float(np.percentile(s, 90))),
            max_wait_minutes=("wait_minutes", "max"),
        )
    )
    # LEFT JOIN preserves items with zero feedback (e.g., Fruit Bowl)
    fb_item_df = menu_df[["item_id", "item", "category"]].merge(fb_agg, on="item_id", how="left")
    fb_item_df["feedback_count"] = fb_item_df["feedback_count"].fillna(0).astype(int)
    for col in (
        "avg_rating",
        "median_rating",
        "avg_wait_minutes",
        "median_wait_minutes",
        "p90_wait_minutes",
        "max_wait_minutes",
    ):
        fb_item_df[col] = fb_item_df[col].round(2)

    fb_item_df = fb_item_df.sort_values(
        ["feedback_count", "avg_rating", "item"], ascending=[False, False, True]
    ).reset_index(drop=True)

    bucket_order = {"Fast (<=10 min)": 1, "Moderate (11-18 min)": 2, "High (>18 min)": 3}
    bucket_df = (
        feedback_df.groupby("wait_bucket", as_index=False)
        .agg(
            feedback_count=("feedback_id", "count"),
            avg_rating=("rating", "mean"),
            median_rating=("rating", "median"),
            avg_wait_minutes=("wait_minutes", "mean"),
        )
    )
    bucket_df["avg_rating"] = bucket_df["avg_rating"].round(2)
    bucket_df["avg_wait_minutes"] = bucket_df["avg_wait_minutes"].round(2)
    bucket_df["_order"] = bucket_df["wait_bucket"].map(bucket_order).fillna(99)
    bucket_df = bucket_df.sort_values("_order").drop(columns="_order").reset_index(drop=True)

    comment_counts = {
        str(k): int(v) for k, v in feedback_df["comment"].value_counts().items()
    }
    no_feedback_items = fb_item_df.loc[fb_item_df["feedback_count"] == 0, "item"].tolist()

    return {
        "summary": {
            "total_valid_feedback_rows": int(len(feedback_df)),
            "items_with_feedback": int((fb_item_df["feedback_count"] > 0).sum()),
            "items_without_feedback": no_feedback_items,
            "average_rating": round(float(np.mean(ratings)), 2),
            "median_rating": round(float(np.median(ratings)), 2),
            "std_rating": round(float(np.std(ratings, ddof=1)), 2),
            "min_rating": int(np.min(ratings)),
            "max_rating": int(np.max(ratings)),
            "average_wait_minutes": round(float(np.mean(waits)), 2),
            "median_wait_minutes": round(float(np.median(waits)), 2),
            "p75_wait_minutes": round(float(np.percentile(waits, 75)), 2),
            "p90_wait_minutes": round(float(np.percentile(waits, 90)), 2),
            "std_wait_minutes": round(float(np.std(waits, ddof=1)), 2),
            "min_wait_minutes": round(float(np.min(waits)), 2),
            "max_wait_minutes": round(float(np.max(waits)), 2),
            "wait_rating_pearson_r": round(pearson_r, 4) if pearson_r is not None else None,
            "wait_rating_spearman_rho": round(spearman_rho, 4) if spearman_rho is not None else None,
            "comment_counts": comment_counts,
            "exploratory_caveat": (
                "Correlation is exploratory on n=48 feedback rows; feedback lacks time_slot "
                "and transaction_id so it cannot be linked to specific service slots."
            ),
        },
        "item_feedback_df": fb_item_df,
        "wait_bucket_df": bucket_df,
    }


def verify_against_sql(
    db_path: Path | str | None,
    overall: dict[str, Any],
    wastage_summary: dict[str, Any],
    category_df: pd.DataFrame,
    slot_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    feedback_summary: dict[str, Any],
) -> dict[str, Any]:
    """Cross-verify Pandas/NumPy analytical results against direct SQLite queries."""
    checks: dict[str, bool] = {}
    with get_connection(db_path) as conn:
        sql_overall = conn.execute(
            """
            SELECT
                COUNT(*) AS cnt,
                SUM(quantity) AS qty,
                SUM(prepared_quantity) AS prep,
                SUM(prepared_quantity - sold_quantity) AS unsold,
                ROUND(SUM(quantity * unit_price), 2) AS rev
            FROM sales;
            """
        ).fetchone()
        checks["overall_records"] = int(sql_overall["cnt"]) == overall["total_valid_sales_records"]
        checks["overall_quantity"] = int(sql_overall["qty"]) == overall["total_quantity_sold"]
        checks["overall_prepared"] = int(sql_overall["prep"]) == wastage_summary["total_prepared_quantity"]
        checks["overall_unsold"] = int(sql_overall["unsold"]) == wastage_summary["total_unsold_quantity"]
        checks["overall_revenue"] = abs(float(sql_overall["rev"]) - overall["total_revenue_inr"]) < 1e-2

        sql_cats = {
            r["category"]: float(r["rev"])
            for r in conn.execute(
                """
                SELECT m.category, ROUND(SUM(s.quantity * s.unit_price), 2) AS rev
                FROM sales s JOIN menu m ON s.item_id = m.item_id
                GROUP BY m.category;
                """
            ).fetchall()
        }
        checks["category_revenue"] = all(
            abs(sql_cats[row["category"]] - float(row["total_revenue_inr"])) < 1e-2
            for _, row in category_df.iterrows()
        )

        sql_slots = {
            r["time_slot"]: int(r["qty"])
            for r in conn.execute(
                "SELECT time_slot, SUM(quantity) AS qty FROM sales GROUP BY time_slot;"
            ).fetchall()
        }
        checks["time_slot_units"] = all(
            sql_slots[row["time_slot"]] == int(row["total_quantity_sold"])
            for _, row in slot_df.iterrows()
        )

        sql_daily = {
            r["order_date"]: float(r["rev"])
            for r in conn.execute(
                "SELECT order_date, ROUND(SUM(quantity * unit_price), 2) AS rev FROM sales GROUP BY order_date;"
            ).fetchall()
        }
        checks["daily_revenue"] = all(
            abs(sql_daily[row["order_date"]] - float(row["total_revenue_inr"])) < 1e-2
            for _, row in daily_df.iterrows()
        )

        sql_fb = conn.execute(
            "SELECT COUNT(*) AS cnt, ROUND(AVG(rating), 2) AS avg_r, ROUND(AVG(wait_minutes), 2) AS avg_w FROM feedback;"
        ).fetchone()
        checks["feedback_count"] = int(sql_fb["cnt"]) == feedback_summary["total_valid_feedback_rows"]
        checks["feedback_avg_rating"] = abs(float(sql_fb["avg_r"]) - feedback_summary["average_rating"]) < 1e-2
        checks["feedback_avg_wait"] = abs(float(sql_fb["avg_w"]) - feedback_summary["average_wait_minutes"]) < 1e-2

    if not all(checks.values()):
        failed = [k for k, ok in checks.items() if not ok]
        raise AssertionError(f"SQL cross-verification failed for checks: {failed}")

    return {"all_passed": True, "checks": checks}


def run_analysis(db_path: Path | str | None = None, save_outputs: bool = True) -> dict[str, Any]:
    """Execute complete Phase 7 business analytics pipeline and save reports."""
    tables = load_validated_tables(db_path=db_path)
    menu_df = tables["menu"]
    sales_df = tables["sales"]
    feedback_df = tables["feedback"]

    item_res = analyze_items(sales_df, menu_df)
    overall = analyze_overall_sales(sales_df, item_res["item_df"])
    slot_res = analyze_time_slots(sales_df)
    daily_res = analyze_daily(sales_df)
    cat_res = analyze_categories(sales_df)
    waste_res = analyze_wastage(sales_df)
    fb_res = analyze_feedback(feedback_df, menu_df)

    # Anti-fan-out item scorecard: join pre-aggregated item sales + pre-aggregated item feedback
    fb_cols = [
        "item_id",
        "feedback_count",
        "avg_rating",
        "median_rating",
        "avg_wait_minutes",
        "p90_wait_minutes",
    ]
    item_scorecard_df = item_res["item_df"].merge(
        fb_res["item_feedback_df"][fb_cols], on="item_id", how="left"
    )
    if len(item_scorecard_df) != len(menu_df):
        raise AssertionError("Fan-out detected when joining item sales and item feedback!")

    sql_check = verify_against_sql(
        db_path=db_path,
        overall=overall,
        wastage_summary=waste_res["summary"],
        category_df=cat_res["category_df"],
        slot_df=slot_res["slot_df"],
        daily_df=daily_res["daily_df"],
        feedback_summary=fb_res["summary"],
    )

    summary_payload: dict[str, Any] = {
        "generated_at_utc": get_utc_timestamp_iso(),
        "data_source": "database/campus_pulse.db (validated records only)",
        "A_overall_sales": overall,
        "B_item_rankings": {
            "top_5_best_selling_by_units": item_res["top5_df"][
                ["item", "category", "total_quantity_sold", "total_revenue_inr", "sell_through_rate_pct"]
            ].to_dict(orient="records"),
            "bottom_5_slow_moving_by_units": item_res["bottom5_df"][
                ["item", "category", "total_quantity_sold", "total_revenue_inr", "waste_rate_pct"]
            ].to_dict(orient="records"),
        },
        "C_time_slot_analysis": {
            "highest_demand_slot_by_units": slot_res["highest_demand_slot_by_units"],
            "highest_demand_slot_by_revenue": slot_res["highest_demand_slot_by_revenue"],
            "slots": slot_res["slot_df"].to_dict(orient="records"),
        },
        "D_daily_analysis": {
            "highest_sales_day_by_revenue": daily_res["highest_sales_day_by_revenue"],
            "highest_sales_day_by_units": daily_res["highest_sales_day_by_units"],
            "lowest_sales_day_by_revenue": daily_res["lowest_sales_day_by_revenue"],
            "trend_summary": daily_res["trend_summary"],
        },
        "E_category_analysis": {
            "highest_revenue_category": cat_res["highest_revenue_category"],
            "categories": cat_res["category_df"].to_dict(orient="records"),
        },
        "F_food_wastage": waste_res["summary"],
        "G_student_feedback": fb_res["summary"],
        "sql_verification": sql_check,
    }

    if save_outputs:
        ensure_dir(config.REPORTS_DIR)
        save_json(summary_payload, config.ANALYSIS_SUMMARY_JSON_PATH)
        item_scorecard_df.to_csv(config.ITEM_ANALYSIS_CSV_PATH, index=False, encoding="utf-8")
        item_res["top5_df"].to_csv(config.TOP5_ITEMS_CSV_PATH, index=False, encoding="utf-8")
        item_res["bottom5_df"].to_csv(config.BOTTOM5_ITEMS_CSV_PATH, index=False, encoding="utf-8")
        slot_res["slot_df"].to_csv(config.TIME_SLOT_ANALYSIS_CSV_PATH, index=False, encoding="utf-8")
        daily_res["daily_df"].to_csv(config.DAILY_ANALYSIS_CSV_PATH, index=False, encoding="utf-8")
        cat_res["category_df"].to_csv(config.CATEGORY_ANALYSIS_CSV_PATH, index=False, encoding="utf-8")
        waste_res["item_slot_df"].to_csv(config.WASTAGE_ITEM_SLOT_CSV_PATH, index=False, encoding="utf-8")
        fb_res["item_feedback_df"].to_csv(config.FEEDBACK_ITEM_CSV_PATH, index=False, encoding="utf-8")
        fb_res["wait_bucket_df"].to_csv(config.FEEDBACK_WAIT_BUCKETS_CSV_PATH, index=False, encoding="utf-8")
        logger.info("Saved all Phase 7 analytical reports to %s", config.REPORTS_DIR)

    return {
        "summary": summary_payload,
        "item_scorecard_df": item_scorecard_df,
        "top5_df": item_res["top5_df"],
        "bottom5_df": item_res["bottom5_df"],
        "slot_df": slot_res["slot_df"],
        "daily_df": daily_res["daily_df"],
        "category_df": cat_res["category_df"],
        "item_slot_df": waste_res["item_slot_df"],
        "item_feedback_df": fb_res["item_feedback_df"],
        "wait_bucket_df": fb_res["wait_bucket_df"],
    }


def main() -> None:
    """CLI entry point for Phase 7 business analytics."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase7_analysis.log")
    result = run_analysis(save_outputs=True)
    s = result["summary"]

    print("\n=== CAMPUS PULSE – PHASE 7 BUSINESS ANALYTICS RESULTS ===")
    print("\n[A. OVERALL SALES]")
    for k, v in s["A_overall_sales"].items():
        print(f"  {k}: {v}")

    print("\n[B. TOP 5 BEST-SELLING ITEMS (BY UNITS)]")
    for r in s["B_item_rankings"]["top_5_best_selling_by_units"]:
        print(f"  - {r['item']} ({r['category']}): {r['total_quantity_sold']} units | INR {r['total_revenue_inr']:.2f} | sell-through {r['sell_through_rate_pct']}%")

    print("\n[B. BOTTOM 5 SLOW-MOVING ITEMS (BY UNITS)]")
    for r in s["B_item_rankings"]["bottom_5_slow_moving_by_units"]:
        print(f"  - {r['item']} ({r['category']}): {r['total_quantity_sold']} units | INR {r['total_revenue_inr']:.2f} | waste {r['waste_rate_pct']}%")

    print("\n[C. TIME-SLOT ANALYSIS]")
    print(f"  highest_by_units: {s['C_time_slot_analysis']['highest_demand_slot_by_units']}")
    print(f"  highest_by_rev  : {s['C_time_slot_analysis']['highest_demand_slot_by_revenue']}")
    for r in s["C_time_slot_analysis"]["slots"]:
        print(
            f"  - {r['time_slot']:9s}: {r['total_quantity_sold']} units ({r['unit_share_pct']}%) | "
            f"INR {r['total_revenue_inr']:.2f} | unsold {r['total_unsold_quantity']} ({r['waste_rate_pct']}%) | "
            f"stockout-risk {r['stockout_risk_observations']}/{r['observations']}"
        )

    print("\n[D. DAILY ANALYSIS]")
    print(f"  highest_rev_day : {s['D_daily_analysis']['highest_sales_day_by_revenue']}")
    print(f"  highest_qty_day : {s['D_daily_analysis']['highest_sales_day_by_units']}")
    print(f"  trend_summary   : {s['D_daily_analysis']['trend_summary']}")

    print("\n[E. CATEGORY ANALYSIS]")
    print(f"  highest_category: {s['E_category_analysis']['highest_revenue_category']}")
    for r in s["E_category_analysis"]["categories"]:
        print(
            f"  - {r['category']:9s}: INR {r['total_revenue_inr']:.2f} ({r['revenue_share_pct']}%) | "
            f"{r['total_quantity_sold']} units | unsold {r['total_unsold_quantity']} ({r['waste_rate_pct']}%)"
        )

    print("\n[F. FOOD WASTAGE]")
    for k, v in s["F_food_wastage"].items():
        if k != "note":
            print(f"  {k}: {v}")

    print("\n[G. STUDENT FEEDBACK]")
    for k, v in s["G_student_feedback"].items():
        if k != "exploratory_caveat":
            print(f"  {k}: {v}")

    print(f"\n[SQL CROSS-VERIFICATION]: {s['sql_verification']}")


if __name__ == "__main__":
    main()
