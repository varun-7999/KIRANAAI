from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_percentage_error, mean_squared_error

from app.features import build_feature_table


FEATURE_COLUMNS = [
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_avg_7",
    "rolling_std_7",
    "day_of_week",
    "is_weekend",
    "month",
    "days_to_next_festival",
    "is_festival_week",
    "rainfall_mm",
    "temp_c",
    "is_heavy_rain",
]


def load_weather(path: Path | None) -> pd.DataFrame | None:
    if path is None:
        return None
    frame = pd.read_csv(path)
    required = {"date", "rainfall_mm", "temp_c"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Weather CSV missing columns: {', '.join(sorted(missing))}")
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["rainfall_mm"] = pd.to_numeric(frame["rainfall_mm"], errors="coerce").fillna(0)
    frame["temp_c"] = pd.to_numeric(frame["temp_c"], errors="coerce")
    return frame.dropna(subset=["date"])[["date", "rainfall_mm", "temp_c"]]


def load_uci_workbook(workbook_path: Path) -> pd.DataFrame:
    frames = []
    for sheet in ["Year 2009-2010", "Year 2010-2011"]:
        frame = pd.read_excel(
            workbook_path,
            sheet_name=sheet,
            usecols=["Invoice", "StockCode", "Quantity", "InvoiceDate", "Country"],
        )
        frame = frame[frame["Country"].eq("United Kingdom")]
        frame = frame[~frame["Invoice"].astype(str).str.startswith("C")]
        frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="coerce")
        frame = frame[frame["Quantity"].gt(0) & frame["InvoiceDate"].notna()].copy()
        frame["date"] = pd.to_datetime(frame["InvoiceDate"], errors="coerce").dt.normalize()
        frame["item_id"] = frame["StockCode"].astype(str).str.strip()
        frame["item_name"] = frame["item_id"]
        frame["category"] = "UCI Retail"
        frame["current_stock"] = 0.0
        frame["is_perishable"] = False
        frame = frame.rename(columns={"Quantity": "units_sold"})
        frames.append(frame[["date", "item_id", "item_name", "category", "units_sold", "current_stock", "is_perishable"]])

    transactions = pd.concat(frames, ignore_index=True)
    transactions = transactions.dropna(subset=["date", "item_id"])
    item_totals = transactions.groupby("item_id")["units_sold"].sum().sort_values(ascending=False)
    top_items = item_totals.head(5).index
    daily = transactions[transactions["item_id"].isin(top_items)].groupby(
        ["date", "item_id", "item_name", "category", "current_stock", "is_perishable"],
        as_index=False,
    )["units_sold"].sum()
    return daily


def train(data_path: Path | None, weather_path: Path | None, festival_path: Path, model_dir: Path, uci_workbook: Path | None = None) -> dict:
    if uci_workbook is not None:
        raw = load_uci_workbook(uci_workbook)
        training_source = str(uci_workbook.resolve())
    else:
        if data_path is None:
            raise ValueError("Provide --data or --uci-workbook")
        raw = pd.read_csv(data_path)
        training_source = str(data_path.resolve())
    weather = load_weather(weather_path)
    featured = build_feature_table(raw, festival_path, weather)

    if len(featured) < 30:
        raise ValueError("At least 30 daily item rows are required after cleaning and calendar expansion")

    featured = featured.dropna(subset=["lag_1", "lag_7", "lag_14"])
    if len(featured) < 20:
        raise ValueError("At least 20 complete lag-feature rows are required")

    dates = np.sort(featured["date"].drop_duplicates())
    split_index = max(1, int(len(dates) * 0.8))
    split_date = dates[split_index - 1]
    train_frame = featured[featured["date"] <= split_date]
    test_frame = featured[featured["date"] > split_date]

    if train_frame.empty or test_frame.empty:
        raise ValueError("Training data needs rows on both sides of the chronological split")

    x_train = train_frame[FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).fillna(0)
    y_train = train_frame["units_sold"].astype(float)
    x_test = test_frame[FEATURE_COLUMNS].replace([np.inf, -np.inf], np.nan).fillna(0)
    y_test = test_frame["units_sold"].astype(float)

    model = LGBMRegressor(
        num_leaves=31,
        n_estimators=200,
        learning_rate=0.05,
        random_state=42,
        n_jobs=-1,
        verbosity=-1,
    )
    model.fit(x_train, y_train)

    predicted = np.clip(model.predict(x_test), 0, None)
    rmse = float(np.sqrt(mean_squared_error(y_test, predicted)))
    mape = float(mean_absolute_percentage_error(y_test, predicted) * 100)

    model_dir.mkdir(parents=True, exist_ok=True)
    weather_source = str(weather_path.resolve()) if weather_path else None
    festival_dates = pd.read_json(festival_path)["date"] if festival_path.exists() else pd.Series(dtype="datetime64[ns]")
    historical_weather_available = bool(weather is not None)
    historical_festival_available = bool(
        len(festival_dates) > 0
        and pd.to_datetime(festival_dates).between(featured["date"].min(), featured["date"].max()).any()
    )

    metadata = {
        "winner": "LightGBM",
        "model_family": "LightGBM",
        "feature_columns": FEATURE_COLUMNS,
        "training_source": training_source,
        "weather_source": weather_source,
        "festival_source": str(festival_path.resolve()),
        "historical_weather_available": historical_weather_available,
        "historical_festival_available": historical_festival_available,
        "training_rows": int(len(train_frame)),
        "test_rows": int(len(test_frame)),
        "train_end": str(pd.Timestamp(split_date).date()),
        "test_start": str(pd.Timestamp(test_frame["date"].min()).date()),
        "rmse": rmse,
        "mape": mape,
    }
    joblib.dump({"model": model, **metadata}, model_dir / "winner_model.joblib")
    joblib.dump(metadata, model_dir / "benchmark_metadata.joblib")

    result_path = model_dir / "kirana_training_results.json"
    result_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a KiranaAI LightGBM demand model")
    parser.add_argument("--data", type=Path, help="CSV with daily item sales")
    parser.add_argument("--uci-workbook", type=Path, help="UCI Online Retail II XLSX workbook")
    parser.add_argument("--weather", type=Path, help="CSV with date,rainfall_mm,temp_c")
    parser.add_argument("--festivals", type=Path, default=Path(__file__).resolve().parent / "data" / "festivals.json")
    parser.add_argument("--model-dir", type=Path, default=Path(__file__).resolve().parent / "models")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(json.dumps(train(arguments.data, arguments.weather, arguments.festivals, arguments.model_dir, arguments.uci_workbook), indent=2))
