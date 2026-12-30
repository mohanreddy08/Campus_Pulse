# Business Requirements, Metrics & Limitations

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Business Context & Strategic Alignment

College canteen operations balance three competing pressures during narrow daily service windows:

1. **Minimizing Perishable Waste** (avoiding over-preparation of unsold items).
2. **Maximizing Availability & Revenue** (preventing early sell-outs during peak demand).
3. **Optimizing Student Experience** (maintaining quality, perceived value, and short waiting times).

This document translates those business goals into **specific business questions, exact KPI formulas, an evidence-based recommendation framework, known data limitations, and a future enhancements roadmap**.

---

## 2. Stakeholder Personas & Decision Needs

| Persona | Primary Goal | Decisions Supported by Analytics | Preferred Output Format |
|---|---|---|---|
| **Canteen Manager** | Optimize daily revenue, reduce leftovers, streamline menu | Next-day prep quantities, pricing/menu mix reviews, promo bundles | Executive KPI summary, charts, recommendation brief |
| **Kitchen & Prep Lead** | Match batch cooking to slot bursts; reduce stress & waste | Batch sizes per item/slot, prep sequencing before Breakfast/Lunch/Evening | Item × time-slot table & waste/stockout heatmap |
| **Student Council / Students** | Reliable availability of favorites and faster queues | Feedback escalation on high-wait items, menu variety requests | Rating & wait-time summary scorecard |
| **College Administration** | Audit waste reduction, hygiene/service SLA trends | Periodic sustainability & canteen efficiency review | Clean report with auditable baseline numbers |

---

## 3. Business Questions & Expected Outputs Catalog

| ID | Business Question | Objective | Data Sources / Grain | Expected Output | Business Decision Enabled |
|---|---|---|---|---|---|
| **BQ-01** | What are the total units sold, total prepared, and total gross revenue (INR) across the observation period? | `OBJ-01` | `fact_sales` (overall) | Executive KPI summary card & CSV | Establish overall revenue and throughput baseline. |
| **BQ-02** | How does demand compare across individual menu items (units sold, revenue, observation count)? | `OBJ-01` | `vw_item_performance` (`item_id`) | Ranked item summary table & bar chart | Prioritize inventory & prep attention on highest-impact items. |
| **BQ-03** | Which items are best-selling (by volume and by revenue), and are volume leaders different from revenue leaders? | `OBJ-02` | `vw_item_performance` (`item_id`) | Top-5 by units vs. Top-5 by revenue table/chart | Distinguish traffic drivers (e.g., Tea/Samosa) from revenue drivers (e.g., Biryani/Meals). |
| **BQ-04** | Which items are slow-moving or underperforming in demand? | `OBJ-02` | `vw_item_performance` (`item_id`) | Bottom-5 ranked items & classification tag | Review recipe appeal, slot placement, pricing, or batch size. |
| **BQ-05** | How do total units sold and revenue trend day by day from `2026-11-02` to `2026-11-13`? | `OBJ-03` | `vw_daily_slot_demand` (`order_date`) | Daily trend line/bar chart & CSV | Detect peak days, dips, and mid-week fluctuations. |
| **BQ-06** | How does demand differ between weekdays (Mon–Fri) and weekends (Sat–Sun)? | `OBJ-03` | `fact_sales` (`is_weekend`) | Weekday vs. weekend comparison table | Adjust weekend staffing and batch preparation schedules. |
| **BQ-07** | Which time slots (`Breakfast`, `Lunch`, `Evening`) drive the highest volume, revenue, waste, and sell-out risk? | `OBJ-03, OBJ-05` | `vw_daily_slot_demand` (`time_slot`) | Slot comparison grouped bar chart & table | Allocate counter staff and cooking capacity per slot. |
| **BQ-08** | What is the revenue and unit contribution (absolute INR and %) of each category (`Meals`, `Snacks`, `Beverages`)? | `OBJ-04` | `vw_category_revenue` (`category`) | Category table & share visualization | Guide category shelf space, combos, and procurement budget. |
| **BQ-09** | Which items and item/slot combinations generate the highest unsold quantities and highest waste rates (%)? | `OBJ-05` | `vw_waste_and_stockout` (`item_id, time_slot`) | Top waste table, heatmap, & ranked bar chart | Immediately target high-waste items for smaller prep batches. |
| **BQ-10** | What is the estimated **unsold retail value (INR)** attributable to leftover food? | `OBJ-05` | `vw_item_performance`, `vw_category_revenue` | Retail-value-at-risk table (labeled non-COGS) | Quantify magnitude of over-preparation in financial terms. |
| **BQ-11** | How frequently does each item/slot hit `sold_quantity == prepared_quantity` (potential stockout / censored demand)? | `OBJ-05` | `vw_waste_and_stockout` (`item_id, time_slot`) | Stockout-risk frequency table & scatter/bar chart | Identify items likely losing sales due to under-preparation. |
| **BQ-12** | What are the average/median ratings and feedback counts per item, and which items lack feedback entirely? | `OBJ-06` | `vw_item_feedback` (`item_id`) | Rating scorecard (`Fruit Bowl` flagged `n=0`) | Balance quality monitoring with feedback coverage gaps. |
| **BQ-13** | What are the mean, median, and P90 waiting times, and which items or comments signal queue bottlenecks? | `OBJ-06` | `fact_feedback` (`item_id`, `comment`) | Wait-time boxplot/distribution & comment count table | Target kitchen workflow improvements for slow-service items. |
| **BQ-14** | Is there an observable relationship between waiting time (`wait_minutes`) and student rating (`rating`)? | `OBJ-06` | `fact_feedback` (overall) | Scatter plot & correlation coefficient (`r` / Spearman `ρ`) | Confirm whether reducing wait times improves satisfaction. |
| **BQ-15** | Based on combined demand, waste, sell-out risk, ratings, and wait times, what concrete actions should the canteen take? | `OBJ-07` | `vw_item_scorecard` + `vw_waste_and_stockout` | Prioritized evidence-based recommendation brief | Execute targeted prep, menu, and queue improvements. |

