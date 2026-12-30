"""Extract and transform steps for the production line ETL pipeline."""

from pathlib import Path
import pandas as pd

VALID_STATUSES = {"Completed", "Rejected", "Downtime"}
TEMP_MIN_ALERT = 0.0
TEMP_MAX_ALERT = 100.0


def extract(csv_path: str | Path) -> pd.DataFrame:
    """Read the raw CSV file into a pandas DataFrame."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Input CSV file not found: {path}")
    return pd.read_csv(path)


def _build_reasons(rules: dict[str, pd.Series], index: pd.Index) -> pd.Series:
    """Combine failed rule names into a single semicolon-separated string per row."""
    reasons: list[list[str]] = [[] for _ in range(len(index))]
    for rule_name, mask in rules.items():
        for idx, failed in enumerate(mask.fillna(False)):
            if failed:
                reasons[idx].append(rule_name)
    return pd.Series(["; ".join(items) for items in reasons], index=index)


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate raw production records according to the Data Contract.

    Returns:
        df_clean: Valid records with clean types and a `temp_alert` flag.
        df_errors: Invalid records quarantined with an `error_reason` column.
    """
    if df.empty:
        df_clean = df.copy()
        df_clean["temp_alert"] = pd.Series(dtype=bool)
        df_errors = df.copy()
        df_errors["error_reason"] = pd.Series(dtype=str)
        return df_clean, df_errors

    # Safe type conversions (invalid values become NaT / NaN instead of crashing)
    parsed_dates = pd.to_datetime(
        df["Timestamp"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    cycle_time = pd.to_numeric(df["Cycle Time"], errors="coerce")
    defect_count = pd.to_numeric(df["Defect Count"], errors="coerce")
    temperature = pd.to_numeric(df["Temperature"], errors="coerce")

    machine_str = df["Machine ID"].astype(str).str.strip()
    product_str = df["Product ID"].astype(str).str.strip()
    status_str = df["Production Status"].astype(str).str.strip()

    # Hard error rules (severity: error -> quarantined)
    error_rules = {
        "INVALID_TIMESTAMP": parsed_dates.isna(),
        "INVALID_MACHINE_ID": df["Machine ID"].isna() | ~machine_str.str.match(r"^MC-\d{3}$"),
        "INVALID_PRODUCT_ID": df["Product ID"].isna() | ~product_str.str.match(r"^PRD-\d{3}$"),
        "MISSING_OR_INVALID_CYCLE_TIME": cycle_time.isna(),
        "NEGATIVE_CYCLE_TIME": cycle_time < 0,
        "ZERO_CYCLE_TIME_NON_DOWNTIME": (cycle_time == 0) & (status_str != "Downtime"),
        "INVALID_PRODUCTION_STATUS": ~status_str.isin(VALID_STATUSES),
        "MISSING_OR_INVALID_DEFECT_COUNT": defect_count.isna() | (defect_count % 1 != 0),
        "NEGATIVE_DEFECT_COUNT": defect_count < 0,
        "MISSING_OR_INVALID_TEMPERATURE": temperature.isna(),
        "DUPLICATE_RECORD": df.duplicated(keep="first"),
    }

    error_reasons = _build_reasons(error_rules, df.index)
    has_error = error_reasons != ""

    df_errors = df[has_error].copy()
    df_errors["error_reason"] = error_reasons[has_error]

    df_clean = df[~has_error].copy()
    df_clean["Timestamp"] = parsed_dates[~has_error].dt.strftime("%Y-%m-%d %H:%M:%S")
    df_clean["Machine ID"] = machine_str[~has_error]
    df_clean["Product ID"] = product_str[~has_error]
    df_clean["Production Status"] = status_str[~has_error]
    df_clean["Cycle Time"] = cycle_time[~has_error].astype(float)
    df_clean["Defect Count"] = defect_count[~has_error].astype(int)
    df_clean["Temperature"] = temperature[~has_error].astype(float)

    # Alert rule (severity: alert -> keep record and flag it for monitoring)
    df_clean["temp_alert"] = (
        (df_clean["Temperature"] < TEMP_MIN_ALERT)
        | (df_clean["Temperature"] > TEMP_MAX_ALERT)
    )

    return df_clean, df_errors