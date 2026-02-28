"""
main.py
─────────────────────────────────────────────────────────────
Pipeline orchestrator – wires Extract → Transform → Validate
→ Load together with top-level error handling and reporting.
─────────────────────────────────────────────────────────────

Usage
-----
    python src/main.py                              # auto-detect location
    python src/main.py --city Mumbai                # single city
    python src/main.py --cities "Mumbai,Delhi"      # multiple cities
    python src/main.py --loop                       # loop (uses CITIES env var)
"""

import os
import sys
import time
import argparse
from datetime import datetime, timezone
from typing import List

from config import get_logger
from extract import extract
from transform import transform
from validate import validate, ValidationError
from load import load, get_engine, fetch_existing_timestamps, ensure_schema

logger = get_logger("pipeline.main")

LOOP_INTERVAL_SECONDS = 600  # 10 minutes


# ─────────────────────────────────────────────────────────────
#  Core pipeline run for a single city
# ─────────────────────────────────────────────────────────────

def run_pipeline(city: str | None = None) -> bool:
    """
    Execute one full ETL cycle for a single city.

    Parameters
    ----------
    city : str, optional
        If provided, override auto-detection and fetch weather for this city.
        If None, location is auto-detected via IP.

    Returns
    -------
    bool
        True on success, False on non-fatal failure.
    """
    start = datetime.now(timezone.utc)
    city_label = f"'{city}'" if city else "auto-detect"
    logger.info("=" * 60)
    logger.info("Pipeline run started at %s UTC  [city=%s]", start.strftime("%Y-%m-%d %H:%M:%S"), city_label)
    logger.info("=" * 60)

    try:
        # ── 1. Extract ────────────────────────────────────────
        if city:
            logger.info("[ EXTRACT ] Fetching weather data for '%s'…", city)
        else:
            logger.info("[ EXTRACT ] Fetching live weather data (auto-detect)…")
        raw_payload = extract(city=city)

        # ── 2. Transform ──────────────────────────────────────
        logger.info("[ TRANSFORM ] Processing raw payload…")
        df = transform(raw_payload)

        # ── 3. Validate ───────────────────────────────────────
        logger.info("[ VALIDATE ] Running quality checks…")
        engine = get_engine()
        ensure_schema(engine)
        existing_ts = fetch_existing_timestamps(engine)
        is_valid, message = validate(df, existing_timestamps=existing_ts)

        if not is_valid:
            logger.warning(
                "[ VALIDATE ] Record skipped – %s", message
            )
            return False

        # ── 4. Load ───────────────────────────────────────────
        logger.info("[ LOAD ] Persisting to PostgreSQL…")
        rows_inserted = load(df)

        elapsed = (datetime.now(timezone.utc) - start).total_seconds()
        logger.info(
            "[ DONE ] Pipeline completed in %.2fs | %d row(s) loaded.",
            elapsed, rows_inserted,
        )
        return True

    except ValidationError as exc:
        logger.error("[ VALIDATE ] Hard validation failure: %s", exc)
        return False

    except Exception as exc:
        logger.exception("[ ERROR ] Unexpected pipeline failure: %s", exc)
        return False


# ─────────────────────────────────────────────────────────────
#  Multi-city runner
# ─────────────────────────────────────────────────────────────

def run_all(cities: List[str | None]) -> None:
    """
    Run the pipeline sequentially for every city in *cities*.

    Parameters
    ----------
    cities : list
        List of city name strings, or [None] for auto-detect.
    """
    total = len(cities)
    succeeded = 0
    for i, city in enumerate(cities, 1):
        label = city or "auto-detect"
        logger.info("─── City %d/%d: %s ───", i, total, label)
        if run_pipeline(city=city):
            succeeded += 1
    logger.info("─── Multi-city run complete: %d/%d succeeded ───", succeeded, total)


# ─────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Weather Data Engineering Pipeline"
    )
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Run the pipeline continuously every 10 minutes",
    )
    parser.add_argument(
        "--city",
        type=str,
        default=None,
        help="Fetch weather for a single named city (e.g. 'Mumbai').",
    )
    parser.add_argument(
        "--cities",
        type=str,
        default=None,
        help="Comma-separated list of cities (e.g. 'Mumbai,Delhi,Kottayam').",
    )
    args = parser.parse_args()

    # ── Resolve which cities to run ──────────────────────────
    if args.cities:
        cities = [c.strip() for c in args.cities.split(",") if c.strip()]
    elif args.city:
        cities = [args.city]
    else:
        # Fall back to CITIES env var, then auto-detect
        env_cities = os.environ.get("CITIES", "").strip()
        if env_cities:
            cities = [c.strip() for c in env_cities.split(",") if c.strip()]
        else:
            cities = [None]  # None → IP auto-detect

    if args.loop:
        logger.info(
            "Starting pipeline in loop mode (interval=%ds, cities=%s)…",
            LOOP_INTERVAL_SECONDS, cities,
        )
        run_number = 0
        while True:
            run_number += 1
            logger.info("─── Loop iteration #%d ───", run_number)
            run_all(cities)
            logger.info(
                "Sleeping %d seconds until next run…",
                LOOP_INTERVAL_SECONDS,
            )
            time.sleep(LOOP_INTERVAL_SECONDS)
    else:
        run_all(cities)
        sys.exit(0)


if __name__ == "__main__":
    main()
