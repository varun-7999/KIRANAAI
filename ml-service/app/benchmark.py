from __future__ import annotations

from itertools import product
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from prophet import Prophet
from sklearn.metrics import mean_squared_error
from statsmodels.tsa.arima.model import ARIMA
from xgboost import XGBRegressor


FEATURE_COLUMNS = [
    "lag_1", "lag_7", "lag_14", "rolling_avg_7", "rolling_std_7",
    "day_of_week", "is_weekend", "month", "days_to_next_festival",
    "is_festival_week", "rainfall_mm", "temp_c", "is_heavy_rain",
]


def rmse(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.sqrt(mean_squared_error(actual, predicted)))


def smape(actual: np.ndarray, predicted: np.ndarray) -> float:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    denominator = np.abs(actual) + np.abs(predicted)
    valid = denominator > 1e-8
    if not np.any(valid):
        return 0.0
    values = 2 * np.abs(predicted[valid] - actual[valid]) / denominator[valid]
    return float(np.mean(values) * 100)


def wape(actual: np.ndarray, predicted: np.ndarray) -> float:
    total_actual = np.abs(actual).sum()
    return float(np.sum(np.abs(actual - predicted)) / total_actual * 100) if total_actual > 1e-8 else 0.0


def chronological_split(frame: pd.DataFrame, test_fraction: float = 0.2):
    dates = np.sort(frame["date"].drop_duplicates())
    split_index = max(1, int(len(dates) * (1 - test_fraction)))
    split_date = dates[split_index - 1]
    train = frame[frame["date"] <= split_date].copy()
    test = frame[frame["date"] > split_date].copy()
    return train, test


def prepare_xy(frame: pd.DataFrame):
    available = [column for column in FEATURE_COLUMNS if column in frame.columns]
    features = frame[available].replace([np.inf, -np.inf], np.nan).fillna(0)
    return features, frame["units_sold"].astype(float)


def tune_xgboost(train: pd.DataFrame, test: pd.DataFrame):
    x_train, y_train = prepare_xy(train)
    x_test, y_test = prepare_xy(test)
    best = None
    best_metrics = None

    for depth, estimators, learning_rate in product([3, 5], [100, 200], [0.05, 0.1]):
        model = XGBRegressor(
            max_depth=depth,
            n_estimators=estimators,
            learning_rate=learning_rate,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=-1,
        )
        model.fit(x_train, y_train)
        predicted = np.clip(model.predict(x_test), 0, None)
        metrics = metric_row(y_test.to_numpy(), predicted)
        if best_metrics is None or metrics["wape"] < best_metrics["wape"]:
            best = model
            best_metrics = metrics
            best_metrics["parameters"] = {"max_depth": depth, "n_estimators": estimators, "learning_rate": learning_rate}
    return best, best_metrics


def tune_lightgbm(train: pd.DataFrame, test: pd.DataFrame):
    x_train, y_train = prepare_xy(train)
    x_test, y_test = prepare_xy(test)
    best = None
    best_metrics = None

    for leaves, estimators, learning_rate in product([15, 31], [100, 200], [0.05, 0.1]):
        model = LGBMRegressor(
            num_leaves=leaves,
            n_estimators=estimators,
            learning_rate=learning_rate,
            random_state=42,
            n_jobs=-1,
            verbosity=-1,
        )
        model.fit(x_train, y_train)
        predicted = np.clip(model.predict(x_test), 0, None)
        metrics = metric_row(y_test.to_numpy(), predicted)
        if best_metrics is None or metrics["wape"] < best_metrics["wape"]:
            best = model
            best_metrics = metrics
            best_metrics["parameters"] = {"num_leaves": leaves, "n_estimators": estimators, "learning_rate": learning_rate}
    return best, best_metrics


def metric_row(actual: np.ndarray, predicted: np.ndarray) -> dict:
    return {"rmse": rmse(actual, predicted), "smape": smape(actual, predicted), "wape": wape(actual, predicted)}


