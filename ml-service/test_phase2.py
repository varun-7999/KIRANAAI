import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.benchmark import smape, wape
from app.inference import DemandForecaster


class Phase2Tests(unittest.TestCase):
    def test_zero_sales_metrics_are_safe(self):
        actual = np.array([0.0, 0.0])
        predicted = np.array([0.0, 0.0])
        self.assertEqual(smape(actual, predicted), 0.0)
        self.assertEqual(wape(actual, predicted), 0.0)

    def test_cold_start_uses_category_fallback(self):
        forecaster = DemandForecaster(ROOT / "models")
        item = {
            "item_id": "NEW01",
            "history": [{"date": "2026-11-01", "units_sold": 5}],
        }
        result = forecaster.forecast_item(item, 7)
        self.assertTrue(result["cold_start_fallback"])
        self.assertEqual(result["model_used"], "category_cold_start")
        self.assertEqual(len(result["daily_forecast"]), 7)


if __name__ == "__main__":
    unittest.main()
