"""Persistence layer for SQLite database and structured JSON reports."""

import json
import sqlite3
from pathlib import Path
import pandas as pd


def save_to_sqlite(
    df_clean: pd.DataFrame,
    df_errors: pd.DataFrame,
    metrics: dict,
    db_path: str | Path,
) -> Path:
    """Store cleaned records, quarantined errors, and run metrics in SQLite."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    summary_df = pd.DataFrame([
        {
            "total_input_records": metrics["total_input_records"],
            "valid_records": metrics["valid_records"],
            "error_records": metrics["error_records"],
            "average_cycle_time": metrics["average_cycle_time"],
            "active_average_cycle_time": metrics["active_average_cycle_time"],
            "total_defects": metrics["total_defects"],
            "error_percentage": metrics["error_percentage"],
            "temperature_alerts": metrics["temperature_alerts"],
        }
    ])

    with sqlite3.connect(path) as conn:
        df_clean.to_sql("production_records", conn, if_exists="replace", index=False)
        df_errors.to_sql("error_records", conn, if_exists="replace", index=False)
        summary_df.to_sql("pipeline_metrics", conn, if_exists="replace", index=False)

    return path


def save_results_json(metrics: dict, json_path: str | Path) -> Path:
    """Export calculated metrics to a formatted JSON file."""
    path = Path(json_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    return path