---

## 4. Standardized Business Metric Definitions & Formulas

| Metric | Exact Formula / Rule | Unit | Edge-Case / Caveat Note |
|---|---|---|---|
| **Line Revenue** | `quantity × unit_price` | INR (₹) | Computed only on validated, deduplicated rows. |
| **Unsold Quantity** | `prepared_quantity - sold_quantity` | Units | Valid only when `prepared_quantity >= sold_quantity`. |
| **Sell-Through Rate (%)** | `(SUM(sold_quantity) / SUM(prepared_quantity)) × 100` | `%` | Guard against `SUM(prepared_quantity) == 0` → `NULL`. |
| **Waste Rate (%)** | `(SUM(unsold_quantity) / SUM(prepared_quantity)) × 100` | `%` | Equals `100 - Sell-Through Rate (%)` on valid data. |
| **Unsold Retail Value** | `SUM(unsold_quantity × unit_price)` | INR (₹) | **Not actual food cost/COGS**; measures foregone retail value. |
| **Stockout-Risk Flag** | `1` if `sold_quantity == prepared_quantity` else `0` | Binary (`0/1`) | Indicates possible **censored demand** (true demand may be higher). |
| **Stockout-Risk Rate (%)** | `(SUM(is_stockout_risk) / COUNT(*)) × 100` | `%` | Evaluated across item/slot observations (`n`). |
| **Category Revenue Share (%)** | `(Category Revenue / Total Revenue) × 100` | `%` | Must sum to `100%` (±rounding tolerance `0.01%`). |
| **Average Rating** | `AVG(rating)` (rounded to 2 decimals) | `1–5` scale | Display alongside `feedback_count (n)`; `NULL` if `n = 0` (`Fruit Bowl`). |
| **Waiting Time P90** | 90th percentile of `wait_minutes` | Minutes | Captures peak-queue tail experience better than mean alone. |
| **High-Wait Flag** | `wait_minutes > 18` (configurable threshold) | Boolean | Initial threshold aligned with observed `2–24 min` feedback range. |
| **Best-Selling / Slow-Moving** | Top quartile / Top-5 vs. Bottom quartile / Bottom-5 (configurable) | Label | Reported separately by **units** and **revenue** so low-price staples aren't obscured. |

