from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
ML_ROOT = ROOT / "ml-service"
sys.path.insert(0, str(ML_ROOT))


def export_results() -> dict:
    from benchmark_public_retail import run

    run()

    result_dir = ML_ROOT / "results"
    summary = pd.read_csv(result_dir / "uci_online_retail_rolling_summary.csv")
    folds = pd.read_csv(result_dir / "uci_online_retail_rolling_folds.csv")
    predictions = pd.read_csv(result_dir / "uci_online_retail_test_predictions.csv")
    metadata = json.loads((result_dir / "uci_online_retail_metadata.json").read_text(encoding="utf-8"))

    model_metrics = {}
    for model in summary["model"].unique():
        rows = folds[folds["model"] == model]
        model_metrics[str(model)] = {
            "mean_rmse": float(rows["rmse"].mean()),
            "std_rmse": float(rows["rmse"].std(ddof=1)) if len(rows) > 1 else 0.0,
            "mean_smape_pct": float(rows["smape"].mean()),
            "std_smape_pct": float(rows["smape"].std(ddof=1)) if len(rows) > 1 else 0.0,
            "mean_wape_pct": float(rows["wape"].mean()),
            "std_wape_pct": float(rows["wape"].std(ddof=1)) if len(rows) > 1 else 0.0,
        }

    paper_summary = {
        "dataset": metadata["source"],
        "source_url": metadata["source_url"],
        "source_doi": metadata["source_doi"],
        "country_filter": metadata["country_filter"],
        "date_range": [metadata["date_start"], metadata["date_end"]],
        "sku_count": len(metadata["item_ids"]),
        "total_daily_rows": metadata["calendar_days"] * len(metadata["item_ids"]),
        "rolling_origin_fold_count": int(folds["fold"].nunique()),
        "train_window_days": metadata["evaluation"]["train_days"],
        "validation_window_days": metadata["evaluation"]["validation_days"],
        "test_window_days": metadata["evaluation"]["test_days"],
        "model_metrics": model_metrics,
    }

    output_dir = ROOT / "paper_results"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "paper_results_summary.json").write_text(json.dumps(paper_summary, indent=2), encoding="utf-8")

    plt.rcParams.update({"font.family": "serif", "font.size": 10, "axes.unicode_minus": False})

    models = list(model_metrics)
    wape = [model_metrics[model]["mean_wape_pct"] for model in models]
    wape_std = [model_metrics[model]["std_wape_pct"] for model in models]
    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)
    ax.bar(models, wape, yerr=wape_std, capsize=4, color="#355840", alpha=0.95)
    ax.set_ylabel("WAPE (%)")
    ax.set_xlabel("Model")
    ax.set_title("Rolling-Origin WAPE Comparison")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    plt.xticks(rotation=20, ha="right")
    plt.tight_layout()
    fig.savefig(output_dir / "fig_wape_comparison.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    sample_sku = str(metadata["item_ids"][0])
    sample = predictions[predictions["item_id"].astype(str).eq(sample_sku)]
    lightgbm = sample[sample["model"] == "LightGBM"]
    if lightgbm.empty:
        lightgbm = sample[sample["model"] == sample["model"].iloc[0]]
    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)
    ax.plot(lightgbm["date"], lightgbm["actual_units"], marker="o", label="Actual", color="#1f2937")
    ax.plot(lightgbm["date"], lightgbm["forecast_units"], marker="o", label="Predicted", color="#355840")
    ax.set_ylabel("Units demanded")
    ax.set_xlabel("Test date")
    ax.set_title(f"Actual vs Predicted Demand - SKU {sample_sku}")
    ax.legend(frameon=False)
    ax.grid(linestyle="--", alpha=0.35)
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    fig.savefig(output_dir / "fig_forecast_sample.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return paper_summary


if __name__ == "__main__":
    print(json.dumps(export_results(), indent=2))
