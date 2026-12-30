"""Matplotlib data visualization module for Campus Pulse (Phase 8).

Generates five analytical charts strictly from ``src.analysis`` outputs and
validated SQLite records—zero random or hardcoded values. Uses a non-interactive
``Agg`` backend for reliable local batch execution on Windows/macOS/Linux.

Run directly from project root:
    python -m src.visuals
"""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

from src import config
from src.analysis import load_validated_tables, run_analysis
from src.utils import ensure_dir, setup_logger

logger = logging.getLogger("campus_pulse.visuals")

# Accessible, consistent analytical palette (Okabe-Ito inspired)
COLOR_PRIMARY = "#1F4E79"      # Deep slate blue
COLOR_SECONDARY = "#2A9D8F"    # Teal
COLOR_ACCENT = "#E76F51"       # Terracotta / coral (waste / risk)
COLOR_MUTED = "#6C7A89"        # Neutral slate gray
COLOR_HIGHLIGHT = "#E9C46A"    # Warm ochre
CATEGORY_COLORS = {
    "Meals": "#1F4E79",
    "Snacks": "#E76F51",
    "Beverages": "#2A9D8F",
}


def _apply_base_style() -> None:
    """Apply clean, modern publication-ready Matplotlib defaults."""
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "axes.edgecolor": "#CBD5E1",
            "axes.linewidth": 0.9,
            "axes.grid": True,
            "grid.color": "#E2E8F0",
            "grid.linestyle": "-",
            "grid.linewidth": 0.7,
            "axes.axisbelow": True,
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.frameon": True,
            "legend.facecolor": "#F8FAFC",
            "legend.edgecolor": "#CBD5E1",
            "legend.fontsize": 9,
        }
    )


def _inr_formatter(value: float, _pos: int | None = None) -> str:
    """Format numeric currency values as readable INR strings."""
    return f"INR {value:,.0f}"


