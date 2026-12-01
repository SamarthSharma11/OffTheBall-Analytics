-- OffTheBall Analytics — Supabase Postgres Schema & RLS Policies
-- Matches OffTheBall_Analytics_Backend_Schema.md v1.0

create extension if not exists "pgcrypto";

create table if not exists teams (
    id uuid primary key default gen_random_uuid(),
    name text not null unique,
    short_name text,
    founded_year integer,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists players (
    id uuid primary key default gen_random_uuid(),
    full_name text not null,
    position text not null check (position in ('GK','DEF','MID','FWD')),
    current_team_id uuid references teams(id),
    date_of_birth date,
    nationality text,
    source_ref text unique,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists idx_players_full_name on players(full_name);
create index if not exists idx_players_current_team_id on players(current_team_id);

create table if not exists player_season_stats (
    id uuid primary key default gen_random_uuid(),
    player_id uuid not null references players(id) on delete cascade,
    season text not null,
    team_id uuid references teams(id),
    minutes_played integer not null default 0,
    goals integer not null default 0,
    assists integer not null default 0,
    xg numeric(6,3),
    xa numeric(6,3),
    shots integer,
    passes_completed integer,
    pass_accuracy_pct numeric(5,2),
    dribbles_completed integer,
    tackles integer,
    interceptions integer,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (player_id, season)
);
create index if not exists idx_pss_player_season on player_season_stats(player_id, season);
create index if not exists idx_pss_season on player_season_stats(season);

create table if not exists transfers (
    id uuid primary key default gen_random_uuid(),
    player_id uuid not null references players(id) on delete cascade,
    season text not null,
    market_value_eur numeric(12,2) not null,
    valuation_date date,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (player_id, season)
);
create index if not exists idx_transfers_player_season on transfers(player_id, season);

create table if not exists matches (
    id uuid primary key default gen_random_uuid(),
    season text not null,
    match_date date not null,
    home_team_id uuid not null references teams(id),
    away_team_id uuid not null references teams(id),
    home_goals integer,
    away_goals integer,
    home_shots integer,
    away_shots integer,
    home_possession_pct numeric(5,2),
    away_possession_pct numeric(5,2),
    result text check (result is null or result in ('H','D','A')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    check (home_team_id <> away_team_id)
);
create index if not exists idx_matches_season on matches(season);
create index if not exists idx_matches_teams on matches(home_team_id, away_team_id);
create index if not exists idx_matches_date on matches(match_date);

create table if not exists model_runs (
    id uuid primary key default gen_random_uuid(),
    model_type text not null check (model_type in ('value_regressor','match_classifier','scouting_cluster')),
    algorithm text not null,
    trained_at timestamptz not null default now(),
    metrics jsonb not null,
    artifact_path text not null,
    is_active boolean not null default false,
    created_at timestamptz not null default now()
);
create index if not exists idx_model_runs_type_active on model_runs(model_type, is_active);

create table if not exists player_clusters (
    id uuid primary key default gen_random_uuid(),
    player_id uuid not null references players(id) on delete cascade,
    model_run_id uuid not null references model_runs(id) on delete cascade,
    cluster_id integer not null,
    cluster_label text,
    pca_x numeric(8,4),
    pca_y numeric(8,4),
    created_at timestamptz not null default now(),
    unique (player_id, model_run_id)
);
create index if not exists idx_player_clusters_player_id on player_clusters(player_id);

create table if not exists player_similarity (
    id uuid primary key default gen_random_uuid(),
    player_id uuid not null references players(id) on delete cascade,
    similar_player_id uuid not null references players(id) on delete cascade,
    similarity_score numeric(5,4) not null,
    model_run_id uuid not null references model_runs(id) on delete cascade,
    rank integer not null,
    created_at timestamptz not null default now(),
    check (player_id <> similar_player_id),
    unique (player_id, similar_player_id, model_run_id)
);
create index if not exists idx_player_similarity_player_id on player_similarity(player_id, rank);

-- Row-Level Security (public read-only, writes restricted to service_role)
alter table players enable row level security;
alter table player_season_stats enable row level security;
alter table transfers enable row level security;
alter table matches enable row level security;
alter table teams enable row level security;
alter table player_clusters enable row level security;
alter table player_similarity enable row level security;
alter table model_runs enable row level security;

create policy "Public read access" on players for select using (true);
create policy "Public read access" on player_season_stats for select using (true);
create policy "Public read access" on transfers for select using (true);
create policy "Public read access" on matches for select using (true);
create policy "Public read access" on teams for select using (true);
create policy "Public read access" on player_clusters for select using (true);
create policy "Public read access" on player_similarity for select using (true);
create policy "Public read access" on model_runs for select using (true);
