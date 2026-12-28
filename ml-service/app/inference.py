from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.benchmark import FEATURE_COLUMNS
from app.context_layer import category_lead_time, category_tier, contextual_multiplier


class DemandForecaster:
    def __init__(self, model_dir: str | Path):
        self.model_dir = Path(model_dir)
        self.model = None
        self.metadata = None
        self.feature_columns = FEATURE_COLUMNS
        self._model_mtime_ns = None
        self.reload_model_if_changed()

    def reload_model_if_changed(self) -> None:
        model_path = self.model_dir / "winner_model.joblib"
        if not model_path.exists():
            return
        model_mtime_ns = model_path.stat().st_mtime_ns
        if model_mtime_ns == self._model_mtime_ns:
            return

        artifact = joblib.load(model_path)
        if isinstance(artifact, dict) and "model" in artifact:
            self.model = artifact["model"]
            self.feature_columns = artifact.get("feature_columns", FEATURE_COLUMNS)
            self.metadata = artifact
        else:
            self.model = artifact
            metadata_path = self.model_dir / "benchmark_metadata.joblib"
            if metadata_path.exists():
                self.metadata = joblib.load(metadata_path)
                self.feature_columns = self.metadata.get("feature_columns", FEATURE_COLUMNS)
        self._model_mtime_ns = model_mtime_ns

    def category_fallback(self, history: list[dict], horizon_days: int) -> tuple[list[float], bool]:
        values = [float(point["units_sold"]) for point in history]
        if not values:
            daily = [0.0] * horizon_days
            return daily, True
        average = float(np.mean(values[-14:]))
        daily = [round(average, 2) for _ in range(horizon_days)]
        return daily, True

    def forecast_item(
        self,
        item: dict,
        horizon_days: int,
        weather: list[dict] | None = None,
        festivals: list[dict] | None = None,
    ) -> dict:
        self.reload_model_if_changed()
        history_frame = pd.DataFrame(item["history"])
        if history_frame.empty:
            history = []
        else:
            history_frame["date"] = pd.to_datetime(history_frame["date"], errors="coerce").dt.normalize()
            history_frame["units_sold"] = pd.to_numeric(history_frame["units_sold"], errors="coerce").fillna(0).clip(lower=0)
            history_frame = history_frame.dropna(subset=["date"]).drop_duplicates("date", keep="last")
            history_frame = history_frame.sort_values("date").set_index("date")
            if not history_frame.empty:
                daily_dates = pd.date_range(history_frame.index.min(), history_frame.index.max(), freq="D")
                history_frame = history_frame.reindex(daily_dates)
                history_frame.index.name = "date"
                history_frame["units_sold"] = history_frame["units_sold"].fillna(0)
                history = [
                    {"date": date_value.strftime("%Y-%m-%d"), "units_sold": float(units_sold)}
                    for date_value, units_sold in history_frame["units_sold"].items()
                ]
            else:
                history = []

        if len(history) < 14:
            daily, cold_start = self.category_fallback(history, horizon_days)
        elif self.model is None:
            daily = [float(np.mean([point["units_sold"] for point in history[-7:]])) for _ in range(horizon_days)]
            model_name = "rolling_average_fallback"
            cold_start = False
        else:
            sales = pd.DataFrame(history)
            sales["date"] = pd.to_datetime(sales["date"])
            sales["units_sold"] = sales["units_sold"].astype(float)
            weather_by_date = {row["date"]: row for row in (weather or [])}
            festival_dates = sorted(
                (pd.Timestamp(festival["date"]), festival["name"])
                for festival in (festivals or [])
            )
            daily = []

            for offset in range(horizon_days):
                forecast_date = sales["date"].max() + timedelta(days=offset + 1)
                lag_1 = sales["units_sold"].iloc[-1]
                lag_7 = sales["units_sold"].iloc[-7] if len(sales) >= 7 else lag_1
                lag_14 = sales["units_sold"].iloc[-14] if len(sales) >= 14 else lag_1
                shifted = sales["units_sold"].tail(7)
                weather_row = weather_by_date.get(forecast_date.strftime("%Y-%m-%d"), {})
                upcoming_festivals = [
                    (festival_date, festival_name)
                    for festival_date, festival_name in festival_dates
                    if festival_date >= forecast_date.normalize()
                ]
                days_to_next_festival = (
                    int((upcoming_festivals[0][0] - forecast_date.normalize()).days)
                    if upcoming_festivals
                    else -1
                )
                features = {
                    "lag_1": lag_1,
                    "lag_7": lag_7,
                    "lag_14": lag_14,
                    "rolling_avg_7": float(shifted.mean()),
                    "rolling_std_7": float(shifted.std() or 0),
                    "day_of_week": forecast_date.dayofweek,
                    "is_weekend": int(forecast_date.dayofweek in (5, 6)),
                    "month": forecast_date.month,
                    "days_to_next_festival": days_to_next_festival,
                    "is_festival_week": int(0 <= days_to_next_festival <= 7),
                    "rainfall_mm": float(weather_row.get("rainfall_mm") or 0.0),
                    "temp_c": float(weather_row["temp_c"]) if weather_row.get("temp_c") is not None else 0.0,
                    "is_heavy_rain": int(float(weather_row.get("rainfall_mm") or 0.0) >= 20),
                }
                model_features = [features[column] for column in self.feature_columns]
                prediction = float(self.model.predict(pd.DataFrame([model_features], columns=self.feature_columns))[0])
                daily.append(max(0.0, round(prediction, 2)))
                sales = pd.concat([sales, pd.DataFrame([{"date": forecast_date, "units_sold": prediction}])], ignore_index=True)

            model_name = (
                self.metadata.get("winner") or self.metadata.get("model_family", "trained_model")
                if self.metadata
                else "trained_model"
            )
            cold_start = False

        latest_date = pd.to_datetime(history[-1]["date"])
        category = item.get("category", "")
        item_name = item.get("item_name") or item["item_id"]
        is_perishable = bool(item.get("is_perishable", False))
        tier = category_tier(category, item_name, is_perishable)
        lead_time = category_lead_time(tier)
        weather_by_date = {row["date"]: row for row in (weather or [])}
        context_reasons = []
        rain_risk = False
        heatwave = False
        adjusted = []

        for offset, baseline in enumerate(daily):
            forecast_date = latest_date + timedelta(days=offset + 1)
            weather_row = weather_by_date.get(forecast_date.strftime("%Y-%m-%d"), {})
            multiplier, reasons, has_rain = contextual_multiplier(
                forecast_date.date(), category, item_name, is_perishable, weather_row
            )
            adjusted_value = max(0.0, round(float(baseline) * multiplier, 2))
            adjusted.append(adjusted_value)
            rain_risk = rain_risk or has_rain
            temp_c = weather_row.get("temp_c")
            heatwave = heatwave or (temp_c is not None and float(temp_c) >= 38)
            context_reasons.extend(reason for reason in reasons if reason not in context_reasons)

        daily = adjusted
        weekly = None
        if horizon_days == 30:
            weekly = {
                f"W{week}": round(sum(daily[(week - 1) * 7:week * 7]), 2)
                for week in range(1, 5)
            }

        default_horizon = "7D" if is_perishable else "14D" if tier == "fmcg" else "30D"
        tier_labels = {
            "perishables": "Perishables",
            "fmcg": "FMCG",
            "staples": "Staples",
            "household": "Household",
        }
        if len(history) < 14:
            model_name = "category_cold_start"

        return {
            "item_id": item["item_id"],
            "item_name": item_name,
            "category_tier": tier_labels[tier],
            "default_horizon": default_horizon,
            "predicted_7d_demand": round(sum(daily[:7]), 2),
            "predicted_horizon_demand": round(sum(daily), 2),
            "daily_forecast": daily,
            "weekly_forecast": weekly,
            "model_used": model_name,
            "cold_start_fallback": cold_start,
            "context_reasons": context_reasons,
            "weather_rain_risk": rain_risk,
            "heatwave_risk": heatwave,
            "lead_time_days": lead_time,
        }
