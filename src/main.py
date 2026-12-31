"""Entry point for the Manufacturing Data Intelligence ETL pipeline."""

import argparse
import sys
from pathlib import Path

# Allow running both `python -m src.main` and `python src/main.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.processing import extract, transform
from src.analytics import calculate_metrics
from src.storage import save_to_sqlite, save_results_json


def run_pipeline(
    csv_path: str | Path,
    db_path: str | Path,
    json_path: str | Path,
) -> dict:
    """Run Extract -> Transform -> Analytics -> Load (SQLite + JSON)."""
    df_raw = extract(csv_path)
    df_clean, df_errors = transform(df_raw)
    metrics = calculate_metrics(len(df_raw), df_clean, df_errors)

    save_to_sqlite(df_clean, df_errors, metrics, db_path)
    save_results_json(metrics, json_path)

    return metrics


def print_report(metrics: dict, db_path: str | Path, json_path: str | Path) -> None:
    """Display the five required production metrics in the console."""
    total_input = metrics["total_input_records"]
    total_errors = metrics["error_records"] + metrics["temperature_alerts"]
    total_error_pct = (total_errors / total_input * 100) if total_input > 0 else 0.0

    print("=== Production Line Metrics Report ===")
    print(f"1. Total input records:                 {total_input}")
    print(f"2. Average cycle time (all valid):      {metrics['average_cycle_time']:.2f}")
    print(f"   Average cycle time (excl. Downtime): {metrics['active_average_cycle_time']:.2f}")
    print(f"3. Total defects:                       {metrics['total_defects']}")
    print(
        f"5. Error percentage:                    {total_error_pct:.2f}% "
        f"({total_errors} errors: {metrics['error_records']} quarantined + {metrics['temperature_alerts']} temp alerts)"
    )

    print("\n4. Production count by machine:")
    for machine, count in metrics["production_count_by_machine"].items():
        print(f"   {machine}: {count}")

    print(f"\nSaved SQLite database to: {db_path}")
    print(f"Saved JSON report to:     {json_path}")
    
def main() -> None:
    parser = argparse.ArgumentParser(description="Production Line ETL Pipeline")
    parser.add_argument(
        "--input",
        default=str(PROJECT_ROOT / "data" / "SampleData1.csv"),
        help="Path to input CSV file",
    )
    parser.add_argument(
        "--db",
        default=str(PROJECT_ROOT / "output" / "production.db"),
        help="Path to output SQLite database",
    )
    parser.add_argument(
        "--output-json",
        default=str(PROJECT_ROOT / "output" / "results.json"),
        help="Path to output JSON report",
    )
    args = parser.parse_args()

    metrics = run_pipeline(args.input, args.db, args.output_json)
    print_report(metrics, args.db, args.output_json)


if __name__ == "__main__":
    main()