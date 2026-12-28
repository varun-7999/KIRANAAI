from __future__ import annotations

import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from prophet import Prophet
from sklearn.metrics import mean_squared_error
from statsmodels.tsa.arima.model import ARIMA
from xgboost import XGBRegressor


ROOT = Path(__file__).resolve().parent
WORKBOOK = ROOT / "data" / "uci_retail_source" / "online_retail_II.xlsx"
RESULTS = ROOT / "results"
TRAIN_DAYS = 60
VALIDATION_DAYS = 14
TEST_DAYS = 14
MAX_ITEMS = 5
MIN_ACTIVE_DAYS = 45
FEATURE_COLUMNS = [
    "lag_1", "lag_7", "lag_14", "rolling_avg_7", "rolling_std_7",
    "day_of_week", "is_weekend", "month",
]


def metrics(actual: list[float], predicted: list[float]) -> dict[str, float]:
    y = np.asarray(actual, dtype=float)
    p = np.clip(np.asarray(predicted, dtype=float), 0, None)
    denominator = np.abs(y) + np.abs(p)
    valid = denominator > 1e-8
    smape = float(np.mean(2 * np.abs(y[valid] - p[valid]) / denominator[valid]) * 100) if valid.any() else 0.0
    total = np.abs(y).sum()
    wape = float(np.abs(y - p).sum() / total * 100) if total > 1e-8 else 0.0
    return {"rmse": float(np.sqrt(mean_squared_error(y, p))), "smape": smape, "wape": wape}


def load_daily_item_sales() -> tuple[pd.DataFrame, dict]:
    selected = []
    for sheet in ["Year 2009-2010", "Year 2010-2011"]:
        frame = pd.read_excel(WORKBOOK, sheet_name=sheet, usecols=["Invoice", "StockCode", "Quantity", "InvoiceDate", "Country"])
        frame = frame[frame["Country"].eq("United Kingdom")]
        invoice = frame["Invoice"].astype(str)
        frame = frame[~invoice.str.startswith("C")]
        frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="coerce")
        frame = frame[frame["Quantity"].gt(0) & frame["InvoiceDate"].notna()]
        frame["date"] = pd.to_datetime(frame["InvoiceDate"]).dt.normalize()
        frame["item_id"] = frame["StockCode"].astype(str).str.strip()
        selected.append(frame[["date", "item_id", "Quantity"]])

    transactions = pd.concat(selected, ignore_index=True)
    daily = transactions.groupby(["date", "item_id"], as_index=False)["Quantity"].sum()
    item_summary = daily.groupby("item_id").agg(
        total_units=("Quantity", "sum"),
        active_days=("date", "nunique"),
        first_date=("date", "min"),
        last_date=("date", "max"),
    )
    item_summary["span_days"] = (item_summary["last_date"] - item_summary["first_date"]).dt.days + 1
    candidates = item_summary[
        (item_summary["active_days"] >= MIN_ACTIVE_DAYS)
        & (item_summary["span_days"] >= 180)
    ].sort_values(["total_units", "active_days"], ascending=False).head(MAX_ITEMS)
    if len(candidates) < 3:
        raise RuntimeError(f"Need at least 3 recurring item series, found {len(candidates)}")

    start = candidates["first_date"].max()
    common_end = candidates["last_date"].min()
    end = min(common_end, start + pd.Timedelta(days=179))
    calendar = pd.date_range(start, end, freq="D")
    items = candidates.index.tolist()
    panel = (
        daily[daily["item_id"].isin(items)]
        .pivot(index="date", columns="item_id", values="Quantity")
        .reindex(index=calendar, columns=items)
        .fillna(0.0)
    )
    panel.index.name = "date"
    panel.columns.name = "item_id"
    meta = {
        "source": "UCI Online Retail II",
        "source_url": "https://archive.ics.uci.edu/dataset/502/online+retail+ii",
        "source_doi": "10.24432/C5CG6D",
        "country_filter": "United Kingdom",
        "rows_after_filter": int(len(transactions)),
        "item_ids": [str(item) for item in items],
        "item_summaries": {
            str(item): {
                "active_days": int(item_summary.loc[item, "active_days"]),
                "span_days": int(item_summary.loc[item, "span_days"]),
                "total_units": float(item_summary.loc[item, "total_units"]),
            }
            for item in items
        },
        "date_start": str(panel.index.min().date()),
        "date_end": str(panel.index.max().date()),
        "calendar_days": int(len(panel)),
    }
    return panel, meta


def feature_row(history: np.ndarray, forecast_date: pd.Timestamp) -> list[float]:
    last7 = history[-7:]
    return [
        float(history[-1]),
        float(history[-7]) if len(history) >= 7 else float(history[-1]),
        float(history[-14]) if len(history) >= 14 else float(history[-1]),
        float(np.mean(last7)),
        float(np.std(last7)),
        float(forecast_date.dayofweek),
        float(forecast_date.dayofweek >= 5),
        float(forecast_date.month),
    ]