---

## 5. Evidence-Based Recommendation Framework

Recommendations generated in later phases follow a transparent, configurable decision matrix:

| Signal Pattern | Evidence Thresholds (Configurable Defaults) | Recommended Action | Caveat to Surface |
|---|---|---|---|
| **Chronic Over-Preparation** | High `waste_rate` (e.g., `≥ 20%`) AND low `stockout_risk_rate` | Reduce base prep batch incrementally (e.g., pilot `10–15%` trim) and monitor sell-outs. | Verify day-of-week effect before global cuts. |
| **High Stockout Risk / Censored Demand** | High `stockout_risk_rate` (e.g., `≥ 60%`) AND strong demand or rating (`≥ 3.5`) | Increase buffer prep modestly on peak slots to capture unmet demand without overshooting. | True demand above `prepared_quantity` is unobserved. |
| **High Demand, Slow Service** | High units sold AND elevated mean/P90 wait time (e.g., `P90 > 18 min`) | Pre-batch components, add express counter lane during peak slot, or simplify plating. | Feedback lacks `time_slot`; verify which slot queues peak. |
| **Low Demand & Low Rating** | Slow mover AND `avg_rating < 3.5` (with `n ≥ 3` feedback rows) | Review recipe quality/pricing or test rotating menu replacement. | Do not act solely on `n = 1` or `n = 2` reviews. |
| **Missing Feedback Coverage** | `feedback_count == 0` (currently `Fruit Bowl`) | Encourage targeted feedback collection before judging student satisfaction. | Absence of feedback ≠ poor satisfaction. |
| **Strong Performer** | High sell-through, low waste, `avg_rating ≥ 4.0` | Retain as core menu anchor; consider pairing in combo offers with slower items. | Track cost margin once COGS data is added. |

---

## 6. Reporting Cadence & Deliverable Formats (Future Execution)

| Deliverable | Format | Intended Audience | Suggested Live Cadence |
|---|---|---|---|
| **Executive KPI Summary** | Markdown + CSV | Canteen Manager, Admin | Daily / Weekly |
| **Visual Analytics Pack (`CH-01` to `CH-08`)** | Static PNG (`outputs/charts/`) | All Stakeholders | Weekly / Monthly Review |
| **Actionable Recommendations Brief** | Markdown (`outputs/reports/`) | Manager & Kitchen Lead | Weekly |
| **Data Quality Quarantine Report** | CSV (`data/processed/`) | Data Analyst / Billing Staff | Every Pipeline Run |
| **SQLite Analytical Warehouse** | `campus_pulse.db` | Data Analyst / Automated Tools | Every Pipeline Run |

---

## 7. Project Limitations & Known Data Gaps

