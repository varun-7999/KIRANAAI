from typing import Literal

from pydantic import BaseModel, Field


class SalesHistoryPoint(BaseModel):
    date: str
    units_sold: float = Field(ge=0)
    zero_type: Literal['genuine', 'stockout-censored', 'unlogged'] | None = None


class ItemForecastRequest(BaseModel):
    item_id: str
    item_name: str | None = None
    category: str
    current_stock: float = Field(ge=0)
    is_perishable: bool
    history: list[SalesHistoryPoint]


class PredictionRequest(BaseModel):
    store_id: str
    location: str
    horizon_days: Literal[7, 14, 30] = 7
    items: list[ItemForecastRequest]


class ItemPrediction(BaseModel):
    item_id: str
    item_name: str | None = None
    category_tier: str | None = None
    default_horizon: str | None = None
    predicted_7d_demand: float
    predicted_horizon_demand: float
    daily_forecast: list[float]
    weekly_forecast: dict[str, float] | None = None
    model_used: str
    cold_start_fallback: bool
    context_reasons: list[str] = []
    weather_rain_risk: bool = False
    heatwave_risk: bool = False
    lead_time_days: int | None = None


class PredictionResponse(BaseModel):
    store_id: str
    generated_at: str
    weather_summary: str
    upcoming_festival: str
    weather_forecast: list[dict] = []
    context_used_by_model: dict[str, bool] = {}
    weather_chip: str = "Clear"
    festival_chip: str | None = None
    predictions: list[ItemPrediction]