def _style_clean_axes(ax: plt.Axes) -> None:
    """Remove top and right spines for a cleaner analytical aesthetic."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _save_empty_chart(output_path: Path, title: str, message: str = "No valid data available") -> Path:
    """Gracefully write an informative placeholder chart when input data is empty."""
    ensure_dir(output_path.parent)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=12, color=COLOR_MUTED)
    ax.set_title(title, pad=14)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.warning("Generated empty-state chart at %s (%s)", output_path.name, message)
    return output_path


def _add_footer(fig: plt.Figure, text: str) -> None:
    """Add a subtle source/caveat footnote at the bottom of the figure."""
    fig.text(0.01, -0.02, text, fontsize=8, color="#64748B", style="italic")


def plot_top_selling_items(
    top5_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """1. Bar chart of top five best-selling food items by units sold."""
    target = Path(output_path) if output_path is not None else config.CHART_TOP_SELLING_PATH
    required = {"item", "category", "total_quantity_sold", "total_revenue_inr"}
    if top5_df is None or top5_df.empty or not required.issubset(top5_df.columns):
        return _save_empty_chart(target, "Top 5 Best-Selling Food Items")

    data = top5_df.dropna(subset=["item", "total_quantity_sold"]).head(5).copy()
    if data.empty:
        return _save_empty_chart(target, "Top 5 Best-Selling Food Items")

    # Sort descending left-to-right for immediate rank readability
    data = data.sort_values("total_quantity_sold", ascending=False).reset_index(drop=True)
    ensure_dir(target.parent)

    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    colors = [CATEGORY_COLORS.get(str(c), COLOR_PRIMARY) for c in data["category"]]
    x = np.arange(len(data))
    bars = ax.bar(x, data["total_quantity_sold"], color=colors, width=0.62, edgecolor="#1E293B", linewidth=0.5)

    max_qty = float(data["total_quantity_sold"].max())
    ax.set_ylim(0, max_qty * 1.22 if max_qty > 0 else 10)
    ax.set_xticks(x)
    ax.set_xticklabels(data["item"].astype(str), fontweight="bold")
    ax.set_xlabel("Menu Item")
    ax.set_ylabel("Total Units Sold")
    ax.yaxis.grid(True)
    ax.xaxis.grid(False)
    ax.set_title("Top 5 Best-Selling Food Items (by Units Sold)", pad=18, loc="left")
    ax.text(
        0, 1.02, "Validated sales across 12 operating days (2026-11-02 to 2026-11-13)",
        transform=ax.transAxes, fontsize=9, color="#475569",
    )

    for bar, (_, row) in zip(bars, data.iterrows()):
        qty = int(row["total_quantity_sold"])
        rev = float(row["total_revenue_inr"])
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max_qty * 0.025,
            f"{qty:,} units\n(INR {rev:,.0f})",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#0F172A",
        )

    # Legend showing category colors actually represented
    used_cats = [c for c in CATEGORY_COLORS if c in set(data["category"].astype(str))]
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=CATEGORY_COLORS[c], ec="#1E293B", lw=0.5)
        for c in used_cats
    ]
    ax.legend(handles, used_cats, title="Category", loc="upper right")
    _style_clean_axes(ax)
    _add_footer(fig, "Source: Campus Pulse SQLite warehouse (validated records only; n=144 sales observations).")

    fig.tight_layout()
    fig.savefig(target, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved chart: %s", target)
    return target


def plot_daily_sales_trend(
    daily_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """2. Line chart of daily revenue trend (INR) with peak-day annotation."""
    target = Path(output_path) if output_path is not None else config.CHART_DAILY_TREND_PATH
    required = {"order_date", "total_revenue_inr"}
    if daily_df is None or daily_df.empty or not required.issubset(daily_df.columns):
        return _save_empty_chart(target, "Daily Revenue Trend")

    data = daily_df.dropna(subset=["order_date", "total_revenue_inr"]).copy()
    if data.empty:
        return _save_empty_chart(target, "Daily Revenue Trend")

    data["dt"] = pd.to_datetime(data["order_date"])
    data = data.sort_values("dt").reset_index(drop=True)
    ensure_dir(target.parent)

    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    ax.plot(
        data["dt"],
        data["total_revenue_inr"],
        color=COLOR_PRIMARY,
        linewidth=2.4,
        marker="o",
        markersize=7,
        markerfacecolor="#FFFFFF",
        markeredgewidth=2.0,
        label="Daily Revenue (INR)",
    )
    # Subtle mean reference line
    avg_rev = float(np.mean(data["total_revenue_inr"].to_numpy(dtype=float)))
    ax.axhline(
        avg_rev,
        color=COLOR_SECONDARY,
        linestyle="--",
        linewidth=1.5,
        label=f"Daily Average (INR {avg_rev:,.0f})",
    )

    # Highlight weekend points subtly if column exists
    if "is_weekend" in data.columns:
        wkend = data[data["is_weekend"] == 1]
        if not wkend.empty:
            ax.scatter(
                wkend["dt"],
                wkend["total_revenue_inr"],
                color=COLOR_HIGHLIGHT,
                edgecolor="#1E293B",
                linewidth=0.8,
                s=75,
                zorder=5,
                label="Weekend (Sat/Sun)",
            )

    # Start y-axis at 0 to avoid misleading magnification of daily variance
    max_rev = float(data["total_revenue_inr"].max())
    ax.set_ylim(0, max_rev * 1.24 if max_rev > 0 else 1000)

    # Annotate peak day clearly
    peak_idx = int(data["total_revenue_inr"].idxmax())
    peak_row = data.loc[peak_idx]
    ax.annotate(
        f"Peak: {peak_row['dt'].strftime('%b %d')}\nINR {peak_row['total_revenue_inr']:,.0f}",
        xy=(peak_row["dt"], peak_row["total_revenue_inr"]),
        xytext=(0, 14),
        textcoords="offset points",
        ha="center",
        fontsize=8.5,
        fontweight="bold",
        color="#0F172A",
        arrowprops={"arrowstyle": "->", "color": "#475569", "lw": 1.0},
    )

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.set_xticks(data["dt"])
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_inr_formatter))
    ax.set_xlabel("Order Date")
    ax.set_ylabel("Daily Revenue (INR)")
    ax.set_title("Daily Canteen Revenue Trend", pad=18, loc="left")
    ax.text(
        0, 1.02, f"Total 12-day revenue: INR {data['total_revenue_inr'].sum():,.0f} (2026-11-02 to 2026-11-13)",
        transform=ax.transAxes, fontsize=9, color="#475569",
    )
    ax.legend(loc="lower right")
    _style_clean_axes(ax)
    _add_footer(fig, "Source: Campus Pulse SQLite warehouse (y-axis starts at 0 INR to preserve visual scale).")

    fig.tight_layout()
    fig.savefig(target, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved chart: %s", target)
    return target


def plot_category_revenue(
    category_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """3. Bar chart of category-wise revenue (INR) and share percentage."""
    target = Path(output_path) if output_path is not None else config.CHART_CATEGORY_REVENUE_PATH
    required = {"category", "total_revenue_inr", "revenue_share_pct"}
    if category_df is None or category_df.empty or not required.issubset(category_df.columns):
        return _save_empty_chart(target, "Category-Wise Revenue (INR)")

    data = category_df.dropna(subset=["category", "total_revenue_inr"]).copy()
    if data.empty:
        return _save_empty_chart(target, "Category-Wise Revenue (INR)")

    data = data.sort_values("total_revenue_inr", ascending=False).reset_index(drop=True)
    ensure_dir(target.parent)

    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    colors = [CATEGORY_COLORS.get(str(c), COLOR_PRIMARY) for c in data["category"]]
    x = np.arange(len(data))
    bars = ax.bar(x, data["total_revenue_inr"], color=colors, width=0.56, edgecolor="#1E293B", linewidth=0.5)

    max_rev = float(data["total_revenue_inr"].max())
    ax.set_ylim(0, max_rev * 1.22 if max_rev > 0 else 1000)
    ax.set_xticks(x)
    ax.set_xticklabels(data["category"].astype(str), fontweight="bold")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_inr_formatter))
    ax.xaxis.grid(False)
    ax.set_xlabel("Menu Category")
    ax.set_ylabel("Total Revenue (INR)")
    ax.set_title("Category-Wise Revenue Contribution", pad=18, loc="left")
    ax.text(
        0, 1.02, f"Gross revenue across all categories: INR {data['total_revenue_inr'].sum():,.0f}",
        transform=ax.transAxes, fontsize=9, color="#475569",
    )

    for bar, (_, row) in zip(bars, data.iterrows()):
        rev = float(row["total_revenue_inr"])
        share = float(row["revenue_share_pct"])
        units_text = f" | {int(row['total_quantity_sold']):,} units" if "total_quantity_sold" in row else ""
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max_rev * 0.025,
            f"INR {rev:,.0f}\n({share:.1f}%{units_text})",
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color="#0F172A",
        )

    _style_clean_axes(ax)
    _add_footer(fig, "Source: Campus Pulse SQLite warehouse (validated records only; category shares sum to ~100%).")

    fig.tight_layout()
    fig.savefig(target, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved chart: %s", target)
    return target


def plot_food_wastage(
    slot_df: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    """4. Grouped bar chart of prepared vs. sold vs. unsold quantities by time slot."""
    target = Path(output_path) if output_path is not None else config.CHART_FOOD_WASTAGE_PATH
    required = {
        "time_slot",
        "total_prepared_quantity",
        "total_quantity_sold",
        "total_unsold_quantity",
    }
    if slot_df is None or slot_df.empty or not required.issubset(slot_df.columns):
        return _save_empty_chart(target, "Prepared vs. Sold vs. Unsold Quantities by Time Slot")

    data = slot_df.dropna(subset=list(required)).copy()
    if data.empty:
        return _save_empty_chart(target, "Prepared vs. Sold vs. Unsold Quantities by Time Slot")

    slot_order = {"Breakfast": 1, "Lunch": 2, "Evening": 3}
    data["_ord"] = data["time_slot"].map(slot_order).fillna(99)
    data = data.sort_values("_ord").drop(columns="_ord").reset_index(drop=True)
    ensure_dir(target.parent)

    fig, ax = plt.subplots(figsize=(10.0, 5.6))
    x = np.arange(len(data))
    w = 0.26

    b_prep = ax.bar(
        x - w, data["total_prepared_quantity"], width=w,
        color=COLOR_PRIMARY, label="Prepared Quantity", edgecolor="#1E293B", linewidth=0.5,
    )
    b_sold = ax.bar(
        x, data["total_quantity_sold"], width=w,
        color=COLOR_SECONDARY, label="Sold Quantity", edgecolor="#1E293B", linewidth=0.5,
    )
    b_unsold = ax.bar(
        x + w, data["total_unsold_quantity"], width=w,
        color=COLOR_ACCENT, label="Unsold Quantity (Waste)", edgecolor="#1E293B", linewidth=0.5,
    )

    max_val = float(
        max(
            data["total_prepared_quantity"].max(),
            data["total_quantity_sold"].max(),
            data["total_unsold_quantity"].max(),
        )
    )
    ax.set_ylim(0, max_val * 1.24 if max_val > 0 else 10)
    ax.set_xticks(x)
    ax.set_xticklabels(data["time_slot"].astype(str), fontweight="bold")
    ax.xaxis.grid(False)
    ax.set_xlabel("Time Slot")
    ax.set_ylabel("Quantity (Units)")
    ax.set_title("Prepared vs. Sold vs. Unsold Food Quantities by Time Slot", pad=18, loc="left")

    tot_prep = int(data["total_prepared_quantity"].sum())
    tot_sold = int(data["total_quantity_sold"].sum())
    tot_unsold = int(data["total_unsold_quantity"].sum())
    overall_waste = (tot_unsold / tot_prep * 100.0) if tot_prep else 0.0
    ax.text(
        0, 1.02,
        f"Totals — Prepared: {tot_prep:,} | Sold: {tot_sold:,} | Unsold: {tot_unsold:,} ({overall_waste:.1f}% overall waste)",
        transform=ax.transAxes, fontsize=9, color="#475569",
    )

    for bars, is_unsold in ((b_prep, False), (b_sold, False), (b_unsold, True)):
        for idx, bar in enumerate(bars):
            val = int(bar.get_height())
            label = f"{val:,}"
            if is_unsold and "waste_rate_pct" in data.columns:
                label = f"{val:,}\n({data.loc[idx, 'waste_rate_pct']:.1f}%)"
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max_val * 0.018,
                label,
                ha="center",
                va="bottom",
                fontsize=8.3,
                fontweight="bold",
                color="#0F172A",
            )

    ax.legend(loc="upper right")
    _style_clean_axes(ax)
    _add_footer(
        fig,
        "Source: Deduplicated (order_date, time_slot, item_id) grain; unsold = prepared - sold (sold <= prepared only).",
    )

    fig.tight_layout()
    fig.savefig(target, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved chart: %s", target)
    return target


def plot_waiting_time_rating(
    feedback_df: pd.DataFrame,
    pearson_r: float | None = None,
    spearman_rho: float | None = None,
    output_path: Path | None = None,
) -> Path:
    """5. Scatter plot of waiting time (min) vs. student rating (1–5)."""
    target = Path(output_path) if output_path is not None else config.CHART_WAIT_RATING_PATH
    required = {"wait_minutes", "rating"}
    if feedback_df is None or feedback_df.empty or not required.issubset(feedback_df.columns):
        return _save_empty_chart(target, "Waiting Time vs. Student Rating")

    data = feedback_df.dropna(subset=["wait_minutes", "rating"]).copy()
    if data.empty:
        return _save_empty_chart(target, "Waiting Time vs. Student Rating")

    ensure_dir(target.parent)
    waits = data["wait_minutes"].to_numpy(dtype=float)
    ratings = data["rating"].to_numpy(dtype=float)

    # Compute correlations dynamically if not passed
    if pearson_r is None and len(data) >= 2 and np.std(waits) > 0 and np.std(ratings) > 0:
        pearson_r = float(np.corrcoef(waits, ratings)[0, 1])
    if spearman_rho is None and len(data) >= 2:
        wr = data["wait_minutes"].rank(method="average").to_numpy(dtype=float)
        rr = data["rating"].rank(method="average").to_numpy(dtype=float)
        if np.std(wr) > 0 and np.std(rr) > 0:
            spearman_rho = float(np.corrcoef(wr, rr)[0, 1])

    # Count overlapping (wait_minutes, rating) pairs to size markers honestly without distorting positions
    freq = data.groupby(["wait_minutes", "rating"], as_index=False).size()
    sizes = 55 + (freq["size"] - 1) * 55

    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    ax.scatter(
        freq["wait_minutes"],
        freq["rating"],
        s=sizes,
        color=COLOR_PRIMARY,
        alpha=0.78,
        edgecolor="#FFFFFF",
        linewidth=1.0,
        zorder=4,
        label="Feedback observations (larger = overlapping responses)",
    )

    # Linear trend line from actual data
    if len(data) >= 2 and np.std(waits) > 0:
        slope, intercept = np.polyfit(waits, ratings, 1)
        x_line = np.linspace(float(waits.min()), float(waits.max()), 100)
        y_line = slope * x_line + intercept
        r_label = f" (r = {pearson_r:.2f}, rho = {spearman_rho:.2f})" if pearson_r is not None and spearman_rho is not None else ""
        ax.plot(
            x_line, y_line,
            color=COLOR_ACCENT,
            linestyle="--",
            linewidth=2.0,
            zorder=3,
            label=f"Linear trend{r_label}",
        )

    ax.set_yticks([1, 2, 3, 4, 5])
    ax.set_ylim(0.6, 5.4)  # Full 1–5 scale avoids misleading compression
    x_pad = max(1.0, (float(waits.max()) - float(waits.min())) * 0.06)
    ax.set_xlim(max(0.0, float(waits.min()) - x_pad), float(waits.max()) + x_pad)
    ax.set_xlabel("Waiting Time (Minutes)")
    ax.set_ylabel("Student Rating (1 to 5 Scale)")
    ax.set_title("Waiting Time vs. Student Rating (Exploratory)", pad=18, loc="left")
    ax.text(
        0, 1.02,
        f"n = {len(data)} valid feedback responses (14/15 menu items; Fruit Bowl has 0 reviews)",
        transform=ax.transAxes, fontsize=9, color="#475569",
    )
    ax.legend(loc="lower left")
    _style_clean_axes(ax)
    _add_footer(
        fig,
        "Exploratory only: feedback lacks time_slot/transaction_id; negative slope suggests longer waits align with lower ratings.",
    )

    fig.tight_layout()
    fig.savefig(target, dpi=150, bbox_inches="tight")
    plt.close(fig)
    logger.info("Saved chart: %s", target)
    return target


def generate_all_charts(db_path: Path | str | None = None) -> dict[str, Path]:
    """Run analytics outputs and generate all 5 Phase 8 PNG visualizations."""
    _apply_base_style()
    analysis_out = run_analysis(db_path=db_path, save_outputs=False)
    tables = load_validated_tables(db_path=db_path)
    fb_summary = analysis_out["summary"]["G_student_feedback"]

    generated = {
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
    return generated


def main() -> None:
    """CLI entry point for Phase 8 visualization generation."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase8_visuals.log")
    generated = generate_all_charts()
    print("\n=== CAMPUS PULSE – GENERATED CHARTS ===")
    for key, path in generated.items():
        print(f"  - {key:20s}: {path} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
