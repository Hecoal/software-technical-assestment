import sqlite3
import pandas as pd
from src.etl import transform, load, calculate_metrics


def _make_row(**overrides) -> dict:
    """Helper that returns a valid production record with optional overrides."""
    base = {
        "Timestamp": "2026-11-02 06:00:00",
        "Machine ID": "MC-001",
        "Product ID": "PRD-001",
        "Cycle Time": 50.0,
        "Production Status": "Completed",
        "Defect Count": 0,
        "Temperature": 45.0,
    }
    base.update(overrides)
    return base


def test_valid_records_and_downtime_zero_cycle():
    df = pd.DataFrame([
        _make_row(Timestamp="2026-11-02 06:00:00", **{"Machine ID": "MC-001", "Cycle Time": 50.0}),
        _make_row(Timestamp="2026-11-02 06:03:00", **{"Machine ID": "MC-002", "Cycle Time": 0.0, "Production Status": "Downtime"}),
    ])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 2
    assert len(df_errors) == 0


def test_hard_errors_are_quarantined():
    df = pd.DataFrame([
        _make_row(Timestamp="invalid_timestamp"),                       # Bad timestamp
        _make_row(Timestamp="2026-11-02 06:03:00", **{"Machine ID": None}),      # Missing machine
        _make_row(Timestamp="2026-11-02 06:06:00", **{"Cycle Time": -5.0}),      # Negative cycle time
        _make_row(Timestamp="2026-11-02 06:09:00", **{"Defect Count": -1}),      # Negative defects
        _make_row(Timestamp="2026-11-02 06:12:00", Temperature=None),            # Missing temperature
        _make_row(Timestamp="2026-11-02 06:15:00", **{"Cycle Time": 0.0}),       # 0.0 on Completed
    ])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 0
    assert len(df_errors) == 6


def test_exact_duplicate_keeps_first_and_quarantines_second():
    row = _make_row()
    df = pd.DataFrame([row, row])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 1
    assert len(df_errors) == 1


def test_temperature_outlier_is_flagged_as_alert_not_error():
    df = pd.DataFrame([
        _make_row(Temperature=145.0, **{"Defect Count": 1}),
    ])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 1
    assert len(df_errors) == 0
    assert bool(df_clean["temp_alert"].iloc[0]) is True


def test_calculate_metrics_and_sqlite_load(tmp_path):
    df = pd.DataFrame([
        _make_row(Timestamp="2026-11-02 06:00:00", **{"Machine ID": "MC-001", "Cycle Time": 40.0, "Defect Count": 1}),
        _make_row(Timestamp="2026-11-02 06:03:00", **{"Machine ID": "MC-002", "Cycle Time": 60.0, "Defect Count": 2}),
        _make_row(Timestamp="invalid_timestamp"),  # 1 error out of 4
        _make_row(Timestamp="2026-11-02 06:09:00", **{"Cycle Time": -5.0}),  # 2nd error out of 4
    ])

    df_clean, df_errors = transform(df)
    db_file = tmp_path / "test_production.db"
    load(df_clean, df_errors, db_file)

    metrics = calculate_metrics(len(df), df_clean, df_errors)

    assert metrics["total_records"] == 4
    assert metrics["avg_cycle_time"] == 50.0
    assert metrics["total_defects"] == 3
    assert metrics["error_percentage"] == 50.0
    assert metrics["production_by_machine"] == {"MC-001": 1, "MC-002": 1}

    with sqlite3.connect(db_file) as conn:
        clean_rows = conn.execute("SELECT COUNT(*) FROM production_records").fetchone()[0]
        error_rows = conn.execute("SELECT COUNT(*) FROM error_records").fetchone()[0]
    assert clean_rows == 2
    assert error_rows == 2