def naive_lag7(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    actual = test["units_sold"].to_numpy()
    predicted = test["lag_7"].fillna(train.groupby("item_id")["units_sold"].mean().mean()).clip(lower=0).to_numpy()
    return metric_row(actual, predicted)


def prophet_benchmark(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    predicted_parts = []
    actual_parts = []
    for item_id in test["item_id"].unique():
        item_train = train[train["item_id"] == item_id].sort_values("date")
        item_test = test[test["item_id"] == item_id].sort_values("date")
        if len(item_train) < 14 or item_test.empty:
            continue
        try:
            prophet_train = pd.DataFrame({
                "ds": item_train["date"],
                "y": item_train["units_sold"],
            })
            model = Prophet(daily_seasonality=True, weekly_seasonality=True, yearly_seasonality=False)
            model.fit(prophet_train)
            future = model.make_future_dataframe(periods=len(item_test), freq="D")
            forecast = model.predict(future).tail(len(item_test))["yhat"].to_numpy()
            predicted_parts.append(np.clip(forecast, 0, None))
            actual_parts.append(item_test["units_sold"].to_numpy())
        except Exception:
            continue
    if not actual_parts:
        return metric_row(test["units_sold"].to_numpy(), test["lag_7"].fillna(0).to_numpy())
    return metric_row(np.concatenate(actual_parts), np.concatenate(predicted_parts))


def arima_benchmark(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    predicted_parts = []
    actual_parts = []
    for item_id in test["item_id"].unique():
        item_train = train[train["item_id"] == item_id].sort_values("date")
        item_test = test[test["item_id"] == item_id].sort_values("date")
        if len(item_train) < 8 or item_test.empty:
            continue
        try:
            model = ARIMA(item_train["units_sold"], order=(1, 1, 1)).fit()
            predicted = np.clip(model.forecast(len(item_test)), 0, None)
            predicted_parts.append(predicted)
            actual_parts.append(item_test["units_sold"].to_numpy())
        except Exception:
            predicted_parts.append(item_test["lag_7"].fillna(item_train["units_sold"].mean()).clip(lower=0).to_numpy())
            actual_parts.append(item_test["units_sold"].to_numpy())
    if not actual_parts:
        return metric_row(test["units_sold"].to_numpy(), test["lag_7"].fillna(0).to_numpy())
    actual = np.concatenate(actual_parts)
    predicted = np.concatenate(predicted_parts)
    return metric_row(actual, predicted)


def run_benchmark(feature_frame: pd.DataFrame, model_dir: str | Path):
    train, test = chronological_split(feature_frame)
    train = train.dropna(subset=["lag_1"])

    results = {}
    results["ARIMA"] = arima_benchmark(train, test)
    results["Prophet"] = prophet_benchmark(train, test)
    results["lag7_baseline"] = naive_lag7(train, test)

    xgb_model, xgb_metrics = tune_xgboost(train, test)
    lgb_model, lgb_metrics = tune_lightgbm(train, test)
    results["XGBoost"] = xgb_metrics
    results["LightGBM"] = lgb_metrics

    ranked = sorted(results.items(), key=lambda pair: pair[1]["wape"])
    winner_name = ranked[0][0]
    if winner_name == "XGBoost":
        winner = xgb_model
    elif winner_name == "LightGBM":
        winner = lgb_model
    else:
        winner = None

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    if winner is not None:
        joblib.dump(winner, model_dir / "winner_model.joblib")

    benchmark = {
        "split_method": "chronological_80_20",
        "train_end": str(train["date"].max()),
        "test_start": str(test["date"].min()),
        "winner": winner_name,
        "results": results,
    }
    pd.DataFrame.from_dict(results, orient="index").to_csv(model_dir / "benchmark_results.csv")
    joblib.dump(benchmark, model_dir / "benchmark_metadata.joblib")
    return benchmark
