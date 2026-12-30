# Business Analytics Methodology

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 7 – Business Analytics and SQL Analysis  
**Implementation:** [src/analysis.py](file:///D:/Campus_Pulse/src/analysis.py)  
**Data Source:** `database/campus_pulse.db` (strictly validated records only: `15` menu, `144` sales, `48` feedback)  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Analytical Integrity Principles

1. **Validated Inputs Only:** Queries read exclusively from SQLite tables `menu`, `sales`, and `feedback` (never raw CSVs or `rejected_records`).
2. **Zero Hardcoded Metrics:** Every statistic is computed dynamically from SQLite via Pandas and NumPy.
3. **Grain & Anti-Fan-Out Discipline:**
   - Sales metrics operate on the unique `(order_date, time_slot, item_id)` observation grain (`144` rows).
   - Item-level sales and item-level feedback are aggregated **independently** to `item_id` before joining (`LEFT JOIN` from `menu`), yielding strictly `15` rows with zero double-counting.
   - `Fruit Bowl` (`item_id=115`) is explicitly preserved with `feedback_count = 0` and `NULL`/blank rating & wait-time averages.
4. **Independent SQL Cross-Verification:** `verify_against_sql()` re-runs direct SQLite queries on `sales` and `feedback` and asserts exact agreement (`±0.01`) across 11 checks.
5. **No Extra Scientific Dependencies:** Spearman rank correlation uses Pandas `.rank(method="average")` + `np.corrcoef`, keeping the stack lean without requiring `scipy`.

---

## 2. Formulas & Statistical Methods

| Metric | Formula / Method | Implementation |
|---|---|---|
| **Revenue (INR)** | `quantity × unit_price` | Vectorized float multiply; summed with `np.sum` |
| **Unsold Quantity** | `prepared_quantity - sold_quantity` | Computed strictly where `sold_quantity <= prepared_quantity` |
| **Sell-Through Rate (%)** | `(SUM(sold_quantity) / SUM(prepared_quantity)) × 100` | Zero-denominator guarded (`np.where`) |
| **Waste Rate (%)** | `(SUM(unsold_quantity) / SUM(prepared_quantity)) × 100` | Equals `100 - sell_through_rate_pct` |
| **Unsold Retail Value (INR)** | `SUM(unsold_quantity × unit_price)` | *Retail selling value, not ingredient cost / COGS* |
| **Stockout-Risk Flag** | `1` if `sold_quantity == prepared_quantity` else `0` | Flags potential demand censoring |
| **Avg Unit Price (Record)** | `np.mean(unit_price)` across `144` valid rows | Simple unweighted average per observation |
| **Weighted Avg Unit Price** | `total_revenue / total_quantity_sold` | True average realized price per unit sold |
| **Daily Trend Slope** | Ordinary least-squares linear fit over ordered days | `np.polyfit(x, y, 1)[0]` |
| **Wait Time P75 / P90** | Percentile distribution of `wait_minutes` | `np.percentile(..., 75 / 90)` |
| **Pearson `r` (Wait vs. Rating)** | Linear correlation between `wait_minutes` & `rating` | `np.corrcoef(waits, ratings)[0, 1]` |
| **Spearman `ρ` (Wait vs. Rating)** | Rank-order correlation between `wait_minutes` & `rating` | `np.corrcoef(wait_ranks, rating_ranks)[0, 1]` |

---

## 3. Verified Phase 7 Analytical Results Summary

### A. Overall Sales
- **Total Revenue:** `₹240,495.00`
- **Total Quantity Sold:** `6,442` units (`144` valid observations across `12` days)
- **Average Unit Price:** `₹36.39` (per record) | `₹37.33` (weighted per unit sold)
- **Best-Selling Item (by units):** `Tea` (`927` units, `₹9,270.00`)
- **Highest-Revenue Item:** `Chicken Biryani` (`₹50,050.00`, `455` units)
- **Slow-Moving & Lowest-Revenue Item:** `Fruit Bowl` (`132` units, `₹3,960.00`)

### B. Item Rankings (Units Sold)
- **Top 5 Best-Selling:** `Tea` (`927`), `Idli` (`623`), `Coffee` (`599`), `Veg Puff` (`584`), `Veg Meals` (`515`)
- **Bottom 5 Slow-Moving:** `Fruit Bowl` (`132`), `Sandwich` (`232`), `Dosa` (`253`), `Noodles` (`262`), `Fried Rice` (`316`)

### C. Time-Slot Analysis
- **Highest-Demand Slot (units & revenue):** `Lunch` (`2,316` units / `35.95%`, `₹148,860.00`)
- **Breakfast:** `2,082` units (`32.32%`), `₹45,620.00`, `634` unsold (`23.34%` waste — highest waste slot), `20/48` stockout-risk
- **Lunch:** `2,316` units (`35.95%`), `₹148,860.00`, `323` unsold (`12.24%` waste — lowest waste slot), `27/48` stockout-risk
- **Evening:** `2,044` units (`31.73%`), `₹46,015.00`, `423` unsold (`17.15%` waste), `23/48` stockout-risk

### D. Daily Analysis & Trends
- **Highest-Sales Day (Revenue):** `2026-11-09` (Monday) — `₹23,575.00` (`560` units)
- **Highest-Sales Day (Units):** `2026-11-11` (Wednesday) — `595` units (`₹19,880.00`)
- **Average Daily:** `₹20,041.25` revenue | `536.83` units sold
- **Trend Slope:** `+₹247.99/day` revenue | `+4.27 units/day`
- **Weekday vs. Weekend Avg:** Weekday `₹19,551.00` (`539.0` units) vs. Weekend `₹22,492.50` (`526.0` units)

### E. Category Analysis
- **Highest-Revenue Category:** `Meals` (`₹161,935.00`, `67.33%` share, `2,497` units, `14.37%` waste)
- **Snacks:** `₹44,570.00` (`18.53%` share, `1,724` units, `21.99%` waste — highest waste category)
- **Beverages:** `₹33,990.00` (`14.13%` share, `2,221` units, `17.62%` waste)

### F. Food Wastage & Stockout Risk
- **Prepared:** `7,822` units | **Sold:** `6,442` units | **Unsold:** `1,380` units
- **Overall Waste Rate:** `17.64%` | **Overall Sell-Through Rate:** `82.36%`
- **Estimated Unsold Retail Value:** `₹44,205.00` *(selling price valuation, not COGS)*
- **Stockout-Risk Observations (`sold == prepared`):** `70 / 144` (`48.61%`) | **Leftover Observations:** `74 / 144`

### G. Student Feedback & Wait-Time Relationship
- **Valid Feedback Rows:** `48` covering `14 / 15` items (`Fruit Bowl` = `0` reviews)
- **Rating (1–5):** Mean `3.75`, Median `4.0`, Std `0.89`, Range `2–5`
- **Waiting Time (min):** Mean `13.81`, Median `15.0`, P75 `18.25`, P90 `21.0`, Std `6.36`, Range `2.0–24.0`
- **Wait vs. Rating Correlation (exploratory):** Pearson `r = -0.5856` | Spearman `ρ = -0.6404`
- **Wait-Band Breakdown:**

| Wait Bucket | Count (`n`) | Avg Wait (min) | Avg Rating | Median Rating |
|---|---:|---:|---:|---:|
| `Fast (<=10 min)` | `12` | `4.83` | `4.42` | `4.5` |
| `Moderate (11-18 min)` | `24` | `14.62` | `3.83` | `4.0` |
| `High (>18 min)` | `12` | `21.17` | `2.92` | `3.0` |

---

## 4. SQL Cross-Verification Result

All **11 / 11** automated cross-checks passed (`all_passed: True`): `overall_records`, `overall_quantity`, `overall_prepared`, `overall_unsold`, `overall_revenue`, `category_revenue`, `time_slot_units`, `daily_revenue`, `feedback_count`, `feedback_avg_rating`, `feedback_avg_wait`.

---

## 5. Generated Output Files (`output/reports/`)

- [analysis_summary.json](file:///D:/Campus_Pulse/output/reports/analysis_summary.json)
- [item_analysis.csv](file:///D:/Campus_Pulse/output/reports/item_analysis.csv)
- [top5_best_selling.csv](file:///D:/Campus_Pulse/output/reports/top5_best_selling.csv)
- [bottom5_slow_moving.csv](file:///D:/Campus_Pulse/output/reports/bottom5_slow_moving.csv)
- [time_slot_analysis.csv](file:///D:/Campus_Pulse/output/reports/time_slot_analysis.csv)
- [daily_analysis.csv](file:///D:/Campus_Pulse/output/reports/daily_analysis.csv)
- [category_analysis.csv](file:///D:/Campus_Pulse/output/reports/category_analysis.csv)
- [wastage_item_slot.csv](file:///D:/Campus_Pulse/output/reports/wastage_item_slot.csv)
- [feedback_item_analysis.csv](file:///D:/Campus_Pulse/output/reports/feedback_item_analysis.csv)
- [feedback_wait_buckets.csv](file:///D:/Campus_Pulse/output/reports/feedback_wait_buckets.csv)

---

## 6. Key Limitations & Analytical Caveats

- **Synthetic 12-day dataset:** Directional demonstration only; insufficient for long-term seasonality.
- **Demand censoring:** `48.61%` of observations sell out (`sold == prepared`), so true peak demand may exceed recorded sales.
- **No COGS data:** Unsold retail value (`₹44,205.00`) is **not** profit/ingredient cost loss.
- **Unlinked feedback:** Feedback lacks `time_slot` and `transaction_id`; correlation is exploratory (`n = 48`), and small per-item counts (`n = 1–5`) warrant caution.

---

## 7. Related Documents

- [database_design.md](file:///D:/Campus_Pulse/docs/database_design.md) — SQLite schema and verification queries.
- [business_requirements.md](file:///D:/Campus_Pulse/docs/business_requirements.md) — Business questions and metric definitions.
