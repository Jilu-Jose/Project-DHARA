# DHARA — Detection of Hydrological Anomalies and Rapid Assessment
Day-ahead probabilistic flash-flood early warning for the Beas basin above Pandoh Dam (Himachal Pradesh): 14 sub-basins, 2-day horizon, human-approved bilingual alerts, CAP export, hash-chained audit log.

```
backend/   FastAPI service (API v1, alert workflow, scheduler, audit)      docs/API_CONTRACT.md
frontend/  React web app (orange/green/white, top-bar hamburger menu)      docs/MODEL_BUNDLE.md
ml/        dataset download, preprocessing, training, evaluation, export
```
## Train your own models
```bash
cd ml && python -m venv .venv && .venv/bin/pip install -e ".[all]"
dhara-ml download --list            # then: dhara-ml download imerg era5_land hydrobasins ...
dhara-ml stage1 --run               # Stage 1 LSTM (GPU)
dhara-ml train --features data/processed/features.parquet --out ../models/current
```
The backend loads `models/current/{model_bundle.json,metrics.json}` (set `MODEL_DIR`); the Model performance page then fills with your results. See `ml/README.md`.

## Run the app
```bash
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt
# configure backend/.env (SECRET_KEY >= 32 chars, ADMIN_PASSWORD >= 12 chars, GEOJSON_PATH, MODEL_DIR)
.venv/bin/uvicorn app.main:app --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173
```
Or `cp .env.example .env && docker compose up --build` → http://localhost:8080.

## Production checklist
`SECRET_KEY` ≥ 32 chars; `ADMIN_PASSWORD` ≥ 12 chars; Postgres `DATABASE_URL`; HTTPS in front of nginx; configure dispatch channels; implement `ml/dhara_ml/live/fetch.py`; load real sub-basin geometry via `backend/scripts/load_subbasins.py`.
