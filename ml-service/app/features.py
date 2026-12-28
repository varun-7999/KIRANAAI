from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "date",
    "item_id",
    "item_name",
    "category",
    "units_sold",
    "current_stock",
    "is_perishable",
}


def clean_sales(raw: pd.DataFrame) -> pd.DataFrame:
    """Standardize sales data and fill missing item dates with zero sales."""
    missing = REQUIRED_COLUMNS.difference(raw.columns)
    if missing:
        raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing))}")

    frame = raw.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
    frame = frame.dropna(subset=["date", "item_id"])

    frame["units_sold"] = pd.to_numeric(frame["units_sold"], errors="coerce").fillna(0).clip(lower=0)
    frame["current_stock"] = pd.to_numeric(frame["current_stock"], errors="coerce").fillna(0).clip(lower=0)
    frame["is_perishable"] = frame["is_perishable"].astype(str).str.lower().isin(
        {"true", "1", "yes", "y"}
    )

    text_columns = ["item_id", "item_name", "category"]
    for column in text_columns:
        frame[column] = frame[column].astype("string").str.strip()

    if "zero_type" in frame.columns:
        censored = frame["zero_type"].astype("string").str.lower().eq("stockout-censored")
        frame.loc[censored, "units_sold"] = np.nan
        frame["units_sold"] = frame.groupby("item_id", dropna=False)["units_sold"].transform(
            lambda values: values.fillna(values.median() if values.notna().sum() else 0)
        ).clip(lower=0)

    frame = frame.drop_duplicates(subset=["date", "item_id"], keep="last")
    if frame.empty:
        return frame

    result_parts = []
    for (item_id, item_name, category), item_rows in frame.groupby(
        ["item_id", "item_name", "category"],
        dropna=False,
        sort=False,
    ):
        item_rows = item_rows.sort_values("date").set_index("date")
        latest_stock = item_rows["current_stock"].dropna().iloc[-1] if item_rows["current_stock"].notna().any() else 0
        latest_perishable = bool(item_rows["is_perishable"].dropna().iloc[-1]) if item_rows["is_perishable"].notna().any() else False
        full_dates = pd.date_range(item_rows.index.min(), item_rows.index.max(), freq="D")
        item_rows = item_rows.reindex(full_dates)
        item_rows.index.name = "date"
        item_rows["item_id"] = item_id
        item_rows["item_name"] = item_name
        item_rows["category"] = category
        item_rows["current_stock"] = float(latest_stock)
        item_rows["is_perishable"] = latest_perishable
        item_rows["units_sold"] = item_rows["units_sold"].fillna(0)
        result_parts.append(item_rows.reset_index())

    return pd.concat(result_parts, ignore_index=True)


def load_festival_calendar(path: str | Path) -> pd.DataFrame:
    festivals = pd.read_json(Path(path), typ="frame")
    required = {"date", "name"}
    if not required.issubset(festivals.columns):
        raise ValueError("Festival calendar must contain date and name columns")
    festivals["date"] = pd.to_datetime(festivals["date"])
    return festivals.sort_values("date").reset_index(drop=True)


def add_calendar_features(
    frame: pd.DataFrame,
    festival_calendar: pd.DataFrame,
) -> pd.DataFrame:
    result = frame.copy()
    result["day_of_week"] = result["date"].dt.dayofweek
    result["is_weekend"] = result["day_of_week"].isin([5, 6]).astype(int)
    result["month"] = result["date"].dt.month

    festival_dates = set(festival_calendar["date"])
    result["is_festival_week"] = 0

    if festival_dates:
        days_to_next = []
        for current_date in result["date"]:
            future_dates = [festival_date for festival_date in festival_dates if festival_date >= current_date]
            if future_dates:
                days = int((min(future_dates) - current_date).days)
                days_to_next.append(days)
                if days <= 7:
                    continue
            else:
                days = -1
                days_to_next.append(days)
        result["days_to_next_festival"] = days_to_next

        result["is_festival_week"] = result["days_to_next_festival"].apply(
            lambda days: int(0 <= days <= 7)
        )

    else:
        result["days_to_next_festival"] = -1

    result["festival_name"] = result["date"].apply(
        lambda current_date: next(
            (
                row["name"]
                for _, row in festival_calendar.iterrows()
                if abs((row["date"] - current_date).days) <= 3
            ),
            "",
        )
    )
    return result


def merge_weather(frame: pd.DataFrame, weather: pd.DataFrame | None) -> pd.DataFrame:
    result = frame.copy()
    if weather is None:
        result["rainfall_mm"] = 0.0
        result["temp_c"] = np.nan
        result["is_heavy_rain"] = 0
        return result

    weather = weather.copy()
    weather["date"] = pd.to_datetime(weather["date"])
    weather = weather[["date", "rainfall_mm", "temp_c"]].drop_duplicates("date")
    result = result.merge(weather, on="date", how="left")
    result["rainfall_mm"] = result["rainfall_mm"].fillna(0.0)
    result["temp_c"] = result["temp_c"].ffill().bfill()
    result["is_heavy_rain"] = (result["rainfall_mm"] >= 20).astype(int)
    return result


def add_lag_and_rolling_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Create lag features with shift(1) before any rolling calculation."""
    result = frame.sort_values(["item_id", "date"]).copy()
    grouped = result.groupby("item_id", sort=False)["units_sold"]

    result["lag_1"] = grouped.shift(1)
    result["lag_7"] = grouped.shift(7)
    result["lag_14"] = grouped.shift(14)

    shifted = grouped.shift(1)
    result["rolling_avg_7"] = shifted.groupby(result["item_id"], sort=False).transform(
        lambda values: values.rolling(window=7, min_periods=1).mean()
    )
    result["rolling_std_7"] = shifted.groupby(result["item_id"], sort=False).transform(
        lambda values: values.rolling(window=7, min_periods=1).std()
    )

    return result


def build_feature_table(
    raw_sales: pd.DataFrame,
    festival_path: str | Path,
    weather: pd.DataFrame | None = None,
) -> pd.DataFrame:
    clean = clean_sales(raw_sales)
    if clean.empty:
        return clean

    calendar = load_festival_calendar(festival_path)
    featured = add_calendar_features(clean, calendar)
    featured = merge_weather(featured, weather)
    return add_lag_and_rolling_features(featured)
