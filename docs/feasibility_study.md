# Feasibility Study

**Project:** Campus Pulse – Smart Canteen & Student Experience Analytics  
**Phase:** Phase 1 – Project Initialization & Requirement Analysis  
**Version:** 1.0  
**Date:** 2026-12-30  

---

## 1. Executive Summary

This feasibility study evaluates **Campus Pulse – Smart Canteen & Student Experience Analytics** across five dimensions: **Technical, Economic, Operational, Schedule, and Legal/Privacy**. Based on the existing local environment (`Python 3.13.12`, pre-installed libraries, bundled `SQLite 3.50.4`, zero licensing cost) and realistic project scope, the project is rated **HIGHLY FEASIBLE** for local laptop development and demonstration.

---

## 2. Technical Feasibility

### 2.1 Technology Stack & Environment Readiness

| Component | Selected Technology | Installed Version | Readiness | Justification |
|---|---|---|---|---|
| **Language** | Python | `3.13.12` | Ready | Industry standard for data engineering pipelines; clean readability and rich ecosystem. |
| **Data Processing** | Pandas / NumPy | `3.1.2` / `2.6.0` | Ready | Vectorized CSV/JSON ingestion, validation, deduplication, enrichment, and KPI calculation. |
| **Relational Storage** | SQLite (`sqlite3`) | `3.50.4` | Ready | Zero-configuration, serverless, ACID-compliant relational DB with FK and `CHECK` constraints. |
| **Visualization** | Matplotlib | `3.11.2` | Ready | Deterministic local PNG/SVG generation with full styling and annotation control. |
| **Testing** | Pytest | `9.2.0` | Ready | Expressive fixture-based unit, DQ, DB integrity, and integration testing. |
| **Exchange Formats** | CSV & JSON | Built-in / Pandas | Ready | Matches existing raw files (`sales.csv`, `feedback.csv`, `menu.json`) and stakeholder tools. |
| **Optional Reporting** | `openpyxl` / `reportlab` | `3.1.5` / `5.2.0` | Ready (Optional) | Pre-installed in [requirements.txt](file:///D:/Campus_Pulse/requirements.txt) if Excel/PDF exports are added later. |

### 2.2 Hardware & Volume Capacity

- **Current Dataset Footprint:** `~14 KB` total across all three raw files (`sales.csv`: 9.88 KB, `feedback.csv`: 2.54 KB, `menu.json`: 1.98 KB).
- **Target Laptop Requirements:** Any modern laptop with `≥ 4 GB RAM`, `≥ 500 MB` free disk space (for `venv`, SQLite DB, charts, and logs), and a standard dual-core CPU.
- **Growth Margin:** Python + Pandas + SQLite comfortably handles up to **millions of rows** (multiple years of canteen history) on a local machine before requiring distributed engines (e.g., DuckDB/Spark) or client-server databases (e.g., PostgreSQL).

### 2.3 Technical Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Pandas 3.x API differences** (e.g., Copy-on-Write / string dtype behavior) | Medium | Low–Medium | Verify all DataFrame transforms with `pytest`; avoid chained assignment and deprecated pandas APIs. |
| **SQLite Foreign Keys disabled by default** | High (if omitted) | High | Explicitly execute `PRAGMA foreign_keys = ON;` on every SQLite connection helper. |
| **Join fan-out inflating sales or waste totals** | Medium | High | Keep `fact_sales` and `fact_feedback` strictly separated; aggregate each table to its target grain before combining. |
| **Non-idempotent DB reloads duplicating rows** | Medium | High | Use unique constraints plus transactional stage-and-replace or upsert patterns keyed on `transaction_id` / `feedback_id`. |
| **Matplotlib headless backend issues** | Low | Low | Explicitly set non-interactive backend (`Agg`) when rendering charts to files in scripts/tests. |

**Technical Verdict:** **Feasible (High Confidence).**

---

## 3. Economic Feasibility

### 3.1 Cost Breakdown (Local Project)

| Cost Category | Estimated Cost (INR) | Notes |
|---|---|---|
| **Software Licenses (Python, Pandas, NumPy, SQLite, Matplotlib, Pytest)** | ₹0 | 100% free and open-source software. |
| **Cloud / Server Hosting** | ₹0 | Runs fully offline on an existing local laptop. |
| **External APIs / Paid SaaS Tools** | ₹0 | No external APIs or paid subscriptions needed. |
| **Hardware Acquisition** | ₹0 | Uses developer's existing workstation. |
| **Total Capital / Operational Software Cost** | **₹0** | Zero direct expenditure required. |

### 3.2 Illustrative Business Value & ROI Potential (Real-World Deployment)

> **Important Note:** The raw dataset in [data/raw/](file:///D:/Campus_Pulse/data/raw/README.txt) contains *selling prices*, not ingredient/recipe costs (COGS), and is *synthetic*. Therefore, exact real-world monetary ROI cannot be calculated from this dataset alone.

In a live college canteen adopting this analytical workflow:

- **Waste Reduction Lever:** Even a modest **10–20% reduction** in daily unsold food preparation directly cuts perishable ingredient spend and disposal costs.
- **Stockout Recovery Lever:** Adjusting prep upward on chronically sold-out items (items showing frequent `sold_quantity == prepared_quantity`) captures lost break-time revenue without expanding physical space.
- **Service Efficiency Lever:** Reallocating prep/counter staffing to peak slots reduces queues, encouraging repeat student visits rather than off-campus alternatives.
- **Benefit-to-Cost Ratio:** With near-zero software cost and modest setup effort (periodic CSV/JSON export from an existing billing sheet), break-even in a real canteen setting is achievable within weeks of disciplined prep adjustments.

**Economic Verdict:** **Highly Feasible (Zero Direct Tooling Cost).**

---

## 4. Operational Feasibility

### 4.1 User & Workflow Alignment

- **Canteen Manager:** Consumes concise visual charts and bullet-point recommendations (no SQL or Python knowledge required to read PNG charts, CSV summaries, or Markdown briefs).
- **Kitchen / Prep Staff:** Receives straightforward next-day prep guidance (e.g., *"Consider trimming Veg Puff breakfast prep; consider increasing Idli/Tea capacity during peak sell-out slots"*).
- **Data Analyst / Project Owner:** Operates the pipeline via a single documented command and reviews quarantined rows in a readable CSV audit file.

### 4.2 Practical Adoption Challenges & Mitigations

| Operational Challenge | Mitigation Strategy |
|---|---|
| Manual entry errors in real canteen logs | Automated quarantine report pinpoints exact bad rows and reason codes for fast feedback to staff. |
| Lack of real-time feedback submission | Keep feedback optional and lightweight (e.g., QR-linked form added in future phase) without blocking sales analytics. |
| Resistance to changing familiar prep habits | Start with advisory, evidence-backed recommendations ("pilot on 3–5 top items") rather than rigid mandates. |
| Zero technical skills among canteen staff | Deliver human-readable outputs (labeled charts, plain-English tables, simple summary briefs). |

**Operational Verdict:** **Feasible (Low Adoption Barrier for Local Analytics; Moderate Change Management if Rolled Out Live).**

---

## 5. Schedule Feasibility

Assuming focused solo development on a local laptop (~2–4 hours per phase, ~15–25 total engineering hours across all phases):

```mermaid
flowchart LR
    W1["Phase 1: Requirements (Done / 1 session)"] --> W2["Phase 2: Scaffolding and Config (0.5 day)"]
    W2 --> W3["Phase 3: Ingestion, DQ and Cleaning (1 day)"]
    W3 --> W4["Phase 4: SQLite Schema and Views (1 day)"]
    W4 --> W5["Phase 5: Analytics, Charts and Recs (1-1.5 days)"]
    W5 --> W6["Phase 6: Pytest, QA and Documentation (1 day)"]
```

| Phase | Estimated Effort | Core Milestone | Schedule Risk |
|---|---|---|---|
| **Phase 1** – Init & Requirements | ~2 hours | 7 approved Markdown docs in `docs/` | None (in finalization) |
| **Phase 2** – Scaffolding & Config | ~1–2 hours | Repo folders, `config`, logger skeleton | Low |
| **Phase 3** – Ingestion, DQ & Cleaning | ~3–5 hours | Verified loaders, quarantine CSV, enriched outputs | Low–Medium (careful edge-case handling) |
| **Phase 4** – SQLite Warehouse & Views | ~3–4 hours | DDL, idempotent loader, 5 analytical SQL views | Low |
| **Phase 5** – Analytics, Charts & Recs | ~4–6 hours | KPI summaries, Matplotlib PNG suite, recommendations brief | Medium (chart polish & narrative clarity) |
| **Phase 6** – Testing & Final Verification | ~3–4 hours | Comprehensive `pytest` suite & final runbook | Low |
| **Total** | **~16–23 hours** | Complete, tested local analytics solution | **Comfortable within 1–2 weeks** |

**Schedule Verdict:** **Highly Feasible (Low Risk).**

---

## 6. Legal, Ethical & Data Privacy Feasibility

- **Synthetic Data Compliance:** The staged dataset contains **no real students, staff, transactions, or college records**, per [data/raw/README.txt](file:///D:/Campus_Pulse/data/raw/README.txt).
- **Privacy-by-Design:** No personally identifiable information (name, roll number, phone, email, card/UPI ID) is collected, processed, or stored.
- **Future Live Use Considerations:** If transitioned to a real campus canteen later, administrators must anonymize feedback submissions, publish a transparent collection notice, and follow institutional data retention policies (aligned with applicable regulations such as India's DPDP Act).

**Legal / Privacy Verdict:** **Feasible (No Compliance Blockers for Synthetic Scope).**

---

## 7. Overall Feasibility Scorecard & Recommendation

| Dimension | Rating | Summary |
|---|---|---|
| **Technical** | **5 / 5** | Python 3.13 stack and SQLite are pre-installed, lightweight, and well-suited. |
| **Economic** | **5 / 5** | ₹0 software/hosting cost; strong real-world waste-reduction upside. |
| **Operational** | **4 / 5** | Easy local execution and readable outputs; live rollout requires light staff training. |
| **Schedule** | **5 / 5** | Clear 6-phase modular roadmap fits comfortably inside 1–2 weeks. |
| **Legal & Privacy** | **5 / 5** | Purely synthetic, zero PII, offline execution. |
| **Overall Decision** | **GO** | **Proceed to Phase 2 (Project Scaffolding & Configuration) upon Phase 1 sign-off.** |

---

## 8. Related Documents

- [objectives.md](file:///D:/Campus_Pulse/docs/objectives.md) — Phased roadmap and project scope.
- [project_requirements.md](file:///D:/Campus_Pulse/docs/project_requirements.md) — Environment inventory and requirements.
- [solution_approach.md](file:///D:/Campus_Pulse/docs/solution_approach.md) — Detailed technical design plan.
