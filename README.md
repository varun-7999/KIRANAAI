# KiranaAI

Mobile-first demand forecasting and smart inventory prototype for small Indian kirana stores.

## Services

- `client/` - React, Tailwind CSS, React Router, Axios, and Lucide icons
- `server/` - Express, MongoDB/Mongoose, CSV ingestion, alerts, auth, discounts, and email notifications
- `ml-service/` - FastAPI, Pandas, XGBoost, LightGBM, Prophet, ARIMA/Statsmodels, and Pydantic

## Prerequisites

- Node.js 18+
- Python 3.10+
- MongoDB 7+ or Docker Desktop
- Optional: OpenWeatherMap API key and SMTP credentials

## Setup

```bash
npm install
python -m venv .venv
.venv\Scripts\activate
pip install -r ml-service\requirements.txt
```

Copy `.env.example` files into service directories and configure secrets.
Before using retailer accounts, set `JWT_SECRET` in `server/.env` to a locally generated random value of at least 32 characters. For example, PowerShell can generate one with `[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))`.

After installing dependencies, run `npm run setup:local-secrets --workspace server` to generate missing JWT and VAPID keys directly into the ignored `server/.env`; the script does not print secret values. Customers receive only the VAPID public key from `/api/customers/push-config`. Run `npm run verify:smtp --workspace server` to verify Gmail login without sending mail; `npm run test:email --workspace server` sends one test message to the configured sender account.

## Run

```bash
npm run client
npm run server
uvicorn app.main:app --reload --app-dir ml-service
```

The frontend uses Vite, the Express API runs on port 5000, and the ML API runs on port 8000.

## Core workflow

1. Upload or enter sales data.
2. The backend retrieves item history and calls the ML service.
3. The ML service forecasts 1 -2 month .
4. The backend generates Red, Yellow, and Green restock alerts.
5. Regular customers receive opted-in email/push notifications when an item is discounted.
