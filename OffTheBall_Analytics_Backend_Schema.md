# Backend Schema Document: OffTheBall Analytics

| | |
|---|---|
| **Author** | Samarth Sharma |
| **Status** | Draft |
| **Version** | 1.0 |
| **Last Updated** | September 2026 |
| **Database** | Supabase (Postgres) |
| **Related Docs** | OffTheBall Analytics — PRD v1.0, TRD v1.0 |

---

## 1. Purpose

This document defines the full backend database schema for OffTheBall Analytics: table definitions, column types, constraints, relationships, indexes, and migration approach. It's the single source of truth for the Supabase Postgres schema referenced in the TRD.

## 2. Entity-Relationship Overview

```
┌──────────────┐        ┌───────────────────────┐
│   players     │───1:N──│ player_season_stats   │
└──────┬───────┘        └───────────────────────┘
       │
       │ 1:N
       ▼
┌──────────────┐
│  transfers    │
└──────────────┘

┌──────────────┐        ┌───────────────────────┐
│    teams      │───1:N──│       matches         │
└──────────────┘        │ (home_team_id,         │
                         │  away_team_id both FK) │
                         └───────────────────────┘

┌───────────────────────┐
│  player_similarity      │  (derived / precomputed)
└───────────────────────┘

┌───────────────────────┐
│  player_clusters        │  (derived / precomputed)
└───────────────────────┘

┌───────────────────────┐
│  model_runs              │  (ML metadata / experiment log)
└───────────────────────┘
```

## 3. Naming Conventions

- Table names: plural, `snake_case` (e.g., `player_season_stats`)
- Primary keys: `id` (UUID, Supabase default) unless otherwise noted
- Foreign keys: `<singular_table>_id` (e.g., `player_id`)
- Timestamps: every table includes `created_at`, `updated_at` (Postgres `timestamptz`, default `now()`)
- Enum-like fields use Postgres `CHECK` constraints rather than native enums, for easier future value additions

## 4. Table Definitions

### 4.1 `teams`
Reference table for Premier League clubs.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| name | text | NOT NULL, UNIQUE | e.g. "Arsenal" |
| short_name | text | | e.g. "ARS" |
| founded_year | integer | | |
| created_at | timestamptz | NOT NULL, default `now()` | |
| updated_at | timestamptz | NOT NULL, default `now()` | |

### 4.2 `players`
Master player reference table.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| full_name | text | NOT NULL | |
| position | text | NOT NULL, CHECK IN ('GK','DEF','MID','FWD') | |
| current_team_id | uuid | FK → teams(id), nullable | |
| date_of_birth | date | nullable | |
| nationality | text | nullable | |
| source_ref | text | nullable | External ID from FBref/Transfermarkt for traceability during ETL re-runs |
| created_at | timestamptz | NOT NULL, default `now()` | |
| updated_at | timestamptz | NOT NULL, default `now()` | |

**Indexes:** `idx_players_full_name` on `full_name` (for search); `idx_players_current_team_id` on `current_team_id`

### 4.3 `player_season_stats`
Per-player, per-season performance statistics. One row per player per season.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| player_id | uuid | FK → players(id), NOT NULL | |
| season | text | NOT NULL | e.g. "2023-24" |
| team_id | uuid | FK → teams(id), nullable | Team played for that season |
| minutes_played | integer | NOT NULL, default 0 | |
| goals | integer | NOT NULL, default 0 | |
| assists | integer | NOT NULL, default 0 | |
| xg | numeric(6,3) | nullable | Expected goals |
| xa | numeric(6,3) | nullable | Expected assists |
| shots | integer | nullable | |
| passes_completed | integer | nullable | |
| pass_accuracy_pct | numeric(5,2) | nullable | |
| dribbles_completed | integer | nullable | |
| tackles | integer | nullable | |
| interceptions | integer | nullable | |
| created_at | timestamptz | NOT NULL, default `now()` | |
| updated_at | timestamptz | NOT NULL, default `now()` | |

**Constraints:** `UNIQUE (player_id, season)` — one stat row per player per season
**Indexes:** `idx_pss_player_season` on `(player_id, season)`; `idx_pss_season` on `season`

### 4.4 `transfers`
Market value ground-truth data, sourced from Transfermarkt.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| player_id | uuid | FK → players(id), NOT NULL | |
| season | text | NOT NULL | |
| market_value_eur | numeric(12,2) | NOT NULL | |
| valuation_date | date | nullable | Date the valuation was recorded |
| created_at | timestamptz | NOT NULL, default `now()` | |
| updated_at | timestamptz | NOT NULL, default `now()` | |

**Constraints:** `UNIQUE (player_id, season)`
**Indexes:** `idx_transfers_player_season` on `(player_id, season)`

### 4.5 `matches`
Historical and upcoming fixture data.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| season | text | NOT NULL | |
| match_date | date | NOT NULL | |
| home_team_id | uuid | FK → teams(id), NOT NULL | |
| away_team_id | uuid | FK → teams(id), NOT NULL | |
| home_goals | integer | nullable | Null if match not yet played |
| away_goals | integer | nullable | |
| home_shots | integer | nullable | |
| away_shots | integer | nullable | |
| home_possession_pct | numeric(5,2) | nullable | |
| away_possession_pct | numeric(5,2) | nullable | |
| result | text | CHECK IN ('H','D','A'), nullable | Null until match is played |
| created_at | timestamptz | NOT NULL, default `now()` | |
| updated_at | timestamptz | NOT NULL, default `now()` | |

**Constraints:** `CHECK (home_team_id <> away_team_id)`
**Indexes:** `idx_matches_season` on `season`; `idx_matches_teams` on `(home_team_id, away_team_id)`; `idx_matches_date` on `match_date`

