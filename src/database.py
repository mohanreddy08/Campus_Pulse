"""SQLite database storage and verification module for Campus Pulse.

Implements local persistence in ``database/campus_pulse.db`` with:
- Foreign key enforcement (``PRAGMA foreign_keys = ON`` on every connection)
- Parameterized SQL queries exclusively
- Transactional commit / rollback safety and exception handling
- Idempotent loading (repeated runs never create duplicate rows)
- Verification queries reconciling database counts with accepted datasets

Run directly from project root:
    python -m src.database
"""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from src import config
from src.file_loader import load_menu
from src.utils import ensure_parent_dir, get_utc_timestamp_iso, setup_logger, validate_file_exists
from src.validation import build_menu_lookup

logger = logging.getLogger("campus_pulse.database")


def generate_run_id() -> str:
    """Create a unique, readable pipeline run identifier."""
    stamp = get_utc_timestamp_iso().replace("-", "").replace(":", "").replace("T", "_").rstrip("Z")
    return f"run_{stamp}_{uuid.uuid4().hex[:6]}"


def _compute_payload_hash(
    source_table: str,
    source_line: int | None,
    record_id: str,
    rejection_reason: str,
    raw_payload: str,
) -> str:
    """Return a deterministic SHA-256 fingerprint for idempotent quarantine loading."""
    canonical = f"{source_table}|{source_line}|{record_id}|{rejection_reason}|{raw_payload}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@contextmanager
