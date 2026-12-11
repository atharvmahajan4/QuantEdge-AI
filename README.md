# QuantEdge AI — Financial Intelligence Platform

Independent cloud computing portfolio project. The hosted browser client communicates with a FastAPI backend. A 5,500-instrument synthetic dataset is explicitly labeled; it is not exchange data. Paper trading uses virtual funds and fixed synthetic reference quotes. The market provider adapter is disabled unless valid credentials and public display authorization are configured. Statistical research and logistic regression are evaluated only on synthetic history. Not investment advice.

## Run locally

Python 3.12 recommended. `cd backend`, `python -m pip install -r requirements.txt`, `python -m uvicorn main:app --port 8000`. Open http://localhost:8000. API documentation at `/docs`. Set `DATABASE_URL` to a PostgreSQL connection string for persistence; otherwise SQLite is used. Never commit credentials.

## Hosting

Render Python web service: `pip install -r backend/requirements.txt`, `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`. Use PostgreSQL for durable data. Free hosting can sleep, and free database retention is limited. The backend-served browser client is separate from the unverified Next.js frontend in the local distribution. No production or live exchange data claim is made.

## Public market dashboard
The root page embeds official TradingView widgets for Indian companies, indices, charts, stock screening, heatmap and economic calendar. Data availability and delays depend on the provider. These widgets do not supply a data API to QuantEdge. The custom synthetic engineering and paper-trading workspace is at `/lab`. No live-data ML or backtesting claim is made. See https://www.tradingview.com/widget/.

Public `/lab` now redirects to `/market-dashboard`; the synthetic engineering interface is opt-in at `/engineering-test` with ENABLE_SYNTHETIC_LAB=true. Its API remains for engineering tests, not genuine exchange data.

The native public screener now uses eight real NSE instrument identifiers and supports search, sector and quote sorting. `/market/universe` normalizes authorized Upstox quotes, returning null when unavailable. No public feed credential is bundled. `/lab` restores all clearly labeled simulation functionality. TradingView embeds are supplementary, not a custom quote engine.

## Independent historical analysis
Upload an authorized daily OHLCV CSV via the historical research module. FastAPI validates data, calculates technical indicators, risk and transaction-cost-aware moving-average backtests. Source is user declared, not independently verified. No data is persisted by this endpoint. Tests use artificial fixtures solely to validate calculations. The public real-time feed remains unconfigured.

## Product navigation update
Separate overview, company directory, research, strategy and help views; persistent shared light/dark preference. Expanded curated NSE reference list includes brand aliases; quote coverage is limited to mapped authorized provider instruments. Startup/brand discovery does not assert current listing status. Public `/lab` redirects to strategy; synthetic developer test UI remains opt-in via `/engineering-test`. No fake prices are inserted.