| # | Limitation / Data Gap | Impact on Analytics | Handling / Mitigation in Scope |
|---|---|---|---|
| 1 | **Synthetic 12-Day Dataset** | Too short to capture exam periods, holidays, weather, or semester-long seasonality. | Clearly label all outputs as synthetic demonstration insights; never extrapolate annual forecasts. |
| 2 | **No COGS / Recipe Cost Data** | Cannot compute true profit margin, contribution margin, or actual ingredient waste cost. | Report **unsold units** and **estimated unsold retail value (INR)** explicitly distinct from profit/cost loss. |
| 3 | **Feedback Missing `time_slot` and `transaction_id`** | Cannot correlate waiting times directly to `Breakfast` vs. `Lunch` vs. `Evening` or specific days' queues. | Aggregate feedback strictly at `item` level; prohibit unsafe joins to `fact_sales` rows. |
| 4 | **Zero Feedback for `Fruit Bowl`** | Cannot evaluate rating or wait-time experience for 1 of 15 menu items. | Preserve via `LEFT JOIN` with `n = 0` and flag as a data-collection gap. |
| 5 | **Small Feedback Sample (`48` valid rows)** | Per-item sample counts (`n ≈ 2–5`) limit statistical power and widen variance. | Always display `n` beside averages; avoid definitive claims on low-count items. |
| 6 | **Demand Censoring on Sell-Outs** | 70/144 observations (`48.6%`) hit `sold == prepared`, masking true peak demand. | Flag `is_stockout_risk` everywhere; avoid naive mean demand estimates without censoring notes. |
| 7 | **No Individual Receipt / Basket Data** | Sales are pre-aggregated per `(date, slot, item)`; cannot perform market-basket / combo association analysis. | Keep combo ideas qualitative rather than claiming co-purchase lift. |
| 8 | **No External Context Factors** | No academic calendar, weather, festival, or campus event attributes. | Document as contextual gap and candidate enhancement. |
| 9 | **Static Batch, Single-Canteen Scope** | No live alerting, multi-outlet comparison, or real-time queue displays. | Modular architecture supports future expansion cleanly. |

---

## 8. Future Enhancements Roadmap

### 8.1 Short-Term (Post-Phase 6 Quick Wins)
- **Automated Excel / PDF Reports:** Use pre-installed `openpyxl` and `reportlab` to export formatted multi-sheet workbooks and printable PDF briefs.
- **Configurable CLI Arguments:** Add date-range filtering (`--start-date`, `--end-date`) and threshold tuning via YAML/TOML config.
- **Scheduled Daily Runs:** Automate local execution via Windows Task Scheduler or cron with email/file summary alerts on DQ anomalies.

### 8.2 Medium-Term (Data & Experience Expansion)
- **Enhanced Data Capture:** Add `transaction_id`, `time_slot`, and timestamp to feedback forms (e.g., QR code printed on receipts) so wait times can be pinpointed by slot and peak hour.
- **COGS & Margin Layer:** Add ingredient/recipe cost master table to calculate true gross profit, margin mix, and actual food-waste cost (INR).
- **Interactive Dashboard:** Build a lightweight Streamlit or Power BI dashboard directly on top of `campus_pulse.db` analytical views.
- **NLP Feedback Analysis:** Move beyond fixed synthetic comment strings to automated sentiment scoring and topic extraction on real student free-text reviews.
- **External Calendar Enrichment:** Integrate exam schedules, holidays, weekends, and weather data to explain demand spikes and drops.

### 8.3 Long-Term (Smart Canteen Intelligence)
- **Demand Forecasting Models:** Once 6–12+ months of real data exist, implement time-series/ML forecasting (e.g., Prophet, LightGBM, censored-demand adjustments) to automate prep-quantity recommendations.
- **Market-Basket / Combo Optimization:** Capture individual receipt lines to discover frequent pairings (e.g., Tea + Samosa) and design data-backed combo pricing.
- **Inventory & Supplier Linkage:** Connect prep forecasts to raw-material stock levels, shelf-life tracking, and reorder alerts.
- **Multi-Canteen Scaling:** Extend schema with `canteen_id` and migrate warehouse storage to PostgreSQL or DuckDB/Parquet for campus-wide analytics.

---

## 9. Related Documents

- [problem_statement.md](file:///D:/Campus_Pulse/docs/problem_statement.md) — Core operational challenges and root causes.
- [objectives.md](file:///D:/Campus_Pulse/docs/objectives.md) — Goals, KPIs, and scope boundaries.
- [architecture.md](file:///D:/Campus_Pulse/docs/architecture.md) — SQLite views, ER diagram, and anti-fan-out join strategy.
