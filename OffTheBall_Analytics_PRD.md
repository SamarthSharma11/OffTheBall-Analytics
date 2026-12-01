# Product Requirements Document: OffTheBall Analytics

**Premier League Intelligence Platform**

| | |
|---|---|
| **Author** | Samarth Sharma |
| **Status** | Draft |
| **Version** | 1.0 |
| **Last Updated** | September 2026 |

---

## 1. Overview

OffTheBall Analytics is a full-stack analytics platform for the Premier League that unifies three machine learning capabilities — transfer value prediction, match outcome prediction, and player scouting/similarity search — into a single product with a shared data pipeline, a REST API, and a live dashboard.

The project is built entirely on free, open data sources and free-tier infrastructure, with no paid APIs or hosting required.

## 2. Problem Statement

Most portfolio sports-analytics projects are single-purpose scripts: a notebook that trains one model on one dataset and stops. They don't demonstrate data engineering, API design, or product thinking — the things that separate a "project" from a "system."

OffTheBall Analytics exists to solve that gap: one coherent platform, three real ML use cases, backed by a real data pipeline and a real API layer, deployable and demoable with a single link.

## 3. Goals

### 3.1 Primary Goals
- Build a single platform that answers three distinct football analytics questions through one shared interface
- Demonstrate end-to-end engineering: data ingestion → storage → modeling → API → frontend → deployment
- Produce a project substantial enough to anchor a resume and carry a full technical interview conversation

### 3.2 Non-Goals
- Real-time / live match data (data refreshes are batch, not streaming)
- Betting or odds-related predictions
- Coverage beyond the Premier League (other leagues are out of scope for v1)

## 4. Target User

- **Primary:** Recruiters and interviewers evaluating the project as a portfolio piece
- **Secondary:** The author, using it as a genuine tool to explore player/match data
- **Tertiary:** Any football fan who wants to explore player comparisons or predicted outcomes

## 5. Features

### 5.1 Module A — Transfer Value Predictor
**Description:** Predicts a player's estimated market value from performance statistics.

**Inputs:** Goals, assists, minutes played, age, position, and derived per-90 metrics.

**Functional requirements:**
- FR-A1: User can search for any player in the dataset and view their predicted transfer value
- FR-A2: System displays predicted value alongside actual/reported market value with a computed delta
- FR-A3: Model is trained using at least two algorithms (e.g., Linear Regression baseline, XGBoost Regressor) with a documented comparison of performance
- FR-A4: Evaluation reported via RMSE and R²

### 5.2 Module B — Match Outcome Predictor
**Description:** Predicts win / draw / loss for an upcoming or historical fixture.

**Inputs:** Rolling averages for goals scored/conceded, shots, possession, home advantage, recent form (last 5 matches).

**Functional requirements:**
- FR-B1: User can select two teams and a venue (home/away) and receive a win/draw/loss probability
- FR-B2: Model trained on a chronological train/test split (not random) to avoid data leakage across seasons
- FR-B3: Backtested against a held-out season with accuracy/F1 reported in the UI or docs
- FR-B4: At least two model types compared (e.g., Random Forest vs. XGBoost Classifier)

### 5.3 Module C — Player Scouting & Similarity Engine
**Description:** Finds statistically similar players to a given player and groups players into playing-style clusters.

**Inputs:** Per-90 goals, assists, passing, shots, dribbles, defensive actions.

**Functional requirements:**
- FR-C1: User can search a player and view a ranked list of the most statistically similar players
- FR-C2: System groups all players into style clusters (via K-Means) with human-readable cluster labels
- FR-C3: Similarity results and cluster assignment are visualized (e.g., scatter plot / radar chart)

### 5.4 Unified Dashboard
- FR-D1: Single navigation shell across all three modules
- FR-D2: A player search surfaces scouting profile, similar players, and predicted transfer value together in one view
- FR-D3: A fixture search surfaces the match outcome prediction alongside both teams' key player stats

## 6. Data Sources (All Free)

| Source | Used For | Access Method |
|---|---|---|
| Kaggle Premier League datasets | Historical player stats & match results | Direct download |
| FBref.com | Advanced per-player stats (xG, progressive passes, defensive actions) | Scraping (`pandas.read_html` / BeautifulSoup) |
| Understat.com | xG / xA data | Scraping |
| Transfermarkt | Actual market values (ground truth for Module A) | Scraping via open-source scraper |

Data is collected once into a local pipeline rather than queried live, avoiding dependency on rate-limited or paid APIs at runtime.

## 7. Technical Architecture

**Data layer:**
- ETL script normalizes scraped/downloaded data into a shared schema: `players`, `matches`, `player_season_stats`, `transfers`
- Storage: SQLite (or Supabase free-tier Postgres for a hosted option)

**Backend:**
- Python, FastAPI
- Endpoints: `/predict/value`, `/predict/match`, `/scout/similar`, `/players/{id}`, `/matches/{id}`

**ML layer:**
- pandas, scikit-learn, XGBoost
- Model artifacts serialized (e.g., `joblib`) and loaded by the API at startup

**Frontend:**
- Streamlit (fastest path to a working dashboard) or React (stronger full-stack signal)

**Deployment (all free):**
- Streamlit Community Cloud or Hugging Face Spaces for the app
- GitHub for source control and CI (GitHub Actions for automated tests)

## 8. Non-Functional Requirements

- NFR-1: Entire stack must run on free tiers with no credit card requirement
- NFR-2: API responses for prediction endpoints should return within 2 seconds on free-tier compute
- NFR-3: Codebase must include automated tests for data pipeline and model inference, run via CI
- NFR-4: README must include architecture diagram, setup instructions, and a live demo link

## 9. Success Metrics

| Metric | Target |
|---|---|
| Match outcome model accuracy | Reported and documented (target: meaningfully above baseline majority-class accuracy) |
| Transfer value model RMSE | Reported and documented, compared across model types |
| Player similarity relevance | Qualitatively validated against 5–10 known player comps |
| Project completeness | All three modules accessible from one deployed dashboard |
| Portfolio outcome | Project referenced and defensible in technical interviews |

## 10. Milestones

| Phase | Scope |
|---|---|
| Phase 1 | Data pipeline: scraping, cleaning, schema, storage |
| Phase 2 | Module A — Transfer value model + endpoint |
| Phase 3 | Module B — Match outcome model + endpoint |
| Phase 4 | Module C — Scouting/clustering model + endpoint |
| Phase 5 | Unified dashboard integrating all three modules |
| Phase 6 | Testing, CI, deployment, documentation, demo link |

## 11. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Scraped sources change their HTML structure | Keep scraping scripts isolated and versioned; cache raw scraped data locally so pipeline doesn't break on re-runs |
| Free hosting cold-starts / sleeps | Acceptable for a portfolio demo; document the tradeoff in the README |
| Data leakage in match prediction model | Enforce chronological (not random) train/test splits |
| Scope creep beyond a buildable timeline | Treat the 6 phases above as the fixed v1 scope; anything beyond is a "future work" note, not a blocker |

## 12. Future Work (Out of Scope for v1)
- Multi-league support
- Live/in-season data refresh automation
- Player injury risk modeling
- Fan-facing mobile view
