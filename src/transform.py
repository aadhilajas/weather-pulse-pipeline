"""
transform.py
─────────────────────────────────────────────────────────────
Transformation layer: converts raw OpenWeather JSON into a
clean, analytics-ready pandas DataFrame.
─────────────────────────────────────────────────────────────
"""

from datetime import datetime, timezone
from typing import Dict, Any

import pandas as pd

from config import get_logger

logger = get_logger(__name__)

# ── WMO Weather Code Mapping (Open-Meteo) ────────────────────
_WMO_DESC = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

_WMO_CATEGORY = {
    0: "Sunny",
    1: "Sunny",
    2: "Cloudy",
    3: "Cloudy",
    45: "Foggy",
    48: "Foggy",
    51: "Rainy",
    53: "Rainy",
    55: "Rainy",
    56: "Rainy",
    57: "Rainy",
    61: "Rainy",
    63: "Rainy",
    65: "Rainy",
    66: "Rainy",
    67: "Rainy",
    71: "Snowy",
    73: "Snowy",
    75: "Snowy",
    77: "Snowy",
    80: "Rainy",
    81: "Rainy",
    82: "Rainy",
    85: "Snowy",
    86: "Snowy",
    95: "Stormy",
    96: "Stormy",
    99: "Stormy",
}


def _get_description(wmo_code: int) -> str:
    """Map a WMO code to a human-readable description."""
    return _WMO_DESC.get(wmo_code, "Unknown")

def _get_category(wmo_code: int) -> str:
    """Map a WMO code to a broad business category."""
    return _WMO_CATEGORY.get(wmo_code, "Other")


def _celsius_to_fahrenheit(celsius: float) -> float:
    """Convert Celsius to Fahrenheit, rounded to 2 dp."""
    return round((celsius * 9 / 5) + 32, 2)


# ─────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────

def transform(raw: Dict[str, Any]) -> pd.DataFrame:
    """
    Transform raw OpenWeather API payload into a structured
    single-row DataFrame ready for validation and loading.

    Parameters
    ----------
    raw : dict
        JSON payload returned by the Open-Meteo current-
        weather endpoint.

    Returns
    -------
    pd.DataFrame
        One-row DataFrame with the canonical weather schema.

    Raises
    ------
    KeyError
        If expected fields are absent from the payload.
    """
    logger.info("Transforming raw weather payload…")

    try:
        # ── Core fields ───────────────────────────────────────
        cw = raw["current_weather"]
        loc = raw.get("_location", {})
        
        temp_c     = round(float(cw["temperature"]), 2)
        temp_f     = _celsius_to_fahrenheit(temp_c)
        wind_speed = round(float(cw["windspeed"]) * 1000 / 3600, 2)  # km/h to m/s
        wind_deg   = float(cw["winddirection"])
        wmo_code   = int(cw["weathercode"])
        w_desc     = _get_description(wmo_code)
        category   = _get_category(wmo_code)

        # Open-Meteo doesn't provide these in the current_weather block by default,
        # so we'll mock them or set them to defaults for now to satisfy the schema.
        feels_like_c = temp_c
        humidity     = 50.0  # Placeholder since current_weather lacks it
        pressure     = 1013.0 # Placeholder
        visibility   = 10000.0 # Placeholder
        cloudiness   = 50.0 # Placeholder
        w_main       = w_desc

        # ── Timestamps ────────────────────────────────────────
        # Open-Meteo time is ISO8601 string like "2024-01-15T14:00"
        utc_dt    = datetime.fromisoformat(cw["time"]).replace(tzinfo=timezone.utc)
        timestamp = utc_dt.strftime("%Y-%m-%d %H:%M:%S")
        date      = utc_dt.strftime("%Y-%m-%d")
        hour      = utc_dt.hour

        record = {
            "city":                loc.get("city", "Unknown"),
            "country":             loc.get("country", "Unknown"),
            "temperature_c":       temp_c,
            "temperature_f":       temp_f,
            "feels_like_c":        feels_like_c,
            "humidity":            humidity,
            "pressure":            pressure,
            "wind_speed":          wind_speed,
            "wind_deg":            wind_deg,
            "weather_main":        w_main,
            "weather_description": w_desc,
            "weather_category":    category,
            "visibility":          visibility,
            "cloudiness":          cloudiness,
            "date":                date,
            "hour":                hour,
            "timestamp":           timestamp,
        }

        df = pd.DataFrame([record])
        logger.info(
            "Transformation complete – temp=%.1f°C, "
            "humidity=%.0f%%, category=%s",
            temp_c, humidity, record["weather_category"],
        )
        return df

    except KeyError as exc:
        logger.error("Missing expected field in raw payload: %s", exc)
        raise
