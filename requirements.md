# Production Line ETL Pipeline

ETL pipeline built with Python, Pandas, and SQLite to validate manufacturing operating records, quarantine invalid rows, persist results in SQLite, and report the five required production metrics.

## Project Structure

- `contracts/production_contract.yaml`: Data Contract specifying schema, regex patterns, error rules, and alert thresholds.
- `data/SampleData1.csv`: Provided synthetic dataset.
- `src/etl.py`: Modular ETL pipeline (`extract`, `transform`, `load`, `calculate_metrics`).
- `tests/test_etl.py`: Unit tests covering validation rules, alerts, metrics, and SQLite persistence.

## Data Quality Decisions

- **Hard Errors (Quarantined in `error_records`):** Invalid timestamps, missing/malformed `Machine ID` (`^MC-\d{3}$`) or `Product ID` (`^PRD-\d{3}$`), missing or negative `Cycle Time` / `Defect Count`, `Cycle Time == 0.0` outside `Downtime`, invalid `Production Status`, missing `Temperature`, and exact duplicate rows (first occurrence kept; subsequent copies quarantined).
- **Downtime (`Cycle Time = 0.0`):** Treated as valid operational behavior rather than an error.
- **Temperature Outliers (`< 0` or `> 100` °C):** Treated as `severity: alert`. Records are preserved in `production_records` with `temp_alert = True` so real defect counts are not lost.

## Setup & Execution

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt