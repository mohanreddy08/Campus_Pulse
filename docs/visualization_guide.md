# Data Visualization Guide

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 8 – Data Visualization and Charts  
**Implementation:** [src/visuals.py](file:///D:/Campus_Pulse/src/visuals.py)  
**Output Directory:** `output/charts/`  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Visual Design Standards

- **Backend & Export:** Uses Matplotlib's non-interactive `Agg` backend (`150 DPI`, `bbox_inches="tight"`, white background) for deterministic local execution.
- **Accessible Color Palette:**
  - Deep Slate Blue (`#1F4E79`) — `Meals` / `Prepared Quantity` / primary series
  - Teal (`#2A9D8F`) — `Beverages` / `Sold Quantity` / daily average reference
  - Terracotta Coral (`#E76F51`) — `Snacks` / `Unsold Quantity (Waste)` / trend line
  - Warm Ochre (`#E9C46A`) — weekend markers (`Sat`/`Sun`)
- **Scale Integrity:** All bar charts and the daily revenue line chart anchor their Y-axis at `0`; the scatter plot shows the full `1–5` rating scale (`0.6–5.4`) to avoid distorting variance.
- **Currency Formatting:** Uses explicit `INR` prefixes (`INR 240,495`) to guarantee crisp font rendering across operating systems without missing-glyph boxes.
- **Edge-Case Resilience:** Empty or missing-column DataFrames generate clean placeholder charts (`_save_empty_chart`) instead of crashing.
- **Data Provenance:** Zero hardcoded or random values—every chart pulls directly from `src.analysis` outputs backed by validated SQLite records.

---

## 2. Generated Chart Catalog

### 1. [top_selling_items.png](file:///D:/Campus_Pulse/output/charts/top_selling_items.png)
- **Chart Type:** Bar chart (color-coded by category).
- **Source Data:** `top5_df` from [src/analysis.py](file:///D:/Campus_Pulse/src/analysis.py) (`n = 144` valid sales observations).
- **Exact Plotted Values:** `Tea` (`927` units, `INR 9,270`), `Idli` (`623`, `INR 18,690`), `Coffee` (`599`, `INR 8,985`), `Veg Puff` (`584`, `INR 11,680`), `Veg Meals` (`515`, `INR 30,900`).
- **Key Insight:** High-volume traffic drivers (`Tea`, `Coffee`) are low-priced beverages, while `Veg Meals` delivers more than **3×** the revenue of `Tea` with fewer units sold.

### 2. [daily_sales_trend.png](file:///D:/Campus_Pulse/output/charts/daily_sales_trend.png)
- **Chart Type:** Line chart with average reference line, weekend highlights, and peak annotation.
- **Source Data:** `daily_df` from [src/analysis.py](file:///D:/Campus_Pulse/src/analysis.py) (`2026-11-02` to `2026-11-13`, `12` days).
- **Exact Highlights:** Total `INR 240,495`, daily average `INR 20,041`, peak day `Nov 09` (`INR 23,575`), lowest day `Nov 02` (`INR 14,360`).
- **Key Insight:** Daily revenue stayed resilient across the 12-day window with a gentle upward slope (`+INR 248/day`); weekend days (`Nov 07–08`) tracked *above* the 12-day average.

### 3. [category_revenue.png](file:///D:/Campus_Pulse/output/charts/category_revenue.png)
- **Chart Type:** Bar chart with currency, share %, and unit-count data labels.
- **Source Data:** `category_df` from [src/analysis.py](file:///D:/Campus_Pulse/src/analysis.py).
- **Exact Plotted Values:** `Meals` (`INR 161,935` | `67.3%` | `2,497` units), `Snacks` (`INR 44,570` | `18.5%` | `1,724` units), `Beverages` (`INR 33,990` | `14.1%` | `2,221` units).
- **Key Insight:** `Meals` generates over two-thirds of total revenue despite selling only ~12% more units than `Beverages`—underscoring the value of protecting meal availability and preventing lunch stockouts.

### 4. [food_wastage.png](file:///D:/Campus_Pulse/output/charts/food_wastage.png)
- **Chart Type:** Grouped bar chart (`Prepared` vs. `Sold` vs. `Unsold`) by service time slot.
- **Source Data:** `slot_df` from [src/analysis.py](file:///D:/Campus_Pulse/src/analysis.py) (deduplicated `(order_date, time_slot, item_id)` grain).
- **Exact Plotted Values:**
  - `Breakfast`: Prepared `2,716` | Sold `2,082` | Unsold `634` (`23.3%` waste)
  - `Lunch`: Prepared `2,639` | Sold `2,316` | Unsold `323` (`12.2%` waste)
  - `Evening`: Prepared `2,467` | Sold `2,044` | Unsold `423` (`17.1%` waste)
  - Totals: Prepared `7,822` | Sold `6,442` | Unsold `1,380` (`17.6%` overall waste)
- **Key Insight:** `Breakfast` accounts for nearly half of all unsold units (`634/1,380`) due to over-preparation, whereas `Lunch` achieves the strongest sell-through (`87.8%`) and lowest waste (`12.2%`).

### 5. [waiting_time_rating.png](file:///D:/Campus_Pulse/output/charts/waiting_time_rating.png)
- **Chart Type:** Scatter plot with frequency-scaled overlapping dots and dynamic OLS linear trend line.
- **Source Data:** Validated `feedback` table (`n = 48` rows, `14/15` menu items; `Fruit Bowl` has `0` reviews).
- **Exact Statistics:** Pearson `r = -0.59`, Spearman `ρ = -0.64`; ratings span `2–5`, wait times span `2–24` minutes.
- **Key Insight:** Longer waiting times correlate strongly with lower student ratings (exploratory only—feedback lacks `time_slot` and `transaction_id`, so slot-specific queue bottlenecks cannot yet be isolated).

---

## 3. Verification Summary

- All 5 PNG files generated cleanly via `python -m src.visuals` and visually inspected for readability, spacing, label alignment, legends, and scale integrity.
- Empty DataFrame handling verified across all 5 plotting functions in an isolated temp directory (graceful placeholder PNGs generated without exceptions).

---

## 4. Related Documents

- [analysis_methodology.md](file:///D:/Campus_Pulse/docs/analysis_methodology.md) — Exact Phase 7 formulas, results, and SQL cross-verification.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions and analytical caveats.
