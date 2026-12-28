import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Query
import pandas as pd
from dotenv import load_dotenv

from app.inference import DemandForecaster
from app.schemas import PredictionRequest
from app.weather import fetch_weather
from app.context_layer import FESTIVAL_DATES

app = FastAPI(title="KiranaAI ML Service", version="0.1.0")
model_dir = Path(__file__).resolve().parent.parent / "models"
forecaster = DemandForecaster(model_dir)
data_dir = Path(__file__).resolve().parent.parent / "data"
festival_calendar_path = data_dir / "festivals.json"
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@app.get("/health")
def health():
    forecaster.reload_model_if_changed()
    return {
        "status": "ok",
        "service": "ml-service",
        "model_loaded": forecaster.model is not None,
        "model_name": (
            forecaster.metadata.get("winner") or forecaster.metadata.get("model_family")
            if forecaster.metadata
            else None
        ),
    }


@app.get("/weather/forecast")
async def weather_forecast(
    location: str = Query(min_length=2, examples=["Bhopal, IN"]),
    horizon_days: int = Query(default=7, ge=1, le=30),
):
    weather = await fetch_weather(location, horizon_days)
    return {
        "location": location,
        "forecast_available": not weather.empty,
        "weather": weather.to_dict(orient="records") if not weather.empty else [],
    }


@app.post("/predict")
async def predict(request: PredictionRequest):
    weather_frame = await fetch_weather(request.location, request.horizon_days)
    weather_rows = [
        {
            "date": row.date.strftime("%Y-%m-%d"),
            "rainfall_mm": float(row.rainfall_mm),
            "temp_c": None if pd.isna(row.temp_c) else float(row.temp_c),
        }
        for row in weather_frame.itertuples()
    ]
    festival_calendar = json.loads(festival_calendar_path.read_text(encoding="utf-8"))
    known_dates = {(row["date"]): row["name"] for row in festival_calendar}
    known_dates.update(FESTIVAL_DATES)
    festival_calendar = [{"date": raw_date, "name": name} for raw_date, name in known_dates.items()]
    latest_sales_date = max(
        (point.date for item in request.items for point in item.history),
        default=datetime.now(timezone.utc).date().isoformat(),
    )
    forecast_start = datetime.strptime(latest_sales_date, "%Y-%m-%d").date()
    forecast_end = forecast_start.fromordinal(forecast_start.toordinal() + request.horizon_days)
    upcoming = sorted(
        (
            (datetime.strptime(festival["date"], "%Y-%m-%d").date(), festival["name"])
            for festival in festival_calendar
        ),
        key=lambda festival: festival[0],
    )
    upcoming_festival = next(
        (
            f"{name} in {(festival_date - forecast_start).days} days"
            for festival_date, name in upcoming
            if forecast_start <= festival_date <= forecast_end
        ),
        "No listed festival in the forecast horizon",
    )

    predictions = [
        forecaster.forecast_item(
            item.model_dump(),
            request.horizon_days,
            weather_rows,
            festival_calendar,
        )
        for item in request.items
    ]
    if weather_rows:
        heavy_rain_days = [row["date"] for row in weather_rows if row["rainfall_mm"] >= 20]
        weather_summary = (
            f"Heavy rain expected on {heavy_rain_days[0]}"
            if heavy_rain_days
            else "Weather forecast available; no heavy-rain days expected"
        )
    else:
        weather_summary = "Weather unavailable; forecast uses offline defaults"

    rain_risk = any(row["rainfall_mm"] > 5 for row in weather_rows)
    heatwave = any(row["temp_c"] is not None and row["temp_c"] >= 38 for row in weather_rows)
    weather_chip = "Rain risk" if rain_risk else "Heatwave" if heatwave else "Clear"

    return {
        "store_id": request.store_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weather_summary": weather_summary,
        "weather_forecast": weather_rows,
        "upcoming_festival": upcoming_festival,
        "weather_chip": weather_chip,
        "festival_chip": upcoming_festival if upcoming_festival != "No listed festival in the forecast horizon" else None,
        "context_used_by_model": {
            "weather": "rainfall_mm" in forecaster.feature_columns,
            "festival": "days_to_next_festival" in forecaster.feature_columns,
        },
        "predictions": predictions,
    }
