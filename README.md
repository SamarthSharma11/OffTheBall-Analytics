# OffTheBall Analytics

**Premier League Intelligence Platform** — A full-stack machine learning system unifying **Transfer Value Prediction**, **Match Outcome Forecasting**, and **Player Scouting & Similarity Search** into a single REST API and interactive dashboard.

- **Live Dashboard:** https://off-the-ball-analytics.vercel.app/
- **Live API & Swagger Docs:** https://offtheball-analytics.onrender.com/docs
- **API Health Check:** https://offtheball-analytics.onrender.com/api/v1/health

---

## Key Features

### 1. Transfer Value Predictor (Module A)
- Estimates a Premier League player's market value in EUR from age, minutes played, goals, assists, xG, xA, shots, passes, tackles, interceptions, per-90 rates, and position.
- Compares **XGBoost Regressor** (`R²(log) = 0.6568`, `RMSE = €15.05m`) against a **Ridge Linear Regression** baseline (`R²(log) = 0.5290`, `RMSE = €16.77m`) across `2,250` player-seasons.
- Surfaces the valuation gap (`delta_pct`) against reported Transfermarkt market values alongside key feature drivers.

### 2. Match Outcome Predictor (Module B)
- Forecasts **Home Win / Draw / Away Win** probabilities for both upcoming Premier League fixtures and ad-hoc custom matchups (`Home vs. Away`).
- Trained on a strict **chronological train/test split** (`2,226` training matches / `869` held-out matches across 2024–27) using rolling 5-match form (goals, shots, possession, points) and pre-match Elo ratings — zero future data leakage.
- Compares **XGBoost Classifier** (`50.17%` accuracy, `F1 macro = 0.3761`) against **Random Forest** (`49.83%`) and majority-class baseline (`41.43%`).

### 3. Player Scouting & Similarity Engine (Module C)
- Groups `1,164` Premier League players into **5 tactical style clusters** (`Ball-Winning Midfielder`, `Clinical Finisher`, `Shot Stopper`, `Box-to-Box Engine`, `Advanced Playmaker`) using **K-Means** (`silhouette = 0.2591`) on standardized per-90 feature vectors.
- Interactive **2D PCA Style Map** where hovering previews player profiles and clicking navigates directly to full player reports.
- Precomputes **Cosine Similarity** lookalikes (`player_similarity`) with per-90 SVG radar charts on every player profile.

### 4. Unified Dashboard & Model Registry
- **Overview (`/dashboard`):** Live KPIs, Predicted vs. Market valuation bar chart, spotlight breakout player, upcoming fixtures with win/draw/loss bars, and recently viewed items.
- **Cross-Module Navigation:** Click seamlessly from a fixture's roster → player detail → similar players → style cluster detail.
- **Model Registry (`/models`):** Displays baseline vs. production evaluation metrics logged in Supabase `model_runs`.

---

## Architecture & Tech Stack

```
Kaggle / FBref / FPL / football-data.co.uk / Transfermarkt
                         │
                         ▼
                 etl/build_database.py
                         │
                         ▼
         Supabase PostgreSQL (SQLAlchemy + RLS)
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

| Layer | Technology |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, React Router, Lucide Icons |
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy |
| **Database** | Supabase PostgreSQL (with SQLite local fallback) |
| **ML Pipeline** | scikit-learn, XGBoost, pandas, numpy, joblib |
| **CI & Hosting** | GitHub Actions (`ruff`, `pytest`, `tsc`, `vite build`), Render (API), Vercel (Frontend) |

---

## API Endpoints (`/api/v1`)
- `GET /health` — Service and loaded ML artifacts check
- `GET /overview` — Dashboard KPIs, top value movers, spotlight breakout player, upcoming fixtures
- `GET /players` & `GET /players/{id}` — Searchable player directory and full historical profile
- `GET /predict/value?player_id=` — XGBoost predicted market value vs. Transfermarkt valuation + drivers
- `GET /predict/match?home=&away=` — Win/draw/loss probabilities + rolling 5-match team context
- `GET /matches` & `GET /matches/{id}` — Historical results, upcoming fixtures, and key rosters
- `GET /scout/similar?player_id=` & `GET /scout/clusters` — Cosine similarity lookalikes & K-Means PCA map
- `GET /models/runs` — Logged training metrics across baseline and production models

---

## Local Setup

### 1. Backend & ML Pipeline
```bash
pip install -r requirements.txt

# Optional: configure Supabase in .env (defaults to local data/offtheball.db if omitted)
cp .env.example .env

# Fetch online Premier League match, player, and fixture data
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
