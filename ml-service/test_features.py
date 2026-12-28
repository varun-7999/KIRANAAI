import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.features import build_feature_table, clean_sales


class FeaturePipelineTests(unittest.TestCase):
    def test_missing_dates_are_filled_with_zero_sales(self):
        raw = pd.DataFrame([
            {
                "date": "2026-11-01",
                "item_id": "ITM01",
                "item_name": "Milk",
                "category": "Dairy",
                "units_sold": 10,
                "current_stock": 5,
                "is_perishable": "true",
            },
            {
                "date": "2026-11-03",
                "item_id": "ITM01",
                "item_name": "Milk",
                "category": "Dairy",
                "units_sold": 14,
                "current_stock": 5,
                "is_perishable": "true",
            },
        ])

        clean = clean_sales(raw)
        self.assertEqual(len(clean), 3)
        self.assertEqual(clean.loc[clean["date"] == pd.Timestamp("2026-11-02"), "units_sold"].iloc[0], 0)

    def test_lag_one_uses_previous_row_not_current_row(self):
        raw = pd.read_csv(ROOT / "data" / "demo_kirana.csv")
        features = build_feature_table(raw, ROOT / "data" / "festivals.json")
        milk = features[features["item_id"] == "ITM01"].sort_values("date").reset_index(drop=True)

        self.assertTrue(pd.isna(milk.loc[0, "lag_1"]))
        self.assertEqual(milk.loc[1, "lag_1"], milk.loc[0, "units_sold"])
        self.assertIn("rolling_avg_7", features.columns)


if __name__ == "__main__":
    unittest.main()
