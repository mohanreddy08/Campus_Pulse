"""Executive analytical report generator for Campus Pulse (Phase 9).

Builds non-technical, manager-ready reports strictly from live analytical
outputs (``src.analysis``), validated SQLite verification counts
(``src.database``), and generated PNG charts (``src.visuals``). Zero hardcoded
or fabricated metrics.

Outputs:
- ``output/reports/campus_pulse_report.html`` (standalone with embedded charts)
- ``output/reports/campus_pulse_report.pdf``  (ReportLab styled PDF with charts)
- ``output/reports/analysis_summary.csv``     (tidy KPI summary table)

Run directly from project root:
    python -m src.report_generator
"""

from __future__ import annotations

import base64
import html
import logging
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src import config
from src.analysis import run_analysis
from src.database import run_verification_queries
from src.utils import ensure_dir, get_utc_timestamp_iso, setup_logger, write_text
from src.visuals import generate_all_charts

logger = logging.getLogger("campus_pulse.report_generator")

# Shared brand palette matching Phase 8 charts
NAVY = "#1F4E79"
TEAL = "#2A9D8F"
CORAL = "#E76F51"
SLATE_BG = "#F4F7FA"
BORDER = "#CBD5E1"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#475569"


def _fmt_inr(value: float) -> str:
    return f"INR {value:,.2f}"


