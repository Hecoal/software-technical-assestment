"""Unit tests for ETL processing, analytics, and storage."""

import json
import sqlite3
import pandas as pd
import pytest

from src.processing import extract, transform
from src.analytics import calculate_metrics
from src.main import run_pipeline


def _make_row(**overrides) -> dict:
    """Return a valid production record with optional field overrides."""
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


def test_valid_records_including_downtime_zero_cycle():
    df = pd.DataFrame([
        _make_row(Timestamp="2026-11-02 06:00:00", **{"Machine ID": "MC-001", "Cycle Time": 50.0}),
        _make_row(
            Timestamp="2026-11-02 06:03:00",
            **{"Machine ID": "MC-002", "Cycle Time": 0.0, "Production Status": "Downtime"},
        ),
    ])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 2
    assert len(df_errors) == 0


def test_hard_errors_are_quarantined_with_reasons():
    df = pd.DataFrame([
        _make_row(Timestamp="invalid_timestamp"),
        _make_row(Timestamp="2026-11-02 06:03:00", **{"Machine ID": None}),
        _make_row(Timestamp="2026-11-02 06:06:00", **{"Product ID": "BAD-ID"}),
        _make_row(Timestamp="2026-11-02 06:09:00", **{"Cycle Time": -5.0}),
        _make_row(Timestamp="2026-11-02 06:12:00", **{"Defect Count": -1}),
        _make_row(Timestamp="2026-11-02 06:15:00", Temperature=None),
        _make_row(Timestamp="2026-11-02 06:18:00", **{"Cycle Time": 0.0}),
    ])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 0
    assert len(df_errors) == 7
    reasons = set(df_errors["error_reason"])
    assert "INVALID_TIMESTAMP" in reasons
    assert "INVALID_MACHINE_ID" in reasons
    assert "INVALID_PRODUCT_ID" in reasons
    assert "NEGATIVE_CYCLE_TIME" in reasons
    assert "NEGATIVE_DEFECT_COUNT" in reasons
    assert "MISSING_OR_INVALID_TEMPERATURE" in reasons
    assert "ZERO_CYCLE_TIME_NON_DOWNTIME" in reasons


def test_exact_duplicate_keeps_first_and_quarantines_second():
    row = _make_row()
    df = pd.DataFrame([row, row])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 1
    assert len(df_errors) == 1
    assert df_errors["error_reason"].iloc[0] == "DUPLICATE_RECORD"


def test_temperature_outlier_is_flagged_as_alert_not_error():
    df = pd.DataFrame([_make_row(Temperature=145.0, **{"Defect Count": 1})])

    df_clean, df_errors = transform(df)

    assert len(df_clean) == 1
    assert len(df_errors) == 0
    assert bool(df_clean["temp_alert"].iloc[0]) is True


def test_empty_dataframe_edge_case():
    empty_df = pd.DataFrame(
        columns=[
            "Timestamp", "Machine ID", "Product ID",
            "Cycle Time", "Production Status", "Defect Count", "Temperature",
        ]
    )

    df_clean, df_errors = transform(empty_df)
    metrics = calculate_metrics(0, df_clean, df_errors)

    assert len(df_clean) == 0
    assert len(df_errors) == 0
    assert metrics["total_input_records"] == 0
    assert metrics["error_percentage"] == 0.0


def test_extract_missing_file_raises_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract(tmp_path / "does_not_exist.csv")


def test_end_to_end_pipeline_sqlite_and_json(tmp_path):
    csv_file = tmp_path / "sample.csv"
    db_file = tmp_path / "test.db"
    json_file = tmp_path / "results.json"

    df = pd.DataFrame([
        _make_row(Timestamp="2026-11-02 06:00:00", **{"Machine ID": "MC-001", "Cycle Time": 40.0, "Defect Count": 1}),
        _make_row(Timestamp="2026-11-02 06:03:00", **{"Machine ID": "MC-002", "Cycle Time": 60.0, "Defect Count": 2}),
        _make_row(Timestamp="invalid_timestamp"),
        _make_row(Timestamp="2026-11-02 06:09:00", **{"Cycle Time": -5.0}),
    ])
    df.to_csv(csv_file, index=False)

    metrics = run_pipeline(csv_file, db_file, json_file)

    assert metrics["total_input_records"] == 4
    assert metrics["average_cycle_time"] == 50.0
    assert metrics["total_defects"] == 3
    assert metrics["error_percentage"] == 50.0
    assert metrics["production_count_by_machine"] == {"MC-001": 1, "MC-002": 1}

    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM production_records").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM error_records").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM pipeline_metrics").fetchone()[0] == 1

    saved_json = json.loads(json_file.read_text(encoding="utf-8"))
    assert saved_json["total_defects"] == 3