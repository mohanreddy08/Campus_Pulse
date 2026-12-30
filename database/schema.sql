-- =============================================================================
-- Campus Pulse – Smart Canteen & Student Experience Analytics
-- Local SQLite Relational Schema (Phase 6)
-- =============================================================================
-- Notes:
-- 1. Always execute `PRAGMA foreign_keys = ON;` on every SQLite connection.
-- 2. Grain of `sales`: exactly one row per (order_date, time_slot, item_id).
--    The UNIQUE constraint enforces no double-counting of prepared_quantity
--    or sold_quantity across duplicate transactions.
-- 3. Grain of `feedback`: one row per feedback_id (no time_slot/transaction_id).
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- 1. Pipeline execution audit table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id                TEXT PRIMARY KEY,
    started_at            TEXT NOT NULL,
    finished_at           TEXT,
    status                TEXT NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    menu_count            INTEGER NOT NULL DEFAULT 0 CHECK (menu_count >= 0),
    sales_loaded_count    INTEGER NOT NULL DEFAULT 0 CHECK (sales_loaded_count >= 0),
    feedback_loaded_count INTEGER NOT NULL DEFAULT 0 CHECK (feedback_loaded_count >= 0),
    rejected_loaded_count INTEGER NOT NULL DEFAULT 0 CHECK (rejected_loaded_count >= 0),
    notes                 TEXT
);

-- -----------------------------------------------------------------------------
-- 2. Menu master dimension table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS menu (
    item_id        INTEGER PRIMARY KEY CHECK (item_id > 0),
    item           TEXT NOT NULL UNIQUE COLLATE NOCASE,
    category       TEXT NOT NULL CHECK (category IN ('Meals', 'Snacks', 'Beverages')),
    standard_price REAL NOT NULL CHECK (standard_price > 0),
    is_vegetarian  INTEGER NOT NULL CHECK (is_vegetarian IN (0, 1)),
    loaded_at      TEXT NOT NULL
);

-- -----------------------------------------------------------------------------
-- 3. Cleaned sales observations fact table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sales (
    transaction_id    TEXT PRIMARY KEY,
    order_date        TEXT NOT NULL,
    order_time        TEXT NOT NULL,
    item_id           INTEGER NOT NULL,
    quantity          INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price        REAL NOT NULL CHECK (unit_price >= 0),
    sold_quantity     INTEGER NOT NULL CHECK (sold_quantity >= 0),
    prepared_quantity INTEGER NOT NULL CHECK (prepared_quantity >= 0),
    time_slot         TEXT NOT NULL CHECK (time_slot IN ('Breakfast', 'Lunch', 'Evening')),
    run_id            TEXT NOT NULL,
    CHECK (sold_quantity <= prepared_quantity),
    UNIQUE (order_date, time_slot, item_id),
    FOREIGN KEY (item_id) REFERENCES menu(item_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (run_id)  REFERENCES pipeline_runs(run_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- -----------------------------------------------------------------------------
-- 4. Cleaned student feedback fact table
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id  TEXT PRIMARY KEY,
    order_date   TEXT NOT NULL,
    item_id      INTEGER NOT NULL,
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    wait_minutes REAL NOT NULL CHECK (wait_minutes >= 0),
    comment      TEXT,
    run_id       TEXT NOT NULL,
    FOREIGN KEY (item_id) REFERENCES menu(item_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (run_id)  REFERENCES pipeline_runs(run_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- -----------------------------------------------------------------------------
-- 5. Quarantine table for rejected / duplicate records
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rejected_records (
    reject_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id           TEXT NOT NULL,
    source_table     TEXT NOT NULL CHECK (source_table IN ('menu', 'sales', 'feedback')),
    source_line      INTEGER,
    record_id        TEXT,
    rejection_reason TEXT NOT NULL,
    raw_payload      TEXT NOT NULL,
    payload_hash     TEXT NOT NULL UNIQUE,
    rejected_at      TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(run_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- -----------------------------------------------------------------------------
-- Helpful analytical indexes
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_sales_order_date ON sales(order_date);
CREATE INDEX IF NOT EXISTS idx_sales_time_slot  ON sales(time_slot);
CREATE INDEX IF NOT EXISTS idx_sales_item_id    ON sales(item_id);

CREATE INDEX IF NOT EXISTS idx_feedback_item_id    ON feedback(item_id);
CREATE INDEX IF NOT EXISTS idx_feedback_order_date ON feedback(order_date);

CREATE INDEX IF NOT EXISTS idx_rejected_source_table ON rejected_records(source_table);
