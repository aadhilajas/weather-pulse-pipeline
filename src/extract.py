"""
extract.py
─────────────────────────────────────────────────────────────
Extraction layer: fetches live weather data from OpenWeather
API with retry logic, timeout handling, and raw JSON storage.
─────────────────────────────────────────────────────────────
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any

import requests
from requests.exceptions import RequestException, Timeout, ConnectionError

from config import (
    RAW_DATA_DIR,
    MAX_RETRIES,
    RETRY_BACKOFF,
    REQUEST_TIMEOUT,
    get_logger,
)

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────
#  Public API
# ─────────────────────────────────────────────────────────────

def fetch_weather(city: str | None = None) -> Dict[str, Any]:
    """
    Fetch current weather from Open-Meteo API.
    
    If ``city`` is provided, its coordinates are resolved via the
    Open-Meteo Geocoding API.  Otherwise the caller's approximate
    location is inferred from their public IP address.

    Returns
    -------
    dict
        Raw API response payload enriched with ``_location`` metadata.

    Raises
    ------
    RuntimeError
        When all retry attempts are exhausted.
    """
    
    if city:
        # ── Resolve city name to coordinates via Open-Meteo geocoding ──
        logger.info("Geocoding manually-specified city: '%s'", city)
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_resp = requests.get(
            geo_url, params={"name": city, "count": 1, "language": "en", "format": "json"},
            timeout=REQUEST_TIMEOUT,
        )
        geo_resp.raise_for_status()
        results = geo_resp.json().get("results")
        if not results:
            raise RuntimeError(f"City '{city}' not found via Open-Meteo Geocoding API.")
        result = results[0]
        lat         = result["latitude"]
        lon         = result["longitude"]
        city_name   = result.get("name", city)
        country_code = result.get("country_code", "??").upper()
        logger.info("Resolved '%s' → %s, %s (%.4f, %.4f)", city, city_name, country_code, lat, lon)
    else:
    
        # ── Auto-detect location based on IP ──
        logger.info("Auto-detecting location via IP...")
        loc_response = requests.get("http://ip-api.com/json/", timeout=REQUEST_TIMEOUT)
        loc_response.raise_for_status()
        loc_data = loc_response.json()
        lat          = loc_data.get("lat", 9.58)
        lon          = loc_data.get("lon", 76.52)
        city_name    = loc_data.get("city", "Unknown")
        country_code = loc_data.get("countryCode", "Unknown")
    
    # Using Open-Meteo API for detected coordinates
    open_meteo_url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current_weather": "true"
    }

    logger.info(
        "Fetching weather data for %s, %s (%.2f, %.2f) from Open-Meteo", 
        city_name, country_code, lat, lon
    )

    last_exc: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.debug("API call attempt %d/%d", attempt, MAX_RETRIES)

            response = requests.get(
                open_meteo_url,
                params=params,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()

            data: Dict[str, Any] = response.json()
            
            # Inject location metadata for transform step
            data["_location"] = {
                "city": city_name,
                "country": country_code,
                "lat": lat,
                "lon": lon
            }
            
            logger.info(
                "Weather data fetched successfully "
                "(status=%d)",
                response.status_code,
            )
            return data

        except Timeout as exc:
            logger.warning(
                "Attempt %d timed out after %ds: %s",
                attempt, REQUEST_TIMEOUT, exc,
            )
            last_exc = exc

        except ConnectionError as exc:
            logger.warning(
                "Attempt %d – connection error: %s", attempt, exc
            )
            last_exc = exc

        except requests.HTTPError as exc:
            logger.error(
                "HTTP error %s on attempt %d – not retrying",
                response.status_code, attempt,
            )
            raise RuntimeError(
                f"HTTP {response.status_code}: {exc}"
            ) from exc

        except RequestException as exc:
            logger.warning(
                "Attempt %d – unexpected request error: %s",
                attempt, exc,
            )
            last_exc = exc

        if attempt < MAX_RETRIES:
            sleep_for = RETRY_BACKOFF * attempt
            logger.info("Retrying in %.1f seconds…", sleep_for)
            time.sleep(sleep_for)

    raise RuntimeError(
        f"All {MAX_RETRIES} fetch attempts failed. "
        f"Last error: {last_exc}"
    )


def save_raw(payload: Dict[str, Any]) -> Path:
    """
    Persist the raw API payload as a timestamped JSON file
    inside the data lake directory (data/raw/).

    Parameters
    ----------
    payload : dict
        Raw weather API response.

    Returns
    -------
    Path
        Absolute path of the saved file.
    """
    loc = payload.get("_location", {})
    city_slug = loc.get("city", "unknown").lower().replace(" ", "")
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"weather_{city_slug}_{ts}.json"
    filepath = RAW_DATA_DIR / filename

    with open(filepath, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, indent=2, ensure_ascii=False)

    logger.info("Raw payload saved → %s", filepath)
    return filepath


def extract(city: str | None = None) -> Dict[str, Any]:
    """
    Orchestrate extraction: fetch data then persist raw JSON.

    Parameters
    ----------
    city : str, optional
        City name to fetch weather for. If None, the location is
        inferred automatically from the caller's public IP address.

    Returns
    -------
    dict
        Raw weather payload (same object that was persisted).
    """
    payload = fetch_weather(city=city)
    save_raw(payload)
    return payload
