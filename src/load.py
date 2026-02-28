"""
load.py
─────────────────────────────────────────────────────────────
Load layer: persists validated weather records into PostgreSQL
via SQLAlchemy Core.  Handles table creation & idempotency.
─────────────────────────────────────────────────────────────
"""

from typing import List

import pandas as pd
from sqlalchemy import create_engine, text, Engine
from sqlalchemy.exc import SQLAlchemyError

from config import DATABASE_URL, get_logger

logger = get_logger(__name__)

# ── DDL ───────────────────────────────────────────────────────
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS weather_fact (
    id                  SERIAL PRIMARY KEY,
    city                VARCHAR(100)    NOT NULL,
    country             VARCHAR(10),
    temperature_c       NUMERIC(6, 2)   NOT NULL,
    temperature_f       NUMERIC(6, 2),
    feels_like_c        NUMERIC(6, 2),
    humidity            NUMERIC(5, 2),
    pressure            NUMERIC(7, 2),
    wind_speed          NUMERIC(6, 2),
    wind_deg            NUMERIC(6, 2),
    weather_main        VARCHAR(50),
    weather_description VARCHAR(150),
    weather_category    VARCHAR(50),
    visibility          NUMERIC(10, 2),
    cloudiness          NUMERIC(5, 2),
    date                DATE,
    hour                SMALLINT,
    timestamp           TIMESTAMP       NOT NULL UNIQUE,
    ingested_at         TIMESTAMP       DEFAULT NOW()
);
"""

# ── Bonus analytical views ───────────────────────────────────
CREATE_DAILY_AVG_VIEW = """
CREATE OR REPLACE VIEW vw_daily_avg_temperature AS
SELECT
    date,
    city,
    ROUND(AVG(temperature_c)::NUMERIC, 2)  AS avg_temp_c,
    ROUND(AVG(humidity)::NUMERIC, 2)        AS avg_humidity,
    ROUND(AVG(wind_speed)::NUMERIC, 2)      AS avg_wind_speed
FROM weather_fact
GROUP BY date, city
ORDER BY date DESC;
"""

CREATE_HOTTEST_DAY_VIEW = """
CREATE OR REPLACE VIEW vw_hottest_days AS
SELECT
    date,
    city,
    ROUND(MAX(temperature_c)::NUMERIC, 2) AS max_temp_c
FROM weather_fact
GROUP BY date, city
ORDER BY max_temp_c DESC;
"""


# ─────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────

def get_engine() -> Engine:
    """Create and return a SQLAlchemy engine."""
    logger.debug("Creating database engine for %s", DATABASE_URL)
    return create_engine(DATABASE_URL, pool_pre_ping=True)


def ensure_schema(engine: Engine) -> None:
    """
    Create the weather_fact table and analytical views if they
    do not already exist.
    """
    logger.info("Ensuring database schema…")
    with engine.begin() as conn:
        conn.execute(text(CREATE_TABLE_SQL))
        conn.execute(text(CREATE_DAILY_AVG_VIEW))
        conn.execute(text(CREATE_HOTTEST_DAY_VIEW))
    logger.info("Schema ready ✓")


def fetch_existing_timestamps(engine: Engine) -> List[str]:
    """
    Return all timestamps already present in weather_fact.
    Used by the validation layer for deduplication.
    """
    query = "SELECT timestamp::text FROM weather_fact;"
    with engine.connect() as conn:
        result = conn.execute(text(query))
        return [row[0] for row in result.fetchall()]


# ─────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────

def load(df: pd.DataFrame) -> int:
    """
    Persist a validated DataFrame to the weather_fact table.

    Parameters
    ----------
    df : pd.DataFrame
        Validated, transformed weather record(s).

    Returns
    -------
    int
        Number of rows successfully inserted.

    Raises
    ------
    SQLAlchemyError
        On any database-level failure.
    """
    engine = get_engine()
    ensure_schema(engine)

    logger.info("Loading %d record(s) into weather_fact…", len(df))

    try:
        df.to_sql(
            name="weather_fact",
            con=engine,
            if_exists="append",
            index=False,
            method="multi",
        )
        logger.info("✓ %d row(s) inserted successfully.", len(df))
        return len(df)

    except SQLAlchemyError as exc:
        logger.error("Database load failed: %s", exc)
        raise
