# KiranaAI — Project Context & Phase-by-Phase Blueprint

> **Purpose of this file:** Provide GitHub Copilot with complete architectural, ML research, API contract, and phase-by-phase implementation context for **KiranaAI**, a 2-month prototype built for the LNCT AIRIC Student-Driven Research & Innovation Program (Phase 1 — Retail Theme).

---

## 1. Project Overview
* **Project Name:** KiranaAI — Demand Forecasting & Smart Inventory Engine for Local Retail
* **Target User:** Small Indian *kirana* (grocery) store owners with minimal technical expertise.
* **Core Problem:** Manual restocking leads to stockouts during weather shifts/festivals and spoilage of perishable goods.
* **Core Solution:** A mobile-first web app where shopkeepers upload weekly sales (CSV or manual form) and receive **plain-language restock alerts** and **perishable risk flags** powered by a 7-day/14-day ML demand forecasting engine.
* **Target Accuracy:** `< 15%` sMAPE/MAPE on test retail datasets.

---

## 2. System Architecture & Tech Stack
The system follows a **Level-1 DFD** modular microservices architecture separating web logic from ML inference:

* **Frontend (`client/`):** React.js + Tailwind CSS (mobile-first, 3-screen shopkeeper flow).
* **Web Backend (`server/`):** Node.js + Express.js + MongoDB (Mongoose) for auth, CSV ingestion/cleaning, inventory logs, and alert generation.
* **ML Microservice (`ml-service/`):** Python 3.10+ + FastAPI + Pydantic + Scikit-learn + XGBoost + LightGBM + Prophet + Statsmodels (ARIMA) + Pandas.
* **External APIs:**
  * **OpenWeatherMap API:** 7-day rainfall (`rainfall_mm`) and temperature (`temp_c`) forecasts.
  * **Indian Holiday/Festival API (or curated static JSON):** Regional festivals (Diwali, Holi, Eid, Raksha Bandhan, etc.) to compute `days_to_next_festival` and `is_festival_week`.

### Recommended Monorepo Structure
```text
kirana-ai/
├── context.md
├── client/                  # React + Tailwind CSS mobile web app
│   ├── src/
│   │   ├── pages/           # UploadScreen, ForecastDashboard, RestockAlerts
│   │   ├── components/      # AlertCard, CsvUploader, WeatherBadge
│   │   └── services/        # Axios API client to Node.js backend
├── server/                  # Node.js + Express + MongoDB
│   ├── models/              # User, Product, SalesRecord, ForecastLog
│   ├── routes/              # /api/sales, /api/inventory, /api/forecasts
│   ├── controllers/         # CSV parser, alert rule engine
│   └── services/            # HTTP client calling FastAPI ML service
└── ml-service/              # Python FastAPI + ML Research
    ├── data/                # Raw Kaggle CSVs, processed datasets, festival JSON
    ├── notebooks/           # EDA & Model Benchmarking (ARIMA vs Prophet vs XGBoost)
    ├── models/              # Saved model artifacts (.json / .pkl)
    ├── app/
    │   ├── main.py          # FastAPI entrypoint (/health, /predict, /benchmark)
    │   ├── schemas.py       # Pydantic request/response models
    │   ├── features.py      # Lag features, rolling averages, weather/festival merge
    │   └── inference.py     # Model loading, prediction, cold-start fallback
    └── requirements.txt
```

---

## 3. Data Schemas & API Contracts

### Expected CSV Upload Format (Shopkeeper Input)
```csv
date,item_id,item_name,category,units_sold,current_stock,is_perishable
2026-11-01,ITM01,Milk Packet 500ml,Dairy,42,15,true
2026-11-01,ITM02,Masala Tea 250g,Beverages,18,25,false
```

### FastAPI Prediction Contract (`POST /predict`)
**Request JSON (from Node.js to FastAPI):**
```json
{
  "store_id": "store_001",
  "location": "Bhopal, IN",
  "horizon_days": 7,
  "items": [
    {
      "item_id": "ITM01",
      "category": "Dairy",
      "current_stock": 15,
      "is_perishable": true,
      "history": [
        { "date": "2026-11-01", "units_sold": 42 },
        { "date": "2026-11-02", "units_sold": 38 }
      ]
    }
  ]
}
```

**Response JSON (from FastAPI to Node.js):**
```json
{
  "store_id": "store_001",
  "generated_at": "2026-11-08T10:00:00Z",
  "weather_summary": "Heavy rain expected in 3 days",
  "upcoming_festival": "Diwali in 10 days",
  "predictions": [
    {
      "item_id": "ITM01",
      "predicted_7d_demand": 295,
      "daily_forecast": [40, 42, 45, 48, 40, 38, 42],
      "model_used": "xgboost_v1",
      "cold_start_fallback": false
    }
  ]
}
```

---

## 4. Phase-by-Phase Implementation Plan

