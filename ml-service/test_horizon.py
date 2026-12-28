import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.inference import DemandForecaster


class HorizonInferenceTests(unittest.TestCase):
    def test_fourteen_day_horizon_has_separate_total(self):
        forecaster = DemandForecaster(ROOT / "models")
        history = [{"date": f"2026-11-{day:02d}", "units_sold": 10 + (day % 3)} for day in range(1, 15)]
        item = {"item_id": "TEST01", "history": history}
        result = forecaster.forecast_item(item, 14)
        self.assertEqual(result["predicted_7d_demand"], sum(result["daily_forecast"][:7]))
        self.assertEqual(result["predicted_horizon_demand"], sum(result["daily_forecast"]))
        self.assertEqual(len(result["daily_forecast"]), 14)


if __name__ == "__main__":
    unittest.main()
