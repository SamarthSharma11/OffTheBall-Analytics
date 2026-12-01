# Technical Requirements Document: OffTheBall Analytics

| | |
|---|---|
| **Author** | Samarth Sharma |
| **Status** | Draft |
| **Version** | 1.0 |
| **Last Updated** | September 2026 |
| **Related Doc** | OffTheBall Analytics — PRD v1.0 |

---

## 1. Purpose

This document translates the OffTheBall Analytics PRD into concrete technical decisions: architecture, data schema, API contracts, ML pipeline design, infrastructure, and testing strategy. It's the reference for actually building the system — including if you hand it to an agentic IDE (e.g., Antigravity) as a build brief.

## 2. System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Data Sources                          │
│   Kaggle (bulk CSV)   FBref (scrape)   Understat (scrape)    │
│                   Transfermarkt (scrape)                     │
└───────────────────────────┬───────────────────────────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │   ETL Pipeline   │
                    │  (Python scripts)│
                    └────────┬─────────┘
                             ▼
                    ┌─────────────────┐
                    │ Supabase Postgres│
                    │   (raw + clean)   │
                    └────────┬─────────┘
                             ▼
          ┌──────────────────┼──────────────────┐
          ▼                  ▼                  ▼
   ┌─────────────┐   ┌──────────────┐   ┌───────────────┐
   │ Value Model  │   │ Match Model  │   │ Scouting Model│
   │ (regression) │   │ (classifier) │   │ (clustering)  │
   └──────┬───────┘   └──────┬───────┘   └───────┬───────┘
          └──────────────────┼───────────────────┘
                             ▼
                    ┌─────────────────┐
                    │   FastAPI (REST) │
                    └────────┬─────────┘
                             ▼
                    ┌─────────────────┐
                    │  React Dashboard │
                    │   (calls API)    │
                    └─────────────────┘
