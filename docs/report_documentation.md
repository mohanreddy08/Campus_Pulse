# Analytical Report Documentation

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 9 – Analytical Report Generation  
**Implementation:** [src/report_generator.py](file:///D:/Campus_Pulse/src/report_generator.py)  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Generated Report Deliverables (`output/reports/`)

| Format | File Path | Size | Highlights |
|---|---|---:|---|
| **HTML** | [campus_pulse_report.html](file:///D:/Campus_Pulse/output/reports/campus_pulse_report.html) | `602,892 bytes` | Self-contained offline report with all 5 PNG charts embedded as base64 data URIs (no external CDN/image dependencies). |
| **PDF** | [campus_pulse_report.pdf](file:///D:/Campus_Pulse/output/reports/campus_pulse_report.pdf) | `501,883 bytes` | Styled **6-page** A4 ReportLab executive report with KPI cards, repeating table headers, embedded charts, and page footers. |
| **CSV** | [analysis_summary.csv](file:///D:/Campus_Pulse/output/reports/analysis_summary.csv) | `3,731 bytes` | Tidy spreadsheet-ready KPI, observation, and recommendation summary (`35` data rows). |

---

## 2. Report Structure (All 15 Required Elements Covered)

1. **Title & Reporting Period:** Header banner displaying project title, reporting window (`2026-11-02` to `2026-11-13`, `12` operating days), UTC generation timestamp, and synthetic-data disclaimer.
2. **Executive Summary:** Non-technical manager narrative with 4 KPI cards (`INR 240,495`, `6,442` units, `1,380` unsold / `17.6%`, `3.75/5` rating).
3. **Data Quality Summary:** Original vs. validated vs. quarantined counts (`15` menu, `152→144+8` sales, `53→48+5` feedback).
4. **Overall Sales Performance:** Total revenue, units sold, weighted/unweighted avg price, volume vs. revenue leaders, slow mover.
5. **Best-Selling & Slow-Moving Items:** Top 5 & Bottom 5 tables.
6. **Daily Sales Analysis:** Full 12-day table, peak revenue/unit days, weekday vs. weekend averages.
7. **Time-Slot Demand Analysis:** `Breakfast`, `Lunch`, `Evening` prepared/sold/unsold, waste %, revenue, and sell-out risk.
8. **Category-Wise Revenue:** `Meals`, `Snacks`, `Beverages` revenue, share %, units, and waste %.
9. **Food Wastage Analysis:** `Prepared - Sold` rule, `INR 44,205` unsold retail value (non-COGS), `70/144` sell-out risk, top 8 item-slot leftovers.
10. **Student Satisfaction Analysis:** Wait-band breakdown (`Fast`/`Moderate`/`High`), all 15 menu items (`Fruit Bowl` = `No feedback`), exploratory correlation (`r=-0.59`, `ρ=-0.64`).
11. **Charts & Visual Evidence:** All 5 Phase 8 PNG charts embedded cleanly in both HTML and PDF.
12. **Three Important Observations:** Dynamically generated from live metrics (revenue concentration vs. volume, slot waste vs. sell-outs, wait time vs. rating relationship).
13. **Two Evidence-Based Recommendations:** Dynamically grounded in live top-waste / sell-out / high-wait metrics (`Coffee in Breakfast`: `151` unsold / `29.6%` waste; `Lunch`: `27/48` sell-outs; `12` waits `>18 min` averaging `2.92/5`).
14. **Project Limitations:** 12-day synthetic scope, no COGS, unlinked feedback grain, small `n=48` / `Fruit Bowl` gap, `48.61%` sell-out censoring, no basket data.
15. **Conclusion:** Plain-English summary for the canteen manager.

---

## 3. PDF Page Layout (Visually Verified)

| Page | Contents |
|---|---|
| **Page 1** | Header Banner, Executive Summary + KPI Cards, Data Quality Summary, Overall Sales, Top 5 & Bottom 5 Items |
| **Page 2** | Daily Sales (12-day table), Time-Slot Demand, Category Revenue, Top 8 Item-Slot Leftovers |
| **Page 3** | Student Satisfaction (Wait-Band Table + All 15 Menu Items Feedback Table) |
| **Page 4** | Figure 1 (`top_selling_items.png`) & Figure 2 (`daily_sales_trend.png`) |
| **Page 5** | Figure 3 (`category_revenue.png`) & Figure 4 (`food_wastage.png`) |
| **Page 6** | Figure 5 (`waiting_time_rating.png`), Three Observations, Two Recommendations, Project Limitations, Conclusion |

---

## 4. Reproducibility & Verification

Run from project root:
```powershell
.\venv\Scripts\python.exe -m src.report_generator
```

Verified checks:
- Zero hardcoded metrics or invented figures — all numbers flow from `src.analysis`, `src.database`, and `src.visuals`.
- HTML report verified to embed exactly `5` base64 PNG charts (`data:image/png;base64,`).
- PDF visually inspected across all **6 pages**: no overlapping labels, no clipped charts, no orphaned headings, clean pagination and page footers.
- HTML escaping (`html.escape`) and ReportLab XML escaping (`xml.sax.saxutils.escape`) applied across dynamic text fields.

---

## 5. Related Documents

- [analysis_methodology.md](file:///D:/Campus_Pulse/docs/analysis_methodology.md) — Exact analytical formulas and SQL cross-verification.
- [visualization_guide.md](file:///D:/Campus_Pulse/docs/visualization_guide.md) — Chart design standards and insights.
