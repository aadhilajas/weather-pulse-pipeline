"""
config.py
─────────────────────────────────────────────────────────────
Centralised configuration loader for the Weather Pipeline.
Reads all settings from environment variables / .env file.
─────────────────────────────────────────────────────────────
"""

import os
import logging
from pathlib import Path
from dotenv import load_dotenv

# ── Load .env ────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# ── Pipeline Paths ───────────────────────────────────────────
RAW_DATA_DIR: Path = BASE_DIR / os.getenv("RAW_DATA_DIR", "data/raw")
LOGS_DIR: Path = BASE_DIR / os.getenv("LOGS_DIR", "logs")

# Ensure directories exist at import time
RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)


# ── OpenWeather API ──────────────────────────────────────────
OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")
CITY: str = os.getenv("CITY", "Kottayam")
COUNTRY_CODE: str = os.getenv("COUNTRY_CODE", "IN")
UNITS: str = os.getenv("UNITS", "metric")

OPENWEATHER_URL: str = (
    "https://api.openweathermap.org/data/2.5/weather"
)

# ── PostgreSQL ───────────────────────────────────────────────
DB_HOST: str = os.getenv("DB_HOST", "localhost")
DB_PORT: str = os.getenv("DB_PORT", "5432")
DB_NAME: str = os.getenv("DB_NAME", "weather_db")
DB_USER: str = os.getenv("DB_USER", "weather_user")
DB_PASSWORD: str = os.getenv("DB_PASSWORD", "weather_pass")

DATABASE_URL: str = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# ── Retry Settings ───────────────────────────────────────────
MAX_RETRIES: int = 3
RETRY_BACKOFF: float = 2.0   # seconds between retries
REQUEST_TIMEOUT: int = 10    # seconds

# ── Validation Bounds ────────────────────────────────────────
TEMP_MIN_C: float = -20.0
TEMP_MAX_C: float = 60.0
HUMIDITY_MIN: float = 0.0
HUMIDITY_MAX: float = 100.0

# ── Logging ──────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE: Path = LOGS_DIR / "pipeline.log"

LOG_FORMAT: str = (
    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
)
DATE_FORMAT: str = "%Y-%m-%d %H:%M:%S"


def get_logger(name: str) -> logging.Logger:
    """
    Return a configured logger that writes to both console
    and the rotating log file.
    """
    logger = logging.getLogger(name)

    if logger.handlers:          # avoid duplicate handlers on re-import
        return logger

    logger.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)

    # Console handler
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # File handler
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    return logger