### Phase 1 (Weeks 1–2): Research, Data Ingestion & Feature Engineering
**Goal:** Build a clean, reproducible data pipeline and feature engineering module.
* **Tasks:**
  1. Download and explore open-source retail dataset (e.g., Kaggle Store Sales / Rossmann) in `ml-service/notebooks/01_eda.ipynb`.
  2. Implement data cleaning in `ml-service/app/features.py`:
     * Standardize dates, remove duplicates, and fill missing dates with `0` units sold (handling shop-closed days).
  3. Integrate OpenWeatherMap API (or historical weather dataset for training) and an Indian festival calendar JSON.
  4. Engineer time-series tabular features for tree models:
     * `lag_1` (yesterday's sales)
     * `lag_7` (same day last week)
     * `lag_14` (two weeks ago)
     * `rolling_avg_7` and `rolling_std_7` (7-day rolling mean/std, shifted by 1 to prevent data leakage)
     * Calendar features: `day_of_week`, `is_weekend`, `month`, `days_to_next_festival`, `is_festival_week`
     * Weather features: `rainfall_mm`, `temp_c`, `is_heavy_rain`

### Phase 2 (Weeks 3–4): Model Benchmarking & FastAPI Microservice
**Goal:** Benchmark classical vs. tree models scientifically and expose the winner via FastAPI.
* **Tasks:**
  1. **Strict Chronological Split:** Never use random `train_test_split`. Split strictly by date (e.g., first 80% of dates for training, last 20% for testing) or use walk-forward validation.
  2. **Benchmark 4 Models** in `ml-service/notebooks/02_benchmark.ipynb`:
     * *Baselines:* **ARIMA** (sales only) and **Prophet** (sales + Indian holidays).
     * *Primary:* **XGBoost** and **LightGBM** (all engineered lag, weather, and festival features).
  3. **Evaluation Metrics:**
     * Compute **RMSE** (penalizes large stockout errors).
     * Compute **sMAPE** (Symmetric MAPE) and **WAPE** to safely handle `0`-sales days without division-by-zero errors.
  4. **Cold-Start Fallback:** If an item has `< 14` days of sales history, fall back to a pre-trained category-level baseline adjusted by weather/festival multipliers.
  5. **FastAPI Service (`ml-service/app/main.py`):**
     * Build `POST /predict` with strict Pydantic validation.
     * Load the best serialized model artifact on startup.
     * Ensure auto-generated Swagger docs (`/docs`) work cleanly.

### Phase 3 (Weeks 5–6): Full-Stack Web App & Alert Engine
**Goal:** Build the Node.js/MongoDB backend and mobile-first React dashboard.
* **Tasks:**
  1. **Node.js + MongoDB (`server/`):**
     * Create Mongoose schemas for `User`, `SalesRecord`, and `ForecastLog`.
     * Build CSV upload endpoint (`POST /api/sales/upload`) using `multer` + `csv-parser`.
     * Build `POST /api/forecasts/generate` that aggregates recent sales from MongoDB, calls FastAPI `POST /predict`, and applies the **Alert Rule Engine**:
       * **RED (Restock Now):** `predicted_7d_demand > current_stock` $\rightarrow$ recommend order quantity `ceil(predicted_7d_demand - current_stock)`.
       * **YELLOW (Perishable Risk / Watch):** `is_perishable == true` AND `current_stock > predicted_7d_demand * 1.2` $\rightarrow$ flag for early discount.
       * **GREEN (Optimal):** Stock matches forecasted demand.
  2. **React + Tailwind UI (`client/`):**
     * Keep UI minimal, high-contrast, and mobile-responsive.
     * **Screen 1 (Upload/Log):** Drag-and-drop CSV uploader + quick daily entry form.
     * **Screen 2 (Forecast Dashboard):** 7-day demand cards with weather/festival context tags.
     * **Screen 3 (Restock Alert List):** Prioritized Red/Yellow/Green wholesaler shopping list.

### Phase 4 (Weeks 7–8): Validation, Local Shop Testing & Demo Polish
**Goal:** Validate with real-world sample data and prepare for T&P faculty demo.
* **Tasks:**
  1. Convert 2-week sample sales logs from 1–2 local *kirana* shops into the expected CSV format and run end-to-end tests.
  2. Verify edge cases: missing dates, 0-sales days, cold-start items, and offline/API timeout fallbacks for OpenWeatherMap.
  3. Add sample demo CSVs in `ml-service/data/demo_kirana.csv` for one-click live presentation demos.
  4. Document final benchmark table (RMSE & sMAPE results) in `README.md`.

---

## 5. Coding Guidelines & Guardrails for Copilot
* **No Data Leakage:** When generating rolling averages or lag features in Pandas, always `.shift(1)` before `.rolling()` so the current day's target is never leaked into features.
* **Safe Math:** Never compute raw MAPE without handling `actual == 0`. Always prefer `sMAPE` (with `epsilon = 1e-8` when both actual and predicted are `0`) and `RMSE`.
* **Separation of Concerns:** Keep all ML/Pandas logic strictly inside `ml-service/` (Python) and all web/auth/DB logic inside `server/` (Node.js).
* **UI Simplicity:** Avoid cluttering the React frontend with complex statistical charts. Prioritize clear, actionable restock cards and traffic-light badges (Red/Yellow/Green).