def supervised(history: np.ndarray, dates: pd.DatetimeIndex):
    rows = []
    targets = []
    for index in range(14, len(history)):
        rows.append(feature_row(history[:index], dates[index]))
        targets.append(float(history[index]))
    if len(rows) < 10:
        for index in range(1, len(history)):
            rows.append(feature_row(history[:index], dates[index]))
            targets.append(float(history[index]))
    return np.asarray(rows), np.asarray(targets)


def recursive_tree(model, history: np.ndarray, last_date: pd.Timestamp, horizon: int) -> list[float]:
    values = list(map(float, history))
    output = []
    for step in range(1, horizon + 1):
        date = last_date + pd.Timedelta(days=step)
        prediction = max(0.0, float(model.predict(np.asarray([feature_row(np.asarray(values), date)]))[0]))
        output.append(prediction)
        values.append(prediction)
    return output


def tree_model(family: str, parameters: dict):
    if family == "XGBoost":
        return XGBRegressor(
            **parameters,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=1,
        )
    return LGBMRegressor(
        **parameters,
        random_state=42,
        n_jobs=1,
        verbosity=-1,
    )


def tune_tree(family: str, train: pd.DataFrame, validation: pd.DataFrame, dates: pd.DatetimeIndex) -> dict:
    if family == "XGBoost":
        candidates = [
            {"max_depth": depth, "n_estimators": estimators, "learning_rate": 0.05}
            for depth in (2, 3)
            for estimators in (60, 120)
        ]
    else:
        candidates = [
            {"num_leaves": leaves, "n_estimators": estimators, "learning_rate": 0.05}
            for leaves in (7, 15)
            for estimators in (60, 120)
        ]

    best_params = candidates[0]
    best_wape = float("inf")
    actual = []
    for item in validation.columns:
        actual.extend(validation[item].to_numpy().tolist())

    for parameters in candidates:
        predictions = []
        for item in train.columns:
            history = train[item].to_numpy(dtype=float)
            x_train, y_train = supervised(history, dates[:len(train)])
            model = tree_model(family, parameters)
            model.fit(x_train, y_train)
            predictions.extend(recursive_tree(model, history, dates[len(train) - 1], len(validation)))
        score = metrics(actual, predictions)["wape"]
        if score < best_wape:
            best_wape = score
            best_params = parameters
    return best_params


def predict_model(family: str, history: np.ndarray, history_dates: pd.DatetimeIndex, horizon: int, parameters: dict | None = None) -> list[float]:
    if family == "Lag-7":
        values = list(map(float, history))
        output = []
        for _ in range(horizon):
            prediction = max(0.0, values[-7] if len(values) >= 7 else float(np.mean(values)))
            output.append(prediction)
            values.append(prediction)
        return output

    if family == "ARIMA":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ARIMA(history, order=(1, 1, 1)).fit()
                return np.clip(model.forecast(horizon), 0, None).astype(float).tolist()
        except Exception:
            return predict_model("Lag-7", history, history_dates, horizon)

    if family == "Prophet":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False)
                model.fit(pd.DataFrame({"ds": history_dates, "y": history}))
                future = model.make_future_dataframe(periods=horizon, freq="D", include_history=False)
                return np.clip(model.predict(future)["yhat"].to_numpy(), 0, None).astype(float).tolist()
        except Exception:
            return predict_model("Lag-7", history, history_dates, horizon)

    x_train, y_train = supervised(history, history_dates)
    model = tree_model(family, parameters or {})
    model.fit(x_train, y_train)
    return recursive_tree(model, history, history_dates[-1], horizon)


