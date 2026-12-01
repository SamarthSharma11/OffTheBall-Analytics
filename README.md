# OffTheBall Analytics

**Premier League Intelligence Platform** — Unifying Transfer Value Prediction, Match Outcome Prediction, and Player Scouting/Similarity into one full-stack ML system.

## Architecture

```
Kaggle / FBref / FPL / football-data.co.uk / Transfermarkt
                         │
                         ▼
                 etl/build_database.py
                         │
                         ▼
          SQLite (local) / Supabase Postgres
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
    Value Model     Match Model    Scouting Model
   (XGBoost Reg)   (XGBoost Clf)  (K-Means + Cosine)
          └──────────────┼──────────────┘
                         ▼
               FastAPI REST API (/api/v1)
                         │
                         ▼
           React + TypeScript + Vite Dashboard
```

## Quick Start

### 1. Backend & ML Pipeline
```bash
pip install -r requirements.txt

# Fetch missing online Premier League match, player, and fixture data
python etl/fetch_online_data.py

# Build and populate the unified database
python etl/build_database.py

# Train and evaluate all three ML pipelines
python models/train_value_model.py
python models/train_match_model.py
python models/train_scouting_model.py

# Start FastAPI server (OpenAPI docs at http://localhost:8000/docs)
uvicorn api.main:app --reload --port 8000
```

### 2. Frontend Dashboard
```bash
cd frontend
npm install
npm run dev
```

### 3. Tests & Linting
```bash
pytest -v
ruff check etl models api tests
cd frontend && npm run typecheck && npm run build
```

## API Endpoints (`/api/v1`)
- `GET /health` — Service and loaded ML artifacts check
- `GET /overview` — Dashboard KPIs, top value movers, spotlight breakout player, upcoming fixtures
- `GET /players` & `GET /players/{id}` — Searchable player directory and full historical profile
- `GET /predict/value?player_id=` — XGBoost predicted market value vs. Transfermarkt valuation + drivers
- `GET /predict/match?home=&away=` — Win/draw/loss probabilities + rolling 5-match team context
- `GET /matches` & `GET /matches/{id}` — Historical results, upcoming fixtures, and key rosters
- `GET /scout/similar?player_id=` & `GET /scout/clusters` — Cosine similarity lookalikes & K-Means PCA map
- `GET /models/runs` — Logged training metrics across baseline and production models