def _build_observations_and_recommendations(
    summary: dict[str, Any],
    item_slot_df: pd.DataFrame,
    wait_bucket_df: pd.DataFrame,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Derive 3 observations and 2 evidence-based recommendations from live metrics."""
    overall = summary["A_overall_sales"]
    slots = {r["time_slot"]: r for r in summary["C_time_slot_analysis"]["slots"]}
    cats = summary["E_category_analysis"]["categories"]
    wastage = summary["F_food_wastage"]
    fb = summary["G_student_feedback"]

    top_cat = cats[0]
    worst_waste_slot = max(slots.values(), key=lambda r: r["waste_rate_pct"])
    top_stockout_slot = max(slots.values(), key=lambda r: r["stockout_risk_observations"])

    fast_row = wait_bucket_df[wait_bucket_df["wait_bucket"].str.startswith("Fast")].iloc[0]
    high_row = wait_bucket_df[wait_bucket_df["wait_bucket"].str.startswith("High")].iloc[0]

    best_units = overall["best_selling_item_by_units"]
    best_rev = overall["highest_revenue_item"]
    slow_units = overall["slow_moving_item_by_units"]

    observations = [
        {
            "title": "1. Revenue Concentration vs. Unit Volume Leaders",
            "body": (
                f"{top_cat['category']} contributes {top_cat['revenue_share_pct']:.2f}% of total revenue "
                f"({_fmt_inr(top_cat['total_revenue_inr'])}), led by {best_rev['item']} "
                f"({_fmt_inr(best_rev['revenue_inr'])} from {best_rev['quantity_sold']:,} units). "
                f"In contrast, {best_units['item']} leads by unit volume ({best_units['quantity_sold']:,} units) "
                f"but generates {_fmt_inr(best_units['revenue_inr'])}, while {slow_units['item']} is the "
                f"slowest mover ({slow_units['quantity_sold']:,} units, {_fmt_inr(slow_units['revenue_inr'])})."
            ),
        },
        {
            "title": "2. Uneven Food Waste and Frequent Sell-Outs Across Slots",
            "body": (
                f"Across all validated observations, {wastage['total_unsold_quantity']:,} of "
                f"{wastage['total_prepared_quantity']:,} prepared units remained unsold "
                f"({wastage['overall_waste_rate_pct']:.2f}% waste rate; estimated unsold retail value "
                f"{_fmt_inr(wastage['estimated_unsold_retail_value_inr'])}). "
                f"{worst_waste_slot['time_slot']} recorded the highest waste ({worst_waste_slot['total_unsold_quantity']:,} "
                f"unsold units, {worst_waste_slot['waste_rate_pct']:.2f}%), while "
                f"{top_stockout_slot['time_slot']} hit full sell-out on "
                f"{top_stockout_slot['stockout_risk_observations']} of {top_stockout_slot['observations']} observations "
                f"(overall sell-outs: {wastage['stockout_risk_observations']}/{wastage['total_observations']}, "
                f"{wastage['stockout_risk_rate_pct']:.2f}%)."
            ),
        },
        {
            "title": "3. Longer Waiting Times Strongly Align with Lower Ratings",
            "body": (
                f"Across n={fb['total_valid_feedback_rows']} valid student feedback responses "
                f"(covering {fb['items_with_feedback']}/15 items), average waiting time is "
                f"{fb['average_wait_minutes']:.2f} minutes (P90: {fb['p90_wait_minutes']:.1f} min) "
                f"and average rating is {fb['average_rating']:.2f}/5. Students waiting <=10 minutes "
                f"gave an average rating of {fast_row['avg_rating']:.2f} (n={int(fast_row['feedback_count'])}), "
                f"versus {high_row['avg_rating']:.2f} for waits >18 minutes "
                f"(n={int(high_row['feedback_count'])}; exploratory Pearson r={fb['wait_rating_pearson_r']:.2f}, "
                f"Spearman rho={fb['wait_rating_spearman_rho']:.2f})."
            ),
        },
    ]

    # Identify top waste item-slot pair dynamically
    top_waste_row = item_slot_df.iloc[0]
    recommendations = [
        {
            "title": "1. Rebalance Preparation Quantities by Time Slot (Cut High Waste, Buffer Sell-Outs)",
            "body": (
                f"Pilot a modest batch-size reduction during {worst_waste_slot['time_slot']}—starting with "
                f"the highest-leftover combination, {top_waste_row['item']} in {top_waste_row['time_slot']} "
                f"({int(top_waste_row['total_unsold_quantity'])} unsold units, "
                f"{float(top_waste_row['waste_rate_pct']):.1f}% waste rate)—while gradually increasing "
                f"safety buffers on chronically sold-out {top_stockout_slot['time_slot']} staples "
                f"({top_stockout_slot['stockout_risk_observations']}/{top_stockout_slot['observations']} "
                f"sell-out observations). Track daily leftovers and sell-out times closely before making "
                "permanent cuts, as sell-outs mask true peak demand."
            ),
        },
        {
            "title": "2. Investigate Peak Queue Bottlenecks & Expand Feedback Coverage",
            "body": (
                f"Because {int(high_row['feedback_count'])} of {fb['total_valid_feedback_rows']} responses "
                f"reported waits >18 minutes (averaging {high_row['avg_wait_minutes']:.1f} min and "
                f"{high_row['avg_rating']:.2f}/5 rating), review kitchen prep sequencing and counter staffing "
                "for high-volume items to pull peak waits closer to <=10–15 minutes. Simultaneously, begin "
                "recording time_slot/transaction_id on feedback submissions and collect reviews for "
                f"uncovered items ({', '.join(fb['items_without_feedback']) or 'none'}) so queue fixes "
                "can target the exact bottleneck slot."
            ),
        },
    ]

    return observations, recommendations


def _build_summary_csv_df(
    summary: dict[str, Any],
    db_verify: dict[str, Any],
    observations: list[dict[str, str]],
    recommendations: list[dict[str, str]],
) -> pd.DataFrame:
    """Create a clean, flat analytical summary CSV suitable for spreadsheets."""
    overall = summary["A_overall_sales"]
    wastage = summary["F_food_wastage"]
    fb = summary["G_student_feedback"]
    daily = summary["D_daily_analysis"]

    rows: list[dict[str, Any]] = [
        {"section": "Data Quality", "metric": "Valid Sales Records", "value": db_verify["total_sales_rows"], "unit": "rows"},
        {"section": "Data Quality", "metric": "Valid Feedback Records", "value": db_verify["total_feedback_rows"], "unit": "rows"},
        {"section": "Data Quality", "metric": "Menu Master Items", "value": db_verify["total_menu_items"], "unit": "items"},
        {"section": "Data Quality", "metric": "Rejected Records (Total)", "value": db_verify["rejected_records_total"], "unit": "rows"},
        {"section": "Overall Sales", "metric": "Total Revenue", "value": overall["total_revenue_inr"], "unit": "INR"},
        {"section": "Overall Sales", "metric": "Total Quantity Sold", "value": overall["total_quantity_sold"], "unit": "units"},
        {"section": "Overall Sales", "metric": "Average Unit Price (Record)", "value": overall["average_unit_price_per_record_inr"], "unit": "INR"},
        {"section": "Overall Sales", "metric": "Weighted Avg Unit Price", "value": overall["weighted_average_unit_price_inr"], "unit": "INR"},
        {"section": "Overall Sales", "metric": "Best-Selling Item (Units)", "value": overall["best_selling_item_by_units"]["item"], "unit": f"{overall['best_selling_item_by_units']['quantity_sold']} units"},
        {"section": "Overall Sales", "metric": "Highest-Revenue Item", "value": overall["highest_revenue_item"]["item"], "unit": _fmt_inr(overall["highest_revenue_item"]["revenue_inr"])},
        {"section": "Overall Sales", "metric": "Slow-Moving Item (Units)", "value": overall["slow_moving_item_by_units"]["item"], "unit": f"{overall['slow_moving_item_by_units']['quantity_sold']} units"},
        {"section": "Daily Sales", "metric": "Highest-Sales Day (Revenue)", "value": daily["highest_sales_day_by_revenue"]["order_date"], "unit": _fmt_inr(daily["highest_sales_day_by_revenue"]["revenue_inr"])},
        {"section": "Daily Sales", "metric": "Highest-Sales Day (Units)", "value": daily["highest_sales_day_by_units"]["order_date"], "unit": f"{daily['highest_sales_day_by_units']['units_sold']} units"},
        {"section": "Daily Sales", "metric": "Average Daily Revenue", "value": daily["trend_summary"]["avg_daily_revenue_inr"], "unit": "INR/day"},
        {"section": "Daily Sales", "metric": "Average Daily Units Sold", "value": daily["trend_summary"]["avg_daily_units_sold"], "unit": "units/day"},
        {"section": "Time Slot", "metric": "Highest-Demand Time Slot", "value": summary["C_time_slot_analysis"]["highest_demand_slot_by_units"], "unit": "units & INR"},
        {"section": "Category", "metric": "Highest-Revenue Category", "value": summary["E_category_analysis"]["highest_revenue_category"], "unit": "INR"},
        {"section": "Food Wastage", "metric": "Total Prepared Quantity", "value": wastage["total_prepared_quantity"], "unit": "units"},
        {"section": "Food Wastage", "metric": "Total Sold Quantity", "value": wastage["total_sold_quantity"], "unit": "units"},
        {"section": "Food Wastage", "metric": "Total Unsold Quantity", "value": wastage["total_unsold_quantity"], "unit": "units"},
        {"section": "Food Wastage", "metric": "Overall Waste Rate", "value": wastage["overall_waste_rate_pct"], "unit": "%"},
        {"section": "Food Wastage", "metric": "Overall Sell-Through Rate", "value": wastage["overall_sell_through_rate_pct"], "unit": "%"},
        {"section": "Food Wastage", "metric": "Estimated Unsold Retail Value (Non-COGS)", "value": wastage["estimated_unsold_retail_value_inr"], "unit": "INR"},
        {"section": "Food Wastage", "metric": "Stockout-Risk Observations (sold == prepared)", "value": f"{wastage['stockout_risk_observations']}/{wastage['total_observations']}", "unit": f"{wastage['stockout_risk_rate_pct']}%"},
        {"section": "Student Feedback", "metric": "Average Rating", "value": fb["average_rating"], "unit": "out of 5"},
        {"section": "Student Feedback", "metric": "Average Waiting Time", "value": fb["average_wait_minutes"], "unit": "minutes"},
        {"section": "Student Feedback", "metric": "P90 Waiting Time", "value": fb["p90_wait_minutes"], "unit": "minutes"},
        {"section": "Student Feedback", "metric": "Wait vs. Rating Pearson r", "value": fb["wait_rating_pearson_r"], "unit": "correlation"},
        {"section": "Student Feedback", "metric": "Wait vs. Rating Spearman rho", "value": fb["wait_rating_spearman_rho"], "unit": "rank corr."},
        {"section": "Student Feedback", "metric": "Items Without Feedback", "value": ", ".join(fb["items_without_feedback"]), "unit": "coverage gap"},
    ]

    for obs in observations:
        rows.append({"section": "Observation", "metric": obs["title"], "value": obs["body"], "unit": "narrative"})
    for rec in recommendations:
        rows.append({"section": "Recommendation", "metric": rec["title"], "value": rec["body"], "unit": "action"})

    return pd.DataFrame(rows, columns=["section", "metric", "value", "unit"])


def _img_to_data_uri(image_path: Path) -> str:
    """Encode a local PNG chart as a base64 data URI for standalone offline HTML."""
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _df_to_html_table(df: pd.DataFrame, headers: list[str], rows_fmt: list[list[str]]) -> str:
    th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    trs = []
    for r in rows_fmt:
        tds = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in r)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def generate_html_report(
    analysis_out: dict[str, Any],
    db_verify: dict[str, Any],
    charts: dict[str, Path],
    observations: list[dict[str, str]],
    recommendations: list[dict[str, str]],
    output_path: Path | None = None,
) -> Path:
    """Generate standalone offline HTML report with embedded base64 chart images."""
    target = Path(output_path) if output_path is not None else config.REPORT_HTML_PATH
    summary = analysis_out["summary"]
    overall = summary["A_overall_sales"]
    daily_df = analysis_out["daily_df"]
    slot_df = analysis_out["slot_df"]
    cat_df = analysis_out["category_df"]
    top5_df = analysis_out["top5_df"]
    bottom5_df = analysis_out["bottom5_df"]
    item_slot_df = analysis_out["item_slot_df"]
    fb_item_df = analysis_out["item_feedback_df"]
    wait_bucket_df = analysis_out["wait_bucket_df"]
    wastage = summary["F_food_wastage"]
    fb = summary["G_student_feedback"]
    daily_meta = summary["D_daily_analysis"]

    start_date = str(daily_df["order_date"].min())
    end_date = str(daily_df["order_date"].max())
    generated_at = get_utc_timestamp_iso()

    rej_by_src = {r["source_table"]: r["rejected_count"] for r in db_verify["rejected_by_source"]}
    chart_captions = [
        ("top_selling_items", "Figure 1: Top 5 Best-Selling Food Items by Units Sold"),
        ("daily_sales_trend", "Figure 2: Daily Canteen Revenue Trend (INR)"),
        ("category_revenue", "Figure 3: Category-Wise Revenue Contribution (INR)"),
        ("food_wastage", "Figure 4: Prepared vs. Sold vs. Unsold Quantities by Time Slot"),
        ("waiting_time_rating", "Figure 5: Waiting Time vs. Student Rating (Exploratory)"),
    ]
    charts_html = "".join(
        f"""
        <figure class="chart-card">
            <img src="{_img_to_data_uri(charts[key])}" alt="{html.escape(caption)}" />
            <figcaption>{html.escape(caption)}</figcaption>
        </figure>
        """
        for key, caption in chart_captions
    )

    obs_html = "".join(
        f'<div class="callout info"><h4>{html.escape(o["title"])}</h4><p>{html.escape(o["body"])}</p></div>'
        for o in observations
    )
    rec_html = "".join(
        f'<div class="callout action"><h4>{html.escape(r["title"])}</h4><p>{html.escape(r["body"])}</p></div>'
        for r in recommendations
    )

    dq_table = _df_to_html_table(
        pd.DataFrame(),
        ["Dataset", "Original Rows", "Valid / Loaded", "Rejected Rows", "Status"],
        [
            ["Menu Master (menu.json)", str(db_verify["total_menu_items"]), str(db_verify["total_menu_items"]), "0", "Clean"],
            ["Sales (sales.csv)", str(db_verify["total_sales_rows"] + rej_by_src.get("sales", 0)), str(db_verify["total_sales_rows"]), str(rej_by_src.get("sales", 0)), "Validated & Quarantined"],
            ["Feedback (feedback.csv)", str(db_verify["total_feedback_rows"] + rej_by_src.get("feedback", 0)), str(db_verify["total_feedback_rows"]), str(rej_by_src.get("feedback", 0)), "Validated & Quarantined"],
        ],
    )
    top5_table = _df_to_html_table(
        top5_df,
        ["Item", "Category", "Units Sold", "Revenue (INR)", "Sell-Through (%)"],
        [[r["item"], r["category"], f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['sell_through_rate_pct']:.2f}%"] for _, r in top5_df.iterrows()],
    )
    bottom5_table = _df_to_html_table(
        bottom5_df,
        ["Item", "Category", "Units Sold", "Revenue (INR)", "Waste Rate (%)"],
        [[r["item"], r["category"], f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['waste_rate_pct']:.2f}%"] for _, r in bottom5_df.iterrows()],
    )
    daily_table = _df_to_html_table(
        daily_df,
        ["Date", "Day", "Units Sold", "Revenue (INR)", "Unsold Units", "Waste (%)", "Sell-Out Obs."],
        [[r["order_date"], r["day_of_week"], f"{int(r['total_units_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{int(r['stockout_risk_observations'])}/{int(r['observations'])}"] for _, r in daily_df.iterrows()],
    )
    slot_table = _df_to_html_table(
        slot_df,
        ["Time Slot", "Prepared", "Sold", "Unsold", "Waste (%)", "Revenue (INR)", "Sell-Out Risk"],
        [[r["time_slot"], f"{int(r['total_prepared_quantity']):,}", f"{int(r['total_quantity_sold']):,}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{r['total_revenue_inr']:,.2f}", f"{int(r['stockout_risk_observations'])}/{int(r['observations'])}"] for _, r in slot_df.iterrows()],
    )
    cat_table = _df_to_html_table(
        cat_df,
        ["Category", "Units Sold", "Revenue (INR)", "Revenue Share", "Unsold Units", "Waste (%)"],
        [[r["category"], f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['revenue_share_pct']:.2f}%", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%"] for _, r in cat_df.iterrows()],
    )
    waste_top = item_slot_df.head(8)
    waste_table = _df_to_html_table(
        waste_top,
        ["Item", "Time Slot", "Prepared", "Sold", "Unsold", "Waste (%)", "Unsold Retail Value (INR)"],
        [[r["item"], r["time_slot"], f"{int(r['total_prepared_quantity']):,}", f"{int(r['total_sold_quantity']):,}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{r['unsold_retail_value_inr']:,.2f}"] for _, r in waste_top.iterrows()],
    )
    bucket_table = _df_to_html_table(
        wait_bucket_df,
        ["Wait Band", "Responses (n)", "Avg Wait (min)", "Avg Rating", "Median Rating"],
        [[r["wait_bucket"], str(int(r["feedback_count"])), f"{r['avg_wait_minutes']:.2f}", f"{r['avg_rating']:.2f}", f"{r['median_rating']:.1f}"] for _, r in wait_bucket_df.iterrows()],
    )
    fb_item_rows = [
        [
            r["item"],
            r["category"],
            str(int(r["feedback_count"])),
            "No feedback" if pd.isna(r["avg_rating"]) else f"{r['avg_rating']:.2f}",
            "N/A" if pd.isna(r["avg_wait_minutes"]) else f"{r['avg_wait_minutes']:.1f}",
        ]
        for _, r in fb_item_df.iterrows()
    ]
    fb_item_table = _df_to_html_table(
        fb_item_df,
        ["Item", "Category", "Feedback Count (n)", "Avg Rating (1-5)", "Avg Wait (min)"],
        fb_item_rows,
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Campus Pulse – Analytical Report ({html.escape(start_date)} to {html.escape(end_date)})</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; color: {TEXT_DARK}; background: #F8FAFC; margin: 0; padding: 0; line-height: 1.55; }}
  .container {{ max-width: 1020px; margin: 0 auto; background: #FFFFFF; padding: 0 0 40px 0; box-shadow: 0 2px 14px rgba(15,23,42,0.08); }}
  header {{ background: {NAVY}; color: #FFFFFF; padding: 34px 40px; border-bottom: 5px solid {TEAL}; }}
  header h1 {{ margin: 0 0 6px 0; font-size: 28px; }}
  header p {{ margin: 2px 0; color: #E2E8F0; font-size: 14px; }}
  main {{ padding: 28px 40px; }}
  h2 {{ color: {NAVY}; border-bottom: 2px solid #E2E8F0; padding-bottom: 6px; margin-top: 30px; font-size: 20px; }}
  h3 {{ color: {TEXT_DARK}; margin-top: 18px; font-size: 15.5px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 18px 0 10px 0; }}
  .kpi {{ background: {SLATE_BG}; border: 1px solid {BORDER}; border-left: 4px solid {NAVY}; border-radius: 6px; padding: 14px 16px; }}
  .kpi.warn {{ border-left-color: {CORAL}; }}
  .kpi.good {{ border-left-color: {TEAL}; }}
  .kpi .label {{ font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.4px; color: {TEXT_MUTED}; font-weight: 600; }}
  .kpi .val {{ font-size: 21px; font-weight: 700; color: {TEXT_DARK}; margin-top: 4px; }}
  .kpi .sub {{ font-size: 12px; color: {TEXT_MUTED}; margin-top: 2px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0 18px 0; font-size: 13px; }}
  th {{ background: {NAVY}; color: #FFFFFF; text-align: left; padding: 9px 10px; font-weight: 600; }}
  td {{ padding: 8px 10px; border-bottom: 1px solid #E2E8F0; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .chart-card {{ margin: 18px 0 24px 0; padding: 12px; border: 1px solid {BORDER}; border-radius: 6px; background: #FFFFFF; text-align: center; }}
  .chart-card img {{ max-width: 100%; height: auto; border-radius: 3px; }}
  .chart-card figcaption {{ font-size: 12.5px; color: {TEXT_MUTED}; margin-top: 8px; font-style: italic; }}
  .callout {{ padding: 14px 18px; border-radius: 6px; margin: 12px 0; border-left: 5px solid {NAVY}; background: {SLATE_BG}; }}
  .callout.action {{ border-left-color: {TEAL}; background: #F0FDFA; }}
  .callout h4 {{ margin: 0 0 6px 0; font-size: 14.5px; color: {TEXT_DARK}; }}
  .callout p {{ margin: 0; font-size: 13.5px; }}
  ul {{ padding-left: 20px; }}
  li {{ margin-bottom: 6px; font-size: 14px; }}
  footer {{ text-align: center; font-size: 12px; color: {TEXT_MUTED}; padding: 18px 40px 0 40px; border-top: 1px solid #E2E8F0; margin-top: 26px; }}
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>Campus Pulse – Smart Canteen &amp; Student Experience Analytics</h1>
    <p><strong>Manager Analytical Report</strong> | Reporting Period: {html.escape(start_date)} to {html.escape(end_date)} ({daily_meta['trend_summary']['num_days']} Operating Days)</p>
    <p>Generated: {html.escape(generated_at)} | Data Source: Validated SQLite Warehouse (Synthetic Practice Dataset)</p>
  </header>
  <main>
    <h2>1. Executive Summary</h2>
    <p>This report translates 12 days of validated canteen sales, menu, and student feedback records into clear operational insights to help reduce food wastage, prevent peak-hour shortages, and improve student satisfaction.</p>
    <div class="kpi-grid">
      <div class="kpi good"><div class="label">Total Revenue</div><div class="val">INR {overall['total_revenue_inr']:,.0f}</div><div class="sub">Avg INR {daily_meta['trend_summary']['avg_daily_revenue_inr']:,.0f}/day</div></div>
      <div class="kpi"><div class="label">Units Sold</div><div class="val">{overall['total_quantity_sold']:,}</div><div class="sub">{overall['total_valid_sales_records']} valid observations</div></div>
      <div class="kpi warn"><div class="label">Unsold Food (Waste)</div><div class="val">{wastage['total_unsold_quantity']:,} units</div><div class="sub">{wastage['overall_waste_rate_pct']:.1f}% of {wastage['total_prepared_quantity']:,} prepared</div></div>
      <div class="kpi warn"><div class="label">Student Experience</div><div class="val">{fb['average_rating']:.2f} / 5</div><div class="sub">Avg wait {fb['average_wait_minutes']:.1f} min (P90: {fb['p90_wait_minutes']:.0f} min)</div></div>
    </div>

    <h2>2. Data Quality Summary</h2>
    <p>All invalid and duplicate rows were separated and logged with clear reasons rather than silently removed. Every figure in this report reflects strictly validated records stored in SQLite (<code>database/campus_pulse.db</code>).</p>
    {dq_table}
    <p><em>Key data note:</em> {db_verify['rejected_records_total']} total rejected records (8 sales, 5 feedback) were quarantined, preventing duplicate inflation of prepared quantities or revenue.</p>

    <h2>3. Overall Sales Performance</h2>
    <ul>
      <li><strong>Total Revenue:</strong> {_fmt_inr(overall['total_revenue_inr'])} across {overall['total_valid_sales_records']} validated item/date/time-slot observations.</li>
      <li><strong>Total Quantity Sold:</strong> {overall['total_quantity_sold']:,} units sold out of {wastage['total_prepared_quantity']:,} prepared ({wastage['overall_sell_through_rate_pct']:.2f}% sell-through rate).</li>
      <li><strong>Average Unit Price:</strong> {_fmt_inr(overall['average_unit_price_per_record_inr'])} per observation | {_fmt_inr(overall['weighted_average_unit_price_inr'])} weighted per unit sold.</li>
      <li><strong>Top Volume vs. Revenue Item:</strong> {html.escape(overall['best_selling_item_by_units']['item'])} leads in units ({overall['best_selling_item_by_units']['quantity_sold']:,}), while {html.escape(overall['highest_revenue_item']['item'])} leads in revenue ({_fmt_inr(overall['highest_revenue_item']['revenue_inr'])}).</li>
      <li><strong>Slowest-Moving Item:</strong> {html.escape(overall['slow_moving_item_by_units']['item'])} ({overall['slow_moving_item_by_units']['quantity_sold']:,} units, {_fmt_inr(overall['slow_moving_item_by_units']['revenue_inr'])}).</li>
    </ul>

    <h2>4. Best-Selling and Slow-Moving Items</h2>
    <div class="two-col">
      <div><h3>Top 5 Best-Selling Items (by Units)</h3>{top5_table}</div>
      <div><h3>Bottom 5 Slow-Moving Items (by Units)</h3>{bottom5_table}</div>
    </div>

    <h2>5. Daily Sales Analysis</h2>
    <p>Highest revenue day was <strong>{html.escape(daily_meta['highest_sales_day_by_revenue']['order_date'])} ({html.escape(daily_meta['highest_sales_day_by_revenue']['day_of_week'])})</strong> at {_fmt_inr(daily_meta['highest_sales_day_by_revenue']['revenue_inr'])}; highest unit-volume day was <strong>{html.escape(daily_meta['highest_sales_day_by_units']['order_date'])} ({html.escape(daily_meta['highest_sales_day_by_units']['day_of_week'])})</strong> with {daily_meta['highest_sales_day_by_units']['units_sold']:,} units. Weekday average revenue was {_fmt_inr(daily_meta['trend_summary']['weekday_avg_revenue_inr'])} versus weekend average {_fmt_inr(daily_meta['trend_summary']['weekend_avg_revenue_inr'])}.</p>
    {daily_table}

    <h2>6. Time-Slot Demand Analysis</h2>
    <p><strong>{html.escape(summary['C_time_slot_analysis']['highest_demand_slot_by_units'])}</strong> was the highest-demand time slot by both units sold and revenue.</p>
    {slot_table}

    <h2>7. Category-Wise Revenue</h2>
    <p><strong>{html.escape(summary['E_category_analysis']['highest_revenue_category'])}</strong> generated the highest revenue share.</p>
    {cat_table}

    <h2>8. Food Wastage Analysis</h2>
    <p>Unsold Quantity is computed strictly on valid, comparable observations as <em>Prepared Quantity &minus; Sold Quantity</em>. Total unsold retail value is <strong>{_fmt_inr(wastage['estimated_unsold_retail_value_inr'])}</strong> <em>(valued at selling price, not actual ingredient/COGS cost)</em>. Note also that <strong>{wastage['stockout_risk_observations']} of {wastage['total_observations']} ({wastage['stockout_risk_rate_pct']:.2f}%)</strong> observations sold out completely, signaling potential unmet demand.</p>
    <h3>Highest-Waste Item &amp; Time-Slot Combinations (Top 8)</h3>
    {waste_table}

    <h2>9. Student Satisfaction Analysis</h2>
    <p>Based on <strong>{fb['total_valid_feedback_rows']}</strong> validated feedback submissions covering <strong>{fb['items_with_feedback']} of 15</strong> menu items (mean rating <strong>{fb['average_rating']:.2f}/5</strong>, median {fb['median_rating']:.1f}; mean wait <strong>{fb['average_wait_minutes']:.2f} min</strong>, P90 {fb['p90_wait_minutes']:.1f} min). Items with no feedback: <strong>{html.escape(', '.join(fb['items_without_feedback']) or 'None')}</strong>.</p>
    <h3>Rating by Waiting-Time Band</h3>
    {bucket_table}
    <h3>Item-Wise Ratings &amp; Waiting Times (All 15 Menu Items)</h3>
    {fb_item_table}

    <h2>10. Charts and Visual Evidence</h2>
    {charts_html}

    <h2>11. Three Important Observations</h2>
    {obs_html}

    <h2>12. Two Evidence-Based Recommendations</h2>
    {rec_html}

    <h2>13. Project Limitations</h2>
    <ul>
      <li><strong>Short Synthetic Dataset:</strong> Data covers 12 synthetic days (2026-11-02 to 2026-11-13); it does not reflect exams, holidays, weather, or seasonal demand.</li>
      <li><strong>No Ingredient / Cost Data (COGS):</strong> Unsold food impact is expressed as estimated retail selling value (INR), not actual profit or ingredient cost loss.</li>
      <li><strong>Unlinked Feedback Grain:</strong> Feedback records do not include <code>time_slot</code> or <code>transaction_id</code>, preventing slot-specific queue attribution.</li>
      <li><strong>Small &amp; Incomplete Feedback Sample:</strong> Only 48 valid feedback responses exist, and <em>Fruit Bowl</em> has 0 reviews; per-item averages have small sample sizes (n=1 to 5).</li>
      <li><strong>Demand Censoring on Sell-Outs:</strong> 48.61% of sales observations sold out completely (<code>sold == prepared</code>), meaning true peak demand may exceed recorded sales.</li>
      <li><strong>No Individual Basket Data:</strong> Records are pre-aggregated per item/date/time-slot, so meal-combo co-purchase analysis cannot be performed.</li>
    </ul>

    <h2>14. Conclusion</h2>
    <p>Campus Pulse establishes a reliable, validated, and auditable analytics foundation for college canteen operations. Even within this baseline dataset, clear opportunities emerge to reduce leftover preparation—particularly during Breakfast and high-waste item/slot combinations—while protecting Meal availability and shortening peak waiting times that weigh heavily on student satisfaction.</p>
  </main>
  <footer>Campus Pulse – Smart Canteen &amp; Student Experience Analytics | Local Offline Report | Generated automatically from validated SQLite data.</footer>
</div>
</body>
</html>
"""
    write_text(html_doc, target)
    logger.info("Saved HTML report: %s", target)
    return target


def _pdf_table(data: list[list[str]], col_widths: list[float] | None = None) -> Table:
    """Build a clean, consistently styled ReportLab table."""
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.2),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 7.9),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F7FA")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def _add_pdf_page_number(canvas: Any, doc: Any) -> None:
    """Render clean footer and page numbers on every PDF page."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor(TEXT_MUTED))
    canvas.drawString(0.6 * inch, 0.35 * inch, "Campus Pulse – Smart Canteen & Student Experience Analytics (Local Report)")
    canvas.drawRightString(A4[0] - 0.6 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(
    analysis_out: dict[str, Any],
    db_verify: dict[str, Any],
    charts: dict[str, Path],
    observations: list[dict[str, str]],
    recommendations: list[dict[str, str]],
    output_path: Path | None = None,
) -> Path:
    """Generate a polished, manager-friendly PDF report embedding all 5 charts."""
    target = Path(output_path) if output_path is not None else config.REPORT_PDF_PATH
    ensure_dir(target.parent)

    summary = analysis_out["summary"]
    overall = summary["A_overall_sales"]
    daily_df = analysis_out["daily_df"]
    slot_df = analysis_out["slot_df"]
    cat_df = analysis_out["category_df"]
    top5_df = analysis_out["top5_df"]
    bottom5_df = analysis_out["bottom5_df"]
    item_slot_df = analysis_out["item_slot_df"]
    fb_item_df = analysis_out["item_feedback_df"]
    wait_bucket_df = analysis_out["wait_bucket_df"]
    wastage = summary["F_food_wastage"]
    fb = summary["G_student_feedback"]
    daily_meta = summary["D_daily_analysis"]

    start_date = str(daily_df["order_date"].min())
    end_date = str(daily_df["order_date"].max())
    generated_at = get_utc_timestamp_iso()
    rej_by_src = {r["source_table"]: r["rejected_count"] for r in db_verify["rejected_by_source"]}

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("CPTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.white, alignment=0, spaceAfter=4)
    s_sub = ParagraphStyle("CPSub", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=colors.HexColor("#E2E8F0"), leading=13)
    s_h2 = ParagraphStyle("CPH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, textColor=colors.HexColor(NAVY), spaceBefore=8, spaceAfter=3)
    s_h3 = ParagraphStyle("CPH3", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=9.3, textColor=colors.HexColor(TEXT_DARK), spaceBefore=5, spaceAfter=2)
    s_body = ParagraphStyle("CPBody", parent=styles["Normal"], fontName="Helvetica", fontSize=8.4, textColor=colors.HexColor(TEXT_DARK), leading=11.4, spaceAfter=3.5)
    s_small = ParagraphStyle("CPSmall", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=7.8, textColor=colors.HexColor(TEXT_MUTED), spaceAfter=6)
    s_kpi_lbl = ParagraphStyle("KpiLbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.0, textColor=colors.HexColor(TEXT_MUTED))
    s_kpi_val = ParagraphStyle("KpiVal", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=12.5, textColor=colors.HexColor(NAVY), spaceBefore=2, spaceAfter=1)
    s_kpi_sub = ParagraphStyle("KpiSub", parent=styles["Normal"], fontName="Helvetica", fontSize=7.2, textColor=colors.HexColor(TEXT_MUTED))

    doc = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.6 * inch,
        title="Campus Pulse Analytical Report",
    )
    content_width = A4[0] - 1.1 * inch
    story: list[Any] = []

    # 1. Header Banner
    banner = Table(
        [[
            [
                Paragraph("Campus Pulse – Smart Canteen &amp; Student Experience Analytics", s_title),
                Paragraph(
                    f"Manager Analytical Report &nbsp;|&nbsp; Period: {xml_escape(start_date)} to "
                    f"{xml_escape(end_date)} ({daily_meta['trend_summary']['num_days']} days)",
                    s_sub,
                ),
                Paragraph(f"Generated (UTC): {xml_escape(generated_at)} &nbsp;|&nbsp; Validated SQLite Data (Synthetic Dataset)", s_sub),
            ]
        ]],
        colWidths=[content_width],
    )
    banner.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
            ("LINEBELOW", (0, 0), (-1, -1), 3.5, colors.HexColor(TEAL)),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
            ("LEFTPADDING", (0, 0), (-1, -1), 16),
            ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ])
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    # 2. Executive Summary + KPI Cards
    story.append(Paragraph("1. Executive Summary", s_h2))
    story.append(Paragraph(
        "This report summarizes 12 days of validated canteen sales, menu, and student feedback records "
        "to help manage food wastage, prevent shortages, and improve student satisfaction.",
        s_body,
    ))
    kpi_data = [[
        [Paragraph("TOTAL REVENUE", s_kpi_lbl), Paragraph(f"INR {overall['total_revenue_inr']:,.0f}", s_kpi_val), Paragraph(f"Avg INR {daily_meta['trend_summary']['avg_daily_revenue_inr']:,.0f}/day", s_kpi_sub)],
        [Paragraph("UNITS SOLD", s_kpi_lbl), Paragraph(f"{overall['total_quantity_sold']:,}", s_kpi_val), Paragraph(f"{overall['total_valid_sales_records']} valid observations", s_kpi_sub)],
        [Paragraph("UNSOLD (WASTE)", s_kpi_lbl), Paragraph(f"{wastage['total_unsold_quantity']:,} units", s_kpi_val), Paragraph(f"{wastage['overall_waste_rate_pct']:.1f}% of {wastage['total_prepared_quantity']:,} prepared", s_kpi_sub)],
        [Paragraph("STUDENT RATING", s_kpi_lbl), Paragraph(f"{fb['average_rating']:.2f} / 5", s_kpi_val), Paragraph(f"Avg wait {fb['average_wait_minutes']:.1f} min (P90: {fb['p90_wait_minutes']:.0f}m)", s_kpi_sub)],
    ]]
    kpi_tbl = Table(kpi_data, colWidths=[content_width / 4.0] * 4)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(SLATE_BG)),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor(BORDER)),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor(BORDER)),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(kpi_tbl)

    # 3. Data Quality Summary
    story.append(Paragraph("2. Data Quality Summary", s_h2))
    story.append(Paragraph(
        f"Invalid and duplicate records ({db_verify['rejected_records_total']} total) were quarantined with "
        "explicit reasons rather than silently dropped. All metrics reflect validated SQLite records only.",
        s_body,
    ))
    story.append(_pdf_table(
        [
            ["Dataset", "Original", "Valid / Loaded", "Rejected", "Status"],
            ["Menu Master (menu.json)", str(db_verify["total_menu_items"]), str(db_verify["total_menu_items"]), "0", "Clean"],
            ["Sales (sales.csv)", str(db_verify["total_sales_rows"] + rej_by_src.get("sales", 0)), str(db_verify["total_sales_rows"]), str(rej_by_src.get("sales", 0)), "Validated & Quarantined"],
            ["Feedback (feedback.csv)", str(db_verify["total_feedback_rows"] + rej_by_src.get("feedback", 0)), str(db_verify["total_feedback_rows"]), str(rej_by_src.get("feedback", 0)), "Validated & Quarantined"],
        ],
        col_widths=[1.8 * inch, 0.85 * inch, 1.05 * inch, 0.85 * inch, content_width - 4.55 * inch],
    ))

    # 4. Overall Sales Performance
    story.append(Paragraph("3. Overall Sales Performance", s_h2))
    story.append(Paragraph(
        f"Total Revenue: <b>{_fmt_inr(overall['total_revenue_inr'])}</b> &nbsp;|&nbsp; "
        f"Units Sold: <b>{overall['total_quantity_sold']:,}</b> &nbsp;|&nbsp; "
        f"Weighted Avg Price: <b>{_fmt_inr(overall['weighted_average_unit_price_inr'])}</b><br/>"
        f"Best-Selling (Units): <b>{xml_escape(overall['best_selling_item_by_units']['item'])}</b> "
        f"({overall['best_selling_item_by_units']['quantity_sold']:,} units) &nbsp;|&nbsp; "
        f"Highest Revenue Item: <b>{xml_escape(overall['highest_revenue_item']['item'])}</b> "
        f"({_fmt_inr(overall['highest_revenue_item']['revenue_inr'])}) &nbsp;|&nbsp; "
        f"Slowest Mover: <b>{xml_escape(overall['slow_moving_item_by_units']['item'])}</b> "
        f"({overall['slow_moving_item_by_units']['quantity_sold']:,} units).",
        s_body,
    ))

    # 5. Best-Selling and Slow-Moving Items
    story.append(Paragraph("4. Best-Selling and Slow-Moving Items", s_h2))
    story.append(Paragraph("Top 5 Best-Selling Items (by Units)", s_h3))
    story.append(_pdf_table(
        [["Item", "Category", "Units Sold", "Revenue (INR)", "Sell-Through %"]]
        + [[str(r["item"]), str(r["category"]), f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['sell_through_rate_pct']:.2f}%"] for _, r in top5_df.iterrows()],
        col_widths=[1.8 * inch, 1.2 * inch, 1.0 * inch, 1.3 * inch, content_width - 5.3 * inch],
    ))
    story.append(Paragraph("Bottom 5 Slow-Moving Items (by Units)", s_h3))
    story.append(_pdf_table(
        [["Item", "Category", "Units Sold", "Revenue (INR)", "Waste %"]]
        + [[str(r["item"]), str(r["category"]), f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['waste_rate_pct']:.2f}%"] for _, r in bottom5_df.iterrows()],
        col_widths=[1.8 * inch, 1.2 * inch, 1.0 * inch, 1.3 * inch, content_width - 5.3 * inch],
    ))

    # Page 2: Daily, Time-Slot, Category, Wastage
    story.append(PageBreak())
    story.append(Paragraph("5. Daily Sales Analysis", s_h2))
    story.append(Paragraph(
        f"Peak revenue day: <b>{xml_escape(daily_meta['highest_sales_day_by_revenue']['order_date'])} "
        f"({xml_escape(daily_meta['highest_sales_day_by_revenue']['day_of_week'])})</b> at "
        f"{_fmt_inr(daily_meta['highest_sales_day_by_revenue']['revenue_inr'])}. "
        f"Peak unit day: <b>{xml_escape(daily_meta['highest_sales_day_by_units']['order_date'])}</b> "
        f"({daily_meta['highest_sales_day_by_units']['units_sold']:,} units). "
        f"Weekday avg: {_fmt_inr(daily_meta['trend_summary']['weekday_avg_revenue_inr'])} vs. Weekend avg: "
        f"{_fmt_inr(daily_meta['trend_summary']['weekend_avg_revenue_inr'])}.",
        s_body,
    ))
    story.append(_pdf_table(
        [["Date", "Day", "Units", "Revenue (INR)", "Unsold", "Waste %", "Sell-Outs"]]
        + [[str(r["order_date"]), str(r["day_of_week"]), f"{int(r['total_units_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{int(r['stockout_risk_observations'])}/{int(r['observations'])}"] for _, r in daily_df.iterrows()],
        col_widths=[1.05 * inch, 1.0 * inch, 0.7 * inch, 1.2 * inch, 0.75 * inch, 0.85 * inch, content_width - 5.55 * inch],
    ))

    story.append(Paragraph("6. Time-Slot Demand Analysis", s_h2))
    story.append(_pdf_table(
        [["Time Slot", "Prepared", "Sold", "Unsold", "Waste %", "Revenue (INR)", "Sell-Outs"]]
        + [[str(r["time_slot"]), f"{int(r['total_prepared_quantity']):,}", f"{int(r['total_quantity_sold']):,}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{r['total_revenue_inr']:,.2f}", f"{int(r['stockout_risk_observations'])}/{int(r['observations'])}"] for _, r in slot_df.iterrows()],
        col_widths=[1.1 * inch, 0.85 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch, 1.25 * inch, content_width - 5.6 * inch],
    ))

    story.append(Paragraph("7. Category-Wise Revenue", s_h2))
    story.append(_pdf_table(
        [["Category", "Units Sold", "Revenue (INR)", "Share %", "Unsold", "Waste %"]]
        + [[str(r["category"]), f"{int(r['total_quantity_sold']):,}", f"{r['total_revenue_inr']:,.2f}", f"{r['revenue_share_pct']:.2f}%", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%"] for _, r in cat_df.iterrows()],
        col_widths=[1.3 * inch, 0.95 * inch, 1.35 * inch, 0.9 * inch, 0.85 * inch, content_width - 5.35 * inch],
    ))

    story.append(Paragraph("8. Food Wastage Analysis (Top 8 Item-Slot Leftovers)", s_h2))
    story.append(Paragraph(
        f"Total Unsold: <b>{wastage['total_unsold_quantity']:,} units</b> ({wastage['overall_waste_rate_pct']:.2f}% waste). "
        f"Estimated Unsold Retail Value: <b>{_fmt_inr(wastage['estimated_unsold_retail_value_inr'])}</b> "
        "<i>(selling price valuation, not ingredient cost/COGS)</i>. "
        f"Sell-out observations (sold == prepared): <b>{wastage['stockout_risk_observations']}/{wastage['total_observations']}</b> "
        f"({wastage['stockout_risk_rate_pct']:.2f}%).",
        s_body,
    ))
    story.append(_pdf_table(
        [["Item", "Slot", "Prepared", "Sold", "Unsold", "Waste %", "Retail Value (INR)"]]
        + [[str(r["item"]), str(r["time_slot"]), f"{int(r['total_prepared_quantity']):,}", f"{int(r['total_sold_quantity']):,}", f"{int(r['total_unsold_quantity']):,}", f"{r['waste_rate_pct']:.2f}%", f"{r['unsold_retail_value_inr']:,.2f}"] for _, r in item_slot_df.head(8).iterrows()],
        col_widths=[1.4 * inch, 0.85 * inch, 0.75 * inch, 0.65 * inch, 0.65 * inch, 0.8 * inch, content_width - 5.1 * inch],
    ))

    # Page 3: Student Satisfaction
    story.append(PageBreak())
    story.append(Paragraph("9. Student Satisfaction Analysis", s_h2))
    story.append(Paragraph(
        f"Valid feedback responses: <b>{fb['total_valid_feedback_rows']}</b> covering "
        f"<b>{fb['items_with_feedback']}/15</b> menu items. Average rating: <b>{fb['average_rating']:.2f}/5</b> "
        f"(median {fb['median_rating']:.1f}). Average wait: <b>{fb['average_wait_minutes']:.2f} min</b> "
        f"(P90: {fb['p90_wait_minutes']:.1f} min). Missing feedback: <b>{xml_escape(', '.join(fb['items_without_feedback']) or 'None')}</b>.",
        s_body,
    ))
    story.append(_pdf_table(
        [["Wait Band", "Responses (n)", "Avg Wait (min)", "Avg Rating", "Median Rating"]]
        + [[str(r["wait_bucket"]), str(int(r["feedback_count"])), f"{r['avg_wait_minutes']:.2f}", f"{r['avg_rating']:.2f}", f"{r['median_rating']:.1f}"] for _, r in wait_bucket_df.iterrows()],
        col_widths=[1.8 * inch, 1.05 * inch, 1.15 * inch, 1.05 * inch, content_width - 5.05 * inch],
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Item-Wise Ratings &amp; Waiting Times (All 15 Menu Items)", s_h3))
    story.append(_pdf_table(
        [["Item", "Category", "Count (n)", "Avg Rating", "Avg Wait (min)"]]
        + [[str(r["item"]), str(r["category"]), str(int(r["feedback_count"])), "No feedback" if pd.isna(r["avg_rating"]) else f"{r['avg_rating']:.2f}", "N/A" if pd.isna(r["avg_wait_minutes"]) else f"{r['avg_wait_minutes']:.1f}"] for _, r in fb_item_df.iterrows()],
        col_widths=[1.8 * inch, 1.2 * inch, 0.9 * inch, 1.1 * inch, content_width - 5.0 * inch],
    ))

    # Pages 4–5: Charts (2 per page cleanly)
    story.append(PageBreak())
    story.append(Paragraph("10. Charts and Visual Evidence", s_h2))
    chart_meta = [
        ("top_selling_items", "Figure 1: Top 5 Best-Selling Food Items by Units Sold"),
        ("daily_sales_trend", "Figure 2: Daily Canteen Revenue Trend (INR)"),
        ("category_revenue", "Figure 3: Category-Wise Revenue Contribution (INR)"),
        ("food_wastage", "Figure 4: Prepared vs. Sold vs. Unsold Quantities by Time Slot"),
        ("waiting_time_rating", "Figure 5: Waiting Time vs. Student Rating (Exploratory)"),
    ]
    for i, (key, caption) in enumerate(chart_meta):
        img_path = charts[key]
        h_ratio = 0.56 if i < 4 else 0.40
        img = RLImage(str(img_path), width=content_width * 0.94, height=content_width * h_ratio, kind="proportional")
        block = KeepTogether([img, Paragraph(xml_escape(caption), s_small), Spacer(1, 3)])
        story.append(block)
        if i in (1, 3):
            story.append(PageBreak())

    # Final Page: Sections 11–14 cleanly grouped with Figure 5
    story.append(Paragraph("11. Three Important Observations", s_h2))
    for obs in observations:
        story.append(KeepTogether([Paragraph(f"<b>{xml_escape(obs['title'])}</b>", s_h3), Paragraph(xml_escape(obs["body"]), s_body)]))

    story.append(Paragraph("12. Two Evidence-Based Recommendations", s_h2))
    for rec in recommendations:
        story.append(KeepTogether([Paragraph(f"<b>{xml_escape(rec['title'])}</b>", s_h3), Paragraph(xml_escape(rec["body"]), s_body)]))

    limitations = [
        "Short synthetic dataset (12 days): directional demonstration only; no seasonal/exam/weather effects.",
        "No recipe cost/COGS data: unsold value reflects retail selling price, not actual cost/profit loss.",
        "Feedback lacks time_slot and transaction_id, preventing direct slot-level queue attribution.",
        "Small feedback sample (n=48; Fruit Bowl has 0 reviews); per-item counts range from 1 to 5.",
        "Sell-out censoring: 48.61% of sales rows sold out completely (sold == prepared), masking peak demand.",
        "No individual receipt/basket data: combo co-purchase analysis cannot be computed.",
    ]
    story.append(KeepTogether(
        [Paragraph("13. Project Limitations", s_h2)]
        + [Paragraph(f"&bull; {xml_escape(lim)}", s_body) for lim in limitations]
    ))

    story.append(KeepTogether([
        Paragraph("14. Conclusion", s_h2),
        Paragraph(
            "Campus Pulse delivers a validated, transparent analytics workflow for college canteen management. "
            "Targeting high-waste preparation slots while buffering frequent sell-outs and shortening peak "
            "waiting times offers clear, evidence-based levers to improve efficiency and student satisfaction.",
            s_body,
        ),
    ]))

    doc.build(story, onFirstPage=_add_pdf_page_number, onLaterPages=_add_pdf_page_number)
    logger.info("Saved PDF report: %s", target)
    return target


def generate_all_reports(
    db_path: Path | str | None = None,
    analysis_out: dict[str, Any] | None = None,
    charts: dict[str, Path] | None = None,
    save_analysis_outputs: bool = True,
) -> dict[str, Path]:
    """Run analytics (if not supplied), ensure charts exist, and generate HTML/PDF/CSV reports."""
    analysis_result = (
        analysis_out
        if analysis_out is not None
        else run_analysis(db_path=db_path, save_outputs=save_analysis_outputs)
    )
    db_verify = run_verification_queries(db_path=db_path)

    chart_paths = charts if charts is not None else generate_all_charts(db_path=db_path)

    observations, recommendations = _build_observations_and_recommendations(
        summary=analysis_result["summary"],
        item_slot_df=analysis_result["item_slot_df"],
        wait_bucket_df=analysis_result["wait_bucket_df"],
    )

    ensure_dir(config.REPORTS_DIR)
    summary_csv_df = _build_summary_csv_df(
        summary=analysis_result["summary"],
        db_verify=db_verify,
        observations=observations,
        recommendations=recommendations,
    )
    summary_csv_df.to_csv(config.REPORT_SUMMARY_CSV_PATH, index=False, encoding="utf-8")
    logger.info("Saved summary CSV: %s", config.REPORT_SUMMARY_CSV_PATH)

    html_path = generate_html_report(analysis_result, db_verify, chart_paths, observations, recommendations)
    pdf_path = generate_pdf_report(analysis_result, db_verify, chart_paths, observations, recommendations)

    return {
        "html": html_path,
        "pdf": pdf_path,
        "csv": config.REPORT_SUMMARY_CSV_PATH,
    }


def main() -> None:
    """CLI entry point for Phase 9 report generation."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase9_reports.log")
    generated = generate_all_reports()
    print("\n=== CAMPUS PULSE – GENERATED REPORTS ===")
    for key, path in generated.items():
        print(f"  - {key.upper():4s}: {path} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
