CREATE TABLE IF NOT EXISTS production_records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_row_number INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    cycle_time REAL NOT NULL CHECK (cycle_time >= 0),
    production_status TEXT NOT NULL CHECK (production_status IN ('Completed', 'Rejected', 'Downtime')),
    defect_count INTEGER NOT NULL CHECK (defect_count >= 0),
    temperature REAL NOT NULL,
    has_alert INTEGER NOT NULL DEFAULT 0 CHECK (has_alert IN (0, 1)),
    alert_reason TEXT
);

CREATE TABLE IF NOT EXISTS rejected_records (
    rejection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_row_number INTEGER NOT NULL,
    raw_timestamp TEXT,
    raw_machine_id TEXT,
    raw_product_id TEXT,
    raw_cycle_time TEXT,
    raw_production_status TEXT,
    raw_defect_count TEXT,
    raw_temperature TEXT,
    error_reason TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp TEXT NOT NULL DEFAULT (datetime('now')),
    source_file TEXT NOT NULL,
    total_input_records INTEGER NOT NULL,
    valid_records INTEGER NOT NULL,
    error_records INTEGER NOT NULL,
    error_percentage REAL NOT NULL,
    avg_cycle_time REAL NOT NULL,
    total_defects INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_prod_machine ON production_records(machine_id);
CREATE INDEX IF NOT EXISTS idx_prod_timestamp ON production_records(timestamp);
CREATE INDEX IF NOT EXISTS idx_prod_status ON production_records(production_status);