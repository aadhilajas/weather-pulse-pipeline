"""
validate.py
─────────────────────────────────────────────────────────────
Validation layer: enforces data quality rules before any
record is loaded into the warehouse.
─────────────────────────────────────────────────────────────
"""

from typing import List, Tuple

import pandas as pd

from config import TEMP_MIN_C, TEMP_MAX_C, HUMIDITY_MIN, HUMIDITY_MAX, get_logger

logger = get_logger(__name__)

# ── Canonical schema for the weather_fact table ──────────────
REQUIRED_COLUMNS: List[str] = [
    "city",
    "country",
    "temperature_c",
    "temperature_f",
    "feels_like_c",
    "humidity",
    "pressure",
    "wind_speed",
    "wind_deg",
    "weather_main",
    "weather_description",
    "weather_category",
    "visibility",
    "cloudiness",
    "date",
    "hour",
    "timestamp",
]

NUMERIC_COLUMNS: List[str] = [
    "temperature_c", "temperature_f", "feels_like_c",
    "humidity", "pressure", "wind_speed",
]


class ValidationError(Exception):
    """Raised when the DataFrame fails quality checks."""


# ─────────────────────────────────────────────────────────────
#  Individual validators
# ─────────────────────────────────────────────────────────────

def _check_schema(df: pd.DataFrame) -> List[str]:
    """Return list of missing required columns."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    return missing


def _check_nulls(df: pd.DataFrame) -> List[str]:
    """Return list of columns that contain null values."""
    return [c for c in REQUIRED_COLUMNS if df[c].isnull().any()]


def _check_temperature(df: pd.DataFrame) -> List[str]:
    """Return row indices where temperature is out of valid range."""
    bad = df[
        (df["temperature_c"] < TEMP_MIN_C) |
        (df["temperature_c"] > TEMP_MAX_C)
    ]
    return bad.index.tolist()


def _check_humidity(df: pd.DataFrame) -> List[str]:
    """Return row indices where humidity is out of valid range."""
    bad = df[
        (df["humidity"] < HUMIDITY_MIN) |
        (df["humidity"] > HUMIDITY_MAX)
    ]
    return bad.index.tolist()


def _check_duplicate_timestamp(
    df: pd.DataFrame,
    existing_timestamps: List[str],
) -> bool:
    """Return True if the record's timestamp already exists in the DB."""
    incoming = df["timestamp"].iloc[0]
    return incoming in existing_timestamps


# ─────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────

def validate(
    df: pd.DataFrame,
    existing_timestamps: List[str] | None = None,
) -> Tuple[bool, str]:
    """
    Run all quality checks on a transformed DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Transformed weather record(s).
    existing_timestamps : list[str], optional
        Timestamps already present in the target DB table,
        used for deduplication.

    Returns
    -------
    (is_valid, message) : tuple[bool, str]
        is_valid  – True when the record passes all checks.
        message   – Human-readable summary of the result.

    Raises
    ------
    ValidationError
        On hard failures (schema mismatch, null values).
    """
    logger.info("Running data validation checks (including DB deduplication)…")
    errors: List[str] = []

    # 1 – Schema enforcement
    missing_cols = _check_schema(df)
    if missing_cols:
        raise ValidationError(
            f"Schema mismatch – missing columns: {missing_cols}"
        )

    # 2 – Null check
    null_cols = _check_nulls(df)
    if null_cols:
        raise ValidationError(
            f"Null values detected in columns: {null_cols}"
        )

    # 3 – Temperature range
    bad_temp_rows = _check_temperature(df)
    if bad_temp_rows:
        errors.append(
            f"Temperature out of range [{TEMP_MIN_C}°C–{TEMP_MAX_C}°C] "
            f"at rows: {bad_temp_rows}"
        )

    # 4 – Humidity range
    bad_hum_rows = _check_humidity(df)
    if bad_hum_rows:
        errors.append(
            f"Humidity out of range [{HUMIDITY_MIN}%–{HUMIDITY_MAX}%] "
            f"at rows: {bad_hum_rows}"
        )

    # 5 – Duplicate timestamp
    if existing_timestamps and _check_duplicate_timestamp(df, existing_timestamps):
        ts = df["timestamp"].iloc[0]
        errors.append(f"Duplicate timestamp – record at {ts} already exists.")

    if errors:
        message = " | ".join(errors)
        logger.warning("Validation warnings: %s", message)
        return False, message

    logger.info("All validation checks passed ✓")
    return True, "All checks passed"
