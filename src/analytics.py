"""Metric calculations for cleaned production line data."""

import pandas as pd


def calculate_metrics(
    total_input: int, df_clean: pd.DataFrame, df_errors: pd.DataFrame
) -> dict:
    """Calculate the five required production metrics plus data quality summaries."""
    valid_count = len(df_clean)
    error_count = len(df_errors)

    error_percentage = (error_count / total_input * 100) if total_input > 0 else 0.0
    avg_cycle_time = float(df_clean["Cycle Time"].mean()) if valid_count > 0 else 0.0

    # Active production cycle time (excluding valid Downtime records where Cycle Time == 0.0)
    active_df = (
        df_clean[df_clean["Production Status"] != "Downtime"]
        if valid_count > 0
        else df_clean
    )
    active_avg_cycle_time = (
        float(active_df["Cycle Time"].mean()) if len(active_df) > 0 else 0.0
    )

    total_defects = int(df_clean["Defect Count"].sum()) if valid_count > 0 else 0
    prod_by_machine = (
        df_clean["Machine ID"].value_counts().sort_index().to_dict()
        if valid_count > 0
        else {}
    )
    temp_alerts = int(df_clean["temp_alert"].sum()) if valid_count > 0 else 0
    error_breakdown = (
        df_errors["error_reason"].value_counts().to_dict()
        if error_count > 0 and "error_reason" in df_errors.columns
        else {}
    )

    return {
        "total_input_records": total_input,
        "valid_records": valid_count,
        "error_records": error_count,
        "average_cycle_time": round(avg_cycle_time, 2),
        "active_average_cycle_time": round(active_avg_cycle_time, 2),
        "total_defects": total_defects,
        "production_count_by_machine": prod_by_machine,
        "error_percentage": round(error_percentage, 2),
        "temperature_alerts": temp_alerts,
        "error_breakdown": error_breakdown,
    }