```

**Design principle:** Data is scraped/collected once into storage; models are trained offline and serialized; the API only ever serves inference against pre-trained artifacts and pre-loaded data. Nothing in the request path depends on a live external API call, which keeps latency low and removes runtime dependency on rate-limited free sources.

## 3. Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Language | Python 3.11+ | Single language across pipeline, ML, and API |
| Data collection | `requests`, `BeautifulSoup4`, `pandas.read_html` | For FBref/Understat/Transfermarkt scraping |
| Data storage | Supabase (free-tier Postgres) | Hosted Postgres; real production-style database for the resume story |
| ORM | SQLAlchemy | Schema migrations via Alembic |
| ML | scikit-learn, XGBoost, pandas, numpy | Linear Regression + XGBoost Regressor (value); Random Forest + XGBoost Classifier (match outcome); K-Means (scouting) |
| Model serialization | `joblib` | Versioned model artifacts stored under `/models` |
| Backend API | FastAPI + Uvicorn | Auto-generated OpenAPI docs at `/docs`; standalone service, decoupled from frontend |
| Frontend | React + Vite | Calls the FastAPI service over REST |
| Testing | pytest (API/ML), Vitest or Jest (frontend) | Unit tests for ETL, model inference, and API endpoints |
| CI | GitHub Actions | Run pytest + lint on every push |
| Hosting | Vercel or Netlify free tier (React app), Render free tier (FastAPI service) | All free, no credit card |
| Version control | Git + GitHub | Public repo with README, architecture diagram, demo link |

## 4. Data Schema

### `players`
| Column | Type | Notes |
|---|---|---|
| player_id | INTEGER PK | |
| name | TEXT | |
| position | TEXT | GK / DEF / MID / FWD |
| club | TEXT | Current club |
| age | INTEGER | |
| nationality | TEXT | |

### `player_season_stats`
| Column | Type | Notes |
|---|---|---|
| stat_id | INTEGER PK | |
| player_id | INTEGER FK → players | |
| season | TEXT | e.g. "2023-24" |
| goals | INTEGER | |
| assists | INTEGER | |
| minutes_played | INTEGER | |
| xg | FLOAT | From Understat/FBref |
| xa | FLOAT | |
| shots | INTEGER | |
| passes_completed | INTEGER | |
| dribbles | INTEGER | |
| tackles | INTEGER | |
| interceptions | INTEGER | |

### `matches`
| Column | Type | Notes |
|---|---|---|
| match_id | INTEGER PK | |
| season | TEXT | |
| date | DATE | |
| home_team | TEXT | |
| away_team | TEXT | |
| home_goals | INTEGER | |
| away_goals | INTEGER | |
| home_shots | INTEGER | |
| away_shots | INTEGER | |
| home_possession | FLOAT | |
| away_possession | FLOAT | |
| result | TEXT | H / D / A |

### `transfers`
| Column | Type | Notes |
|---|---|---|
| transfer_id | INTEGER PK | |
| player_id | INTEGER FK → players | |
| season | TEXT | |
| market_value_eur | FLOAT | Ground truth from Transfermarkt |

## 5. API Specification

Base URL: `/api/v1`

### `GET /players/{player_id}`
Returns player profile + latest season stats.

### `GET /predict/value?player_id={id}`
**Response:**
```json
{
  "player_id": 123,
  "predicted_value_eur": 42000000,
  "actual_value_eur": 38000000,
  "delta_pct": 10.5,
  "model_used": "xgboost_regressor_v1"
}
```

### `GET /predict/match?home={team}&away={team}`
**Response:**
```json
{
  "home_team": "Arsenal",
  "away_team": "Chelsea",
  "prediction": {"home_win": 0.52, "draw": 0.27, "away_win": 0.21},
  "model_used": "xgboost_classifier_v1"
}
```

### `GET /scout/similar?player_id={id}&top_n=5`
**Response:**
```json
{
  "player_id": 123,
  "cluster_label": "Advanced Playmaker",
  "similar_players": [
    {"player_id": 456, "name": "...", "similarity_score": 0.94},
    {"player_id": 789, "name": "...", "similarity_score": 0.91}
  ]
}
```

### `GET /health`
Basic liveness check for deployment monitoring.

## 6. ML Pipeline Design

### 6.1 Transfer Value Predictor
- **Features:** goals, assists, minutes, age, position (one-hot), xG, xA, per-90 normalized stats
- **Target:** market_value_eur (log-transformed to handle skew)
- **Models:** Linear Regression (baseline) → XGBoost Regressor (primary)
- **Split:** Random 80/20, stratified by position
- **Metrics:** RMSE, R², MAE — logged per model for comparison

### 6.2 Match Outcome Predictor
- **Features:** rolling 5-match averages for goals scored/conceded, shots, possession; home/away flag
- **Target:** result (H/D/A)
- **Models:** Random Forest (baseline) → XGBoost Classifier (primary)
- **Split:** Chronological — train on seasons N-3 to N-1, test on season N (never random split, to prevent leakage across time)
- **Metrics:** Accuracy, F1 (macro), confusion matrix vs. majority-class baseline

### 6.3 Player Scouting / Similarity
- **Features:** per-90 normalized stat vector (goals, assists, passes, dribbles, defensive actions)
- **Similarity:** cosine similarity on standardized feature vectors
- **Clustering:** K-Means, k selected via silhouette score sweep (k=4 to k=10)
- **Cluster labeling:** manual/heuristic labeling based on cluster centroid stat profiles (e.g., high tackles+interceptions → "Ball-Winning Midfielder")

## 7. Repository Structure

```
offtheball-analytics/
├── data/
│   ├── raw/               # scraped/downloaded, untouched
│   └── processed/         # cleaned, schema-conformant
├── etl/
│   ├── scrape_fbref.py
│   ├── scrape_understat.py
│   ├── scrape_transfermarkt.py
│   └── build_database.py
├── models/
│   ├── train_value_model.py
│   ├── train_match_model.py
│   ├── train_scouting_model.py
│   └── artifacts/          # serialized .joblib files
├── api/
│   ├── main.py
│   ├── routers/
│   │   ├── players.py
│   │   ├── predict.py
│   │   └── scout.py
│   └── schemas.py
├── frontend/
│   ├── src/                 # React application (Vite)
│   └── package.json
├── tests/
│   ├── test_etl.py
│   ├── test_models.py
│   └── test_api.py
├── .github/workflows/ci.yml
├── requirements.txt
├── README.md
└── docker-compose.yml       # optional, for local full-stack spin-up
```

## 8. Non-Functional Requirements

| Category | Requirement |
|---|---|
| Performance | Prediction endpoints respond in <2s on free-tier compute |
| Reliability | ETL pipeline is idempotent — safe to re-run without duplicating data |
| Reproducibility | `requirements.txt` pinned; model training scripts are deterministic (fixed random seeds) |
| Cost | Zero-cost stack end to end; no credit card required at any step |
| Observability | `/health` endpoint; basic request logging in FastAPI |
| Security | No user-submitted data is stored; no auth required for v1 (read-only public data) |

## 9. Testing Strategy

- **Unit tests:** ETL transformation functions, feature engineering functions, model input/output shape
- **Integration tests:** API endpoints return expected schema and status codes against a test database fixture
- **Model validation tests:** assert trained model performance exceeds a defined baseline (e.g., match model beats majority-class accuracy) — fails CI if a retrain regresses performance
- **CI pipeline:** GitHub Actions runs lint (`ruff`/`flake8`) + `pytest` on every push to `main`

## 10. Deployment Plan

1. Push repo to GitHub with CI passing
2. Provision Supabase project and run schema migrations
3. Train models locally, commit serialized artifacts (or regenerate via a CI/CD training step if artifacts are too large for git)
4. Deploy the FastAPI service to Render free tier, connected to Supabase
5. Deploy the React app to Vercel or Netlify free tier, pointed at the deployed API
6. Document live demo link and setup instructions in README

## 11. Technical Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Frontend framework | React (+ Vite) | Stronger full-stack signal than Streamlit; consistent with a decoupled frontend/API architecture |
| Hosted DB | Supabase (free-tier Postgres) | Real hosted database — a genuine "production-style" talking point over local SQLite |
| API/frontend coupling | Separate FastAPI service | Frontend calls the API over REST rather than in-process — stronger architecture story, real API to discuss in interviews |
