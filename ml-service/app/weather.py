from __future__ import annotations

import os
from datetime import UTC, datetime

import httpx
import pandas as pd


WEATHER_URL = "https://api.openweathermap.org/data/3.0/onecall"


async def fetch_weather(location: str, forecast_days: int = 7) -> pd.DataFrame:
    """Fetch daily weather and return a DataFrame ready for merge_weather()."""
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key:
        return pd.DataFrame(columns=["date", "rainfall_mm", "temp_c"])

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            geocode_response = await client.get(
                "https://api.openweathermap.org/geo/1.0/direct",
                params={"q": location, "limit": 1, "appid": api_key},
            )
            geocode_response.raise_for_status()
            places = geocode_response.json()
            if not places:
                return pd.DataFrame(columns=["date", "rainfall_mm", "temp_c"])

            place = places[0]
            response = await client.get(
                WEATHER_URL,
                params={
                    "lat": place["lat"],
                    "lon": place["lon"],
                    "appid": api_key,
                    "units": "metric",
                    "exclude": "current,minutely,hourly,alerts",
                },
            )
            response.raise_for_status()
            return parse_weather_response(response.json(), forecast_days)
        except (httpx.HTTPError, ValueError, KeyError):
            return pd.DataFrame(columns=["date", "rainfall_mm", "temp_c"])


def parse_weather_response(payload: dict, forecast_days: int = 7) -> pd.DataFrame:
    rows = []
    for day in payload.get("daily", [])[:forecast_days]:
        timestamp = day.get("dt")
        if timestamp is None:
            continue
        rain = day.get("rain", 0.0)
        temperature = day.get("temp", {}).get("day")
        rows.append(
            {
                "date": pd.Timestamp(datetime.fromtimestamp(timestamp, UTC).date()),
                "rainfall_mm": float(rain or 0.0),
                "temp_c": None if temperature is None else float(temperature),
            }
        )
    return pd.DataFrame(rows, columns=["date", "rainfall_mm", "temp_c"])