### 4.6 `player_clusters`
Precomputed K-Means cluster assignment per player (regenerated on each model retrain).

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| player_id | uuid | FK → players(id), NOT NULL | |
| model_run_id | uuid | FK → model_runs(id), NOT NULL | Links to the training run that produced this assignment |
| cluster_id | integer | NOT NULL | Raw K-Means cluster index |
| cluster_label | text | nullable | Human-readable label, e.g. "Advanced Playmaker" |
| created_at | timestamptz | NOT NULL, default `now()` | |

**Constraints:** `UNIQUE (player_id, model_run_id)`
**Indexes:** `idx_player_clusters_player_id` on `player_id`

### 4.7 `player_similarity`
Precomputed top-N similarity results per player (regenerated on each model retrain), so the API can serve `/scout/similar` without runtime computation.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| player_id | uuid | FK → players(id), NOT NULL | |
| similar_player_id | uuid | FK → players(id), NOT NULL | |
| similarity_score | numeric(5,4) | NOT NULL | Cosine similarity, 0–1 |
| model_run_id | uuid | FK → model_runs(id), NOT NULL | |
| rank | integer | NOT NULL | 1 = most similar |
| created_at | timestamptz | NOT NULL, default `now()` | |

**Constraints:** `CHECK (player_id <> similar_player_id)`; `UNIQUE (player_id, similar_player_id, model_run_id)`
**Indexes:** `idx_player_similarity_player_id` on `(player_id, rank)`

### 4.8 `model_runs`
Metadata/experiment log for every model training run — supports versioning and the RMSE/accuracy reporting called for in the PRD.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | uuid | PK, default `gen_random_uuid()` | |
| model_type | text | NOT NULL, CHECK IN ('value_regressor','match_classifier','scouting_cluster') | |
| algorithm | text | NOT NULL | e.g. "xgboost_regressor", "random_forest" |
| trained_at | timestamptz | NOT NULL, default `now()` | |
| metrics | jsonb | NOT NULL | e.g. `{"rmse": 4.2, "r2": 0.81}` |
| artifact_path | text | NOT NULL | Path/URI to serialized `.joblib` file |
| is_active | boolean | NOT NULL, default false | Marks the model currently served by the API |
| created_at | timestamptz | NOT NULL, default `now()` | |

**Indexes:** `idx_model_runs_type_active` on `(model_type, is_active)`

## 5. Relationships Summary

| Relationship | Type | Notes |
|---|---|---|
| `players` → `player_season_stats` | 1:N | A player has many season-stat rows |
| `players` → `transfers` | 1:N | A player has many season valuations |
| `teams` → `players` | 1:N | A team has many current players |
| `teams` → `matches` (home) | 1:N | |
| `teams` → `matches` (away) | 1:N | |
| `players` → `player_clusters` | 1:N | One row per model run |
| `players` → `player_similarity` | 1:N (both sides) | Self-referencing via `similar_player_id` |
| `model_runs` → `player_clusters` / `player_similarity` | 1:N | Every derived row traces back to the run that produced it |

## 6. Row-Level Security (Supabase)

Since all data is public, non-user-generated football statistics (per PRD NFR-3: no auth required for v1), RLS policy is simple:

```sql
-- Enable RLS on all tables
alter table players enable row level security;
alter table player_season_stats enable row level security;
alter table transfers enable row level security;
alter table matches enable row level security;
alter table teams enable row level security;
alter table player_clusters enable row level security;
alter table player_similarity enable row level security;
alter table model_runs enable row level security;

-- Public read-only access
create policy "Public read access" on players for select using (true);
create policy "Public read access" on player_season_stats for select using (true);
create policy "Public read access" on transfers for select using (true);
create policy "Public read access" on matches for select using (true);
create policy "Public read access" on teams for select using (true);
create policy "Public read access" on player_clusters for select using (true);
create policy "Public read access" on player_similarity for select using (true);
create policy "Public read access" on model_runs for select using (true);

-- Writes restricted to the service role (used only by the ETL/training pipeline)
-- No insert/update/delete policies for the anon/authenticated roles
```

## 7. Migration Strategy

- Migrations managed via **Alembic**, generated from SQLAlchemy models that mirror this schema
- Each migration is a single additive change where possible (avoid destructive migrations once seeded)
- Migration naming: `YYYYMMDD_HHMM_<description>.py`
- `model_runs` and its derived tables (`player_clusters`, `player_similarity`) are treated as regenerable — safe to truncate and repopulate on each retrain without a migration

## 8. Example Queries

**Get a player's latest season stats + current value prediction inputs:**
```sql
select p.full_name, pss.*
from players p
join player_season_stats pss on pss.player_id = p.id
where p.id = :player_id
order by pss.season desc
limit 1;
```

**Get top 5 similar players for the active model run:**
```sql
select ps.similar_player_id, p.full_name, ps.similarity_score
from player_similarity ps
join players p on p.id = ps.similar_player_id
join model_runs mr on mr.id = ps.model_run_id
where ps.player_id = :player_id
  and mr.is_active = true
order by ps.rank
limit 5;
```

**Get chronological match history for model training:**
```sql
select *
from matches
where season = :season
  and result is not null
order by match_date asc;
```

## 9. Resolved Decisions

- **Mid-season transfers:** `player_season_stats` handles club changes within a season via its own `team_id` column, distinct from `players.current_team_id`. `players.current_team_id` always reflects the player's present club; `player_season_stats.team_id` is the club they played for during that specific season row. No additional column needed.
- **Model run retention:** `model_runs` (and its derived `player_clusters` / `player_similarity` rows) are retained indefinitely rather than pruned. Storage cost is low, and keeping the full history supports "model versioning" as a concrete talking point for interviews.
