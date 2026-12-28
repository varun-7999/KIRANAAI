import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.features import clean_sales, merge_weather
from app.weather import parse_weather_response


class Phase1Tests(unittest.TestCase):
    def test_missing_weather_columns_use_safe_defaults(self):
        sales = pd.DataFrame({"date": pd.to_datetime(["2026-11-01"]), "item_id": ["ITM01"]})
        result = merge_weather(sales, None)
        self.assertEqual(result.loc[0, "rainfall_mm"], 0.0)
        self.assertEqual(result.loc[0, "is_heavy_rain"], 0)

    def test_weather_parser_converts_daily_payload(self):
        payload = {
            "daily": [
                {"dt": 1793510400, "rain": 24.5, "temp": {"day": 21.2}},
                {"dt": 1793596800, "rain": None, "temp": {"day": 22.0}},
            ]
        }
        weather = parse_weather_response(payload, forecast_days=7)
        self.assertEqual(len(weather), 2)
        self.assertEqual(weather.loc[0, "rainfall_mm"], 24.5)
        self.assertEqual(weather.loc[1, "rainfall_mm"], 0.0)

    def test_missing_dates_receive_zero_sales(self):
        raw = pd.DataFrame([
            {"date": "2026-11-01", "item_id": "ITM01", "item_name": "Milk", "category": "Dairy", "units_sold": 10, "current_stock": 5, "is_perishable": True},
            {"date": "2026-11-03", "item_id": "ITM01", "item_name": "Milk", "category": "Dairy", "units_sold": 14, "current_stock": 5, "is_perishable": True},
        ])
        result = clean_sales(raw)
        middle = result[result["date"] == pd.Timestamp("2026-11-02")]
        self.assertEqual(len(middle), 1)
        self.assertEqual(middle.iloc[0]["units_sold"], 0)


if __name__ == "__main__":
    unittest.main()
