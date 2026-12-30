import argparse
import sqlite3
from pathlib import Path
import pandas as pd

VALID_STATUSES = {"Completed", "Rejected", "Downtime"}


def extract(csv_path: str | Path) -> pd.DataFrame:
    """Read the raw CSV file into a DataFrame."""
    return pd.read_csv(csv_path)


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Validate records and split them into clean records and error records."""
    err_duplicate = df.duplicated(keep="first")

    parsed_dates = pd.to_datetime(
        df["Timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    cycle_time = pd.to_numeric(df["Cycle Time"], errors="coerce")
    defect_count = pd.to_numeric(df["Defect Count"], errors="coerce")
    temperature = pd.to_numeric(df["Temperature"], errors="coerce")

    err_timestamp = parsed_dates.isna()
    err_machine = df["Machine ID"].isna() | ~df["Machine ID"].astype(str).str.match(r"^MC-\d{3}$")
    err_product = df["Product ID"].isna() | ~df["Product ID"].astype(str).str.match(r"^PRD-\d{3}$")
    err_cycle = cycle_time.isna() | (cycle_time < 0)
    err_zero_non_downtime = (cycle_time == 0) & (df["Production Status"] != "Downtime")
    err_defects = defect_count.isna() | (defect_count < 0) | (defect_count % 1 != 0)
    err_temp = temperature.isna()
    err_status = ~df["Production Status"].isin(VALID_STATUSES)

    has_error = (
        err_timestamp
        | err_machine
        | err_product
        | err_cycle
        | err_zero_non_downtime
        | err_defects
        | err_temp
        | err_status
        | err_duplicate
    )

    df_errors = df[has_error].copy()
    df_clean = df[~has_error].copy()

    df_clean["Cycle Time"] = cycle_time[~has_error].astype(float)
    df_clean["Defect Count"] = defect_count[~has_error].astype(int)
    df_clean["Temperature"] = temperature[~has_error].astype(float)

    # Temperature alert (severity: alert -> keep record and flag it)
    df_clean["temp_alert"] = (df_clean["Temperature"] > 100) | (df_clean["Temperature"] < 0)

    return df_clean, df_errors


def load(df_clean: pd.DataFrame, df_errors: pd.DataFrame, db_path: str | Path) -> None:
    """Save clean and error DataFrames into SQLite."""
    with sqlite3.connect(db_path) as conn:
        df_clean.to_sql("production_records", conn, if_exists="replace", index=False)
        df_errors.to_sql("error_records", conn, if_exists="replace", index=False)


def calculate_metrics(
    total_input: int, df_clean: pd.DataFrame, df_errors: pd.DataFrame
) -> dict:
    """Calculate the five required production metrics."""
    error_count = len(df_errors)
    error_pct = (error_count / total_input * 100) if total_input > 0 else 0.0
    avg_cycle = float(df_clean["Cycle Time"].mean()) if len(df_clean) > 0 else 0.0
    total_defects = int(df_clean["Defect Count"].sum()) if len(df_clean) > 0 else 0
    prod_by_machine = df_clean["Machine ID"].value_counts().sort_index().to_dict()

    return {
        "total_records": total_input,
        "avg_cycle_time": round(avg_cycle, 2),
        "total_defects": total_defects,
        "production_by_machine": prod_by_machine,
        "error_count": error_count,
        "error_percentage": round(error_pct, 2),
        "temp_alerts": int(df_clean["temp_alert"].sum()) if len(df_clean) > 0 else 0,
    }


def run_pipeline(csv_path: str | Path, db_path: str | Path) -> dict:
    """Execute the full ETL pipeline and return the calculated metrics."""
    df_raw = extract(csv_path)
    df_clean, df_errors = transform(df_raw)
    load(df_clean, df_errors, db_path)
    return calculate_metrics(len(df_raw), df_clean, df_errors)


def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Production Line ETL Pipeline")
    parser.add_argument(
        "--input",
        default=str(base_dir / "data" / "SampleData1.csv"),
        help="Path to input CSV file",
    )
    parser.add_argument(
        "--db",
        default=str(base_dir / "production.db"),
        help="Path to output SQLite database",
    )
    args = parser.parse_args()

    metrics = run_pipeline(args.input, args.db)

    print(f"1. Total input records:       {metrics['total_records']}")
    print(f"2. Average cycle time:        {metrics['avg_cycle_time']:.2f}")
    print(f"3. Total defects:             {metrics['total_defects']}")
    print(f"5. Error percentage:          {metrics['error_percentage']:.2f}% ({metrics['error_count']} errors)")
    print(f"   Temperature alerts (kept): {metrics['temp_alerts']}")
    print("\n4. Production count by machine:")
    for machine, count in metrics["production_by_machine"].items():
        print(f"   {machine}: {count}")


if __name__ == "__main__":
    main()