def run():
    print("Loading and aggregating UCI workbook...", flush=True)
    panel, meta = load_daily_item_sales()
    print(f"Loaded {len(panel)} days across {len(panel.columns)} items.", flush=True)
    dates = pd.DatetimeIndex(panel.index)
    available_origins = len(panel) - TRAIN_DAYS - VALIDATION_DAYS - TEST_DAYS + 1
    if available_origins <= 0:
        raise RuntimeError(f"Only {len(panel)} daily dates available; 88 are required")

    origin_indices = list(range(0, available_origins, TEST_DAYS))
    fold_results = []
    all_predictions = []
    model_families = ["Lag-7", "ARIMA", "Prophet", "XGBoost", "LightGBM"]

    for fold_number, offset in enumerate(origin_indices, start=1):
        print(f"Evaluating rolling fold {fold_number}/{len(origin_indices)}...", flush=True)
        train_start = offset
        train_end = train_start + TRAIN_DAYS
        validation_end = train_end + VALIDATION_DAYS
        test_end = validation_end + TEST_DAYS
        train = panel.iloc[train_start:train_end]
        validation = panel.iloc[train_end:validation_end]
        test = panel.iloc[validation_end:test_end]
        fold_dates = dates[train_start:test_end]
        if len(test) != TEST_DAYS:
            continue

        xgb_parameters = tune_tree("XGBoost", train, validation, fold_dates)
        lgb_parameters = tune_tree("LightGBM", train, validation, fold_dates)
        chosen = {"XGBoost": xgb_parameters, "LightGBM": lgb_parameters}

        training_plus_validation = panel.iloc[train_start:validation_end]
        fit_dates = dates[train_start:validation_end]
        for family in model_families:
            actual = []
            predicted = []
            for item in panel.columns:
                history = training_plus_validation[item].to_numpy(dtype=float)
                forecast = predict_model(
                    family,
                    history,
                    fit_dates,
                    TEST_DAYS,
                    chosen.get(family),
                )
                item_actual = test[item].to_numpy(dtype=float).tolist()
                actual.extend(item_actual)
                predicted.extend(forecast)
                for step, (actual_value, forecast_value) in enumerate(zip(item_actual, forecast), start=1):
                    all_predictions.append({
                        "fold": fold_number,
                        "origin": str(dates[train_start].date()),
                        "date": str(test.index[step - 1].date()),
                        "item_id": str(item),
                        "model": family,
                        "actual_units": actual_value,
                        "forecast_units": forecast_value,
                    })
            score = metrics(actual, predicted)
            fold_results.append({"fold": fold_number, "origin": str(dates[train_start].date()), "model": family, **score})

    folds = pd.DataFrame(fold_results)
    summary = folds.groupby("model").agg(
        folds=("fold", "nunique"),
        rmse_mean=("rmse", "mean"),
        rmse_std=("rmse", "std"),
        smape_mean=("smape", "mean"),
        smape_std=("smape", "std"),
        wape_mean=("wape", "mean"),
        wape_std=("wape", "std"),
    ).reset_index().sort_values("wape_mean")

    RESULTS.mkdir(parents=True, exist_ok=True)
    folds.to_csv(RESULTS / "uci_online_retail_rolling_folds.csv", index=False)
    summary.to_csv(RESULTS / "uci_online_retail_rolling_summary.csv", index=False)
    pd.DataFrame(all_predictions).to_csv(RESULTS / "uci_online_retail_test_predictions.csv", index=False)
    metadata = {
        **meta,
        "evaluation": {
            "method": "rolling_origin_60_train_14_validation_14_test",
            "train_days": TRAIN_DAYS,
            "validation_days": VALIDATION_DAYS,
            "test_days": TEST_DAYS,
            "fold_count": int(folds["fold"].nunique()),
            "fold_step_days": TEST_DAYS,
            "models": model_families,
            "tuning": "XGBoost and LightGBM parameters selected on each fold's validation window; final fold models fit on train plus validation; test window untouched.",
            "sales_definition": "Positive quantities from non-cancelled UK invoices aggregated by item and calendar day; non-sale days reindexed to zero.",
        },
        "selected_parameters": {
            "final_fold": chosen,
        },
    }
    (RESULTS / "uci_online_retail_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    winning_family = str(summary.iloc[0]["model"])
    if winning_family not in {"XGBoost", "LightGBM"}:
        raise RuntimeError(f"The benchmark winner {winning_family} has no deployable tree artifact")

    winning_parameters = chosen[winning_family]
    training_features = []
    training_targets = []
    for item in panel.columns:
        item_features, item_targets = supervised(panel[item].to_numpy(dtype=float), dates)
        training_features.extend(item_features.tolist())
        training_targets.extend(item_targets.tolist())

    deployment_model = tree_model(winning_family, winning_parameters)
    deployment_model.fit(np.asarray(training_features), np.asarray(training_targets))
    models_dir = ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "model": deployment_model,
        "model_family": winning_family,
        "feature_columns": FEATURE_COLUMNS,
        "parameters": winning_parameters,
        "training_source": meta["source"],
        "training_date_start": meta["date_start"],
        "training_date_end": meta["date_end"],
        "evaluation_wape_mean": float(summary.iloc[0]["wape_mean"]),
    }, models_dir / "winner_model.joblib")
    joblib.dump({
        "winner": winning_family,
        "feature_columns": FEATURE_COLUMNS,
        "parameters": winning_parameters,
        "training_source": meta["source"],
        "evaluation": metadata["evaluation"],
        "metrics": summary.iloc[0].to_dict(),
    }, models_dir / "benchmark_metadata.joblib")

    print(summary.to_string(index=False))
    print(f"\nDate coverage: {meta['date_start']} to {meta['date_end']} ({meta['calendar_days']} days)")
    print(f"Items: {len(meta['item_ids'])}; rolling folds: {metadata['evaluation']['fold_count']}")
    print(f"Saved serving model: {models_dir / 'winner_model.joblib'} ({winning_family})")
    print(f"Results: {RESULTS}")


if __name__ == "__main__":
    run()