def get_connection(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection with foreign keys enabled and row dict access."""
    target = ensure_parent_dir(Path(db_path) if db_path is not None else config.DATABASE_PATH)
    conn = sqlite3.connect(str(target), timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
    finally:
        conn.close()


def initialize_schema(
    db_path: Path | str | None = None,
    schema_path: Path | str | None = None,
) -> None:
    """Execute ``database/schema.sql`` idempotently to create tables and indexes."""
    sql_file = validate_file_exists(
        Path(schema_path) if schema_path is not None else config.SCHEMA_SQL_PATH,
        description="SQLite schema file",
    )
    schema_sql = sql_file.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        try:
            conn.executescript(schema_sql)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.commit()
            logger.info("Initialized SQLite schema from %s", sql_file.name)
        except sqlite3.Error as exc:
            conn.rollback()
            logger.error("Failed to initialize database schema: %s", exc)
            raise


def _load_menu_records(conn: sqlite3.Connection, menu_df: pd.DataFrame, loaded_at: str) -> int:
    """Upsert menu master rows preserving existing valid entries if unchanged."""
    menu_lookup = build_menu_lookup(menu_df)
    params = [
        (
            entry["item_id"],
            entry["item"],
            entry["category"],
            entry["standard_price"],
            1 if entry["is_vegetarian"] else 0,
            loaded_at,
        )
        for entry in sorted(menu_lookup.values(), key=lambda e: e["item_id"])
    ]
    conn.executemany(
        """
        INSERT INTO menu (item_id, item, category, standard_price, is_vegetarian, loaded_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(item_id) DO UPDATE SET
            item = excluded.item,
            category = excluded.category,
            standard_price = excluded.standard_price,
            is_vegetarian = excluded.is_vegetarian
        """,
        params,
    )
    return len(params)


def _load_sales_records(
    conn: sqlite3.Connection,
    sales_df: pd.DataFrame,
    run_id: str,
) -> int:
    """Insert cleaned sales observations idempotently without duplicating natural keys."""
    if sales_df.empty:
        return 0
    params = [
        (
            str(row["transaction_id"]),
            str(row["order_date"]),
            str(row["order_time"]),
            int(row["item_id"]),
            int(row["quantity"]),
            float(row["unit_price"]),
            int(row["sold_quantity"]),
            int(row["prepared_quantity"]),
            str(row["time_slot"]),
            run_id,
        )
        for _, row in sales_df.iterrows()
    ]
    conn.executemany(
        """
        INSERT INTO sales (
            transaction_id, order_date, order_time, item_id,
            quantity, unit_price, sold_quantity, prepared_quantity,
            time_slot, run_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(transaction_id) DO NOTHING
        """,
        params,
    )
    return len(params)


def _load_feedback_records(
    conn: sqlite3.Connection,
    feedback_df: pd.DataFrame,
    run_id: str,
) -> int:
    """Insert cleaned feedback records idempotently preserving previously stored valid rows."""
    if feedback_df.empty:
        return 0
    params = [
        (
            str(row["feedback_id"]),
            str(row["order_date"]),
            int(row["item_id"]),
            int(row["rating"]),
            float(row["wait_minutes"]),
            "" if pd.isna(row["comment"]) else str(row["comment"]),
            run_id,
        )
        for _, row in feedback_df.iterrows()
    ]
    conn.executemany(
        """
        INSERT INTO feedback (
            feedback_id, order_date, item_id, rating, wait_minutes, comment, run_id
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(feedback_id) DO NOTHING
        """,
        params,
    )
    return len(params)


def _load_rejected_records(
    conn: sqlite3.Connection,
    source_table: str,
    rejected_df: pd.DataFrame,
    id_column: str,
    run_id: str,
    rejected_at: str,
) -> int:
    """Insert rejected rows idempotently using a deterministic payload hash."""
    if rejected_df.empty:
        return 0

    meta_cols = {"row_index", "source_line", "rejection_reason"}
    payload_cols = [c for c in rejected_df.columns if c not in meta_cols]

    params: list[tuple[Any, ...]] = []
    for _, row in rejected_df.iterrows():
        raw_dict = {col: ("" if pd.isna(row[col]) else row[col]) for col in payload_cols}
        raw_payload = json.dumps(raw_dict, sort_keys=True, ensure_ascii=False, default=str)
        source_line = None if pd.isna(row.get("source_line")) else int(row["source_line"])
        record_id = "" if pd.isna(row.get(id_column)) else str(row[id_column])
        reason = str(row["rejection_reason"])
        payload_hash = _compute_payload_hash(
            source_table, source_line, record_id, reason, raw_payload
        )
        params.append(
            (run_id, source_table, source_line, record_id, reason, raw_payload, payload_hash, rejected_at)
        )

    conn.executemany(
        """
        INSERT INTO rejected_records (
            run_id, source_table, source_line, record_id,
            rejection_reason, raw_payload, payload_hash, rejected_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(payload_hash) DO NOTHING
        """,
        params,
    )
    return len(params)


def _read_csv_if_present(file_path: Path, description: str, preserve_strings: bool = False) -> pd.DataFrame:
    """Read a processed or rejected CSV file cleanly after verifying existence."""
    target = validate_file_exists(file_path, description=description)
    if preserve_strings:
        return pd.read_csv(target, dtype=str, keep_default_na=False, encoding="utf-8")
    return pd.read_csv(target, encoding="utf-8")


def load_all_to_database(
    db_path: Path | str | None = None,
    schema_path: Path | str | None = None,
    menu_df: pd.DataFrame | None = None,
    cleaned_sales_df: pd.DataFrame | None = None,
    cleaned_feedback_df: pd.DataFrame | None = None,
    rejected_sales_df: pd.DataFrame | None = None,
    rejected_feedback_df: pd.DataFrame | None = None,
    notes: str = "Phase 6 database load",
) -> str:
    """Initialize schema and atomically load menu, cleaned, and rejected datasets."""
    initialize_schema(db_path=db_path, schema_path=schema_path)

    menu_data = menu_df if menu_df is not None else load_menu()
    sales_data = (
        cleaned_sales_df
        if cleaned_sales_df is not None
        else _read_csv_if_present(config.CLEANED_SALES_PATH, "cleaned_sales.csv")
    )
    feedback_data = (
        cleaned_feedback_df
        if cleaned_feedback_df is not None
        else _read_csv_if_present(config.CLEANED_FEEDBACK_PATH, "cleaned_feedback.csv")
    )
    rej_sales_data = (
        rejected_sales_df
        if rejected_sales_df is not None
        else _read_csv_if_present(
            config.REJECTED_SALES_PATH, "rejected_sales.csv", preserve_strings=True
        )
    )
    rej_fb_data = (
        rejected_feedback_df
        if rejected_feedback_df is not None
        else _read_csv_if_present(
            config.REJECTED_FEEDBACK_PATH, "rejected_feedback.csv", preserve_strings=True
        )
    )

    run_id = generate_run_id()
    started_at = get_utc_timestamp_iso()

    with get_connection(db_path) as conn:
        try:
            conn.execute("BEGIN;")
            conn.execute(
                """
                INSERT INTO pipeline_runs (
                    run_id, started_at, status, notes
                ) VALUES (?, ?, ?, ?)
                """,
                (run_id, started_at, "RUNNING", notes),
            )

            menu_count = _load_menu_records(conn, menu_data, started_at)
            sales_count = _load_sales_records(conn, sales_data, run_id)
            feedback_count = _load_feedback_records(conn, feedback_data, run_id)
            rej_sales_count = _load_rejected_records(
                conn, "sales", rej_sales_data, "transaction_id", run_id, started_at
            )
            rej_fb_count = _load_rejected_records(
                conn, "feedback", rej_fb_data, "feedback_id", run_id, started_at
            )
            total_rejected = rej_sales_count + rej_fb_count

            finished_at = get_utc_timestamp_iso()
            conn.execute(
                """
                UPDATE pipeline_runs
                SET finished_at = ?,
                    status = ?,
                    menu_count = ?,
                    sales_loaded_count = ?,
                    feedback_loaded_count = ?,
                    rejected_loaded_count = ?
                WHERE run_id = ?
                """,
                (
                    finished_at,
                    "SUCCESS",
                    menu_count,
                    sales_count,
                    feedback_count,
                    total_rejected,
                    run_id,
                ),
            )
            conn.commit()
            logger.info(
                "Run %s committed: menu=%d, sales=%d, feedback=%d, rejected=%d",
                run_id,
                menu_count,
                sales_count,
                feedback_count,
                total_rejected,
            )
            return run_id
        except (sqlite3.Error, ValueError) as exc:
            conn.rollback()
            logger.error("Transaction rolled back for run %s: %s", run_id, exc)
            # Best-effort failure record outside rolled-back transaction
            try:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO pipeline_runs (
                        run_id, started_at, finished_at, status, notes
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (run_id, started_at, get_utc_timestamp_iso(), "FAILED", f"Error: {exc}"),
                )
                conn.commit()
            except sqlite3.Error:
                pass
            raise


def run_verification_queries(db_path: Path | str | None = None) -> dict[str, Any]:
    """Execute the 7 required SQL verification queries against SQLite."""
    with get_connection(db_path) as conn:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        total_sales_rows = conn.execute("SELECT COUNT(*) FROM sales;").fetchone()[0]
        total_feedback_rows = conn.execute("SELECT COUNT(*) FROM feedback;").fetchone()[0]
        total_menu_items = conn.execute("SELECT COUNT(*) FROM menu;").fetchone()[0]
        distinct_menu_items = conn.execute("SELECT COUNT(DISTINCT item) FROM menu;").fetchone()[0]
        distinct_sales_items = conn.execute("SELECT COUNT(DISTINCT item_id) FROM sales;").fetchone()[0]
        distinct_feedback_items = conn.execute(
            "SELECT COUNT(DISTINCT item_id) FROM feedback;"
        ).fetchone()[0]
        qty_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(quantity), 0) AS total_quantity_sold,
                COALESCE(SUM(sold_quantity), 0) AS total_sold_quantity,
                COALESCE(SUM(prepared_quantity), 0) AS total_prepared_quantity
            FROM sales;
            """
        ).fetchone()
        total_revenue = conn.execute(
            "SELECT ROUND(COALESCE(SUM(quantity * unit_price), 0), 2) FROM sales;"
        ).fetchone()[0]
        rejected_total = conn.execute("SELECT COUNT(*) FROM rejected_records;").fetchone()[0]
        rejected_by_source = [
            dict(r)
            for r in conn.execute(
                """
                SELECT source_table, COUNT(*) AS rejected_count
                FROM rejected_records
                GROUP BY source_table
                ORDER BY source_table;
                """
            ).fetchall()
        ]
        rejected_details = [
            dict(r)
            for r in conn.execute(
                """
                SELECT source_table, source_line, record_id, rejection_reason
                FROM rejected_records
                ORDER BY source_table, source_line;
                """
            ).fetchall()
        ]
        pipeline_run_count = conn.execute("SELECT COUNT(*) FROM pipeline_runs;").fetchone()[0]
        distinct_sales_grain = conn.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT order_date, time_slot, item_id FROM sales);"
        ).fetchone()[0]

    return {
        "foreign_keys_enabled": bool(fk_enabled),
        "total_sales_rows": int(total_sales_rows),
        "distinct_sales_grain_rows": int(distinct_sales_grain),
        "total_feedback_rows": int(total_feedback_rows),
        "total_menu_items": int(total_menu_items),
        "distinct_menu_items": int(distinct_menu_items),
        "distinct_items_in_sales": int(distinct_sales_items),
        "distinct_items_in_feedback": int(distinct_feedback_items),
        "total_quantity_sold": int(qty_row["total_quantity_sold"]),
        "total_sold_quantity": int(qty_row["total_sold_quantity"]),
        "total_prepared_quantity": int(qty_row["total_prepared_quantity"]),
        "total_revenue_inr": float(total_revenue),
        "rejected_records_total": int(rejected_total),
        "rejected_by_source": rejected_by_source,
        "rejected_details": rejected_details,
        "pipeline_runs_count": int(pipeline_run_count),
    }


def main() -> None:
    """CLI entry point to load cleaned/rejected data into SQLite and print verification."""
    setup_logger("campus_pulse", log_file=config.LOGS_DIR / "phase6_database.log")
    run_id = load_all_to_database()
    results = run_verification_queries()

    print("\n=== CAMPUS PULSE – SQLITE DATABASE VERIFICATION ===")
    print(f"Database path              : {config.DATABASE_PATH}")
    print(f"Latest run_id              : {run_id}")
    print(f"PRAGMA foreign_keys        : {results['foreign_keys_enabled']}")
    print(f"1. Total sales rows        : {results['total_sales_rows']} (distinct grain={results['distinct_sales_grain_rows']})")
    print(f"2. Total feedback rows     : {results['total_feedback_rows']}")
    print(f"3. Total menu items        : {results['total_menu_items']}")
    print(
        f"4. Distinct menu items     : {results['distinct_menu_items']} "
        f"(in sales={results['distinct_items_in_sales']}, in feedback={results['distinct_items_in_feedback']})"
    )
    print(
        f"5. Total quantity sold     : {results['total_quantity_sold']} "
        f"(sold_qty sum={results['total_sold_quantity']}, prepared_qty sum={results['total_prepared_quantity']})"
    )
    print(f"6. Total revenue (INR)     : {results['total_revenue_inr']:.2f}")
    print(f"7. Rejected records total  : {results['rejected_records_total']} | by_source={results['rejected_by_source']}")
    print(f"Pipeline runs logged       : {results['pipeline_runs_count']}")


if __name__ == "__main__":
    main()
