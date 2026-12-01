export interface Team {
  id: string;
  name: string;
  short_name?: string | null;
}

export interface PlayerSeasonStat {
  season: string;
  team_name?: string | null;
  minutes_played: number;
  goals: number;
  assists: number;
  xg?: number | null;
  xa?: number | null;
  shots?: number | null;
  passes_completed?: number | null;
  pass_accuracy_pct?: number | null;
  dribbles_completed?: number | null;
  tackles?: number | null;
  interceptions?: number | null;
}

export interface PlayerSummary {
  id: string;
  full_name: string;
  position: 'GK' | 'DEF' | 'MID' | 'FWD' | string;
  team_id?: string | null;
  team_name?: string | null;
  team_short?: string | null;
  age?: number | null;
  nationality?: string | null;
  latest_season?: string | null;
  goals: number;
  assists: number;
  minutes_played: number;
  xg?: number | null;
  market_value_eur?: number | null;
  cluster_id?: number | null;
  cluster_label?: string | null;
}

export interface PlayerListResponse {
  items: PlayerSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface PlayerDetail {
  id: string;
  full_name: string;
  position: string;
  team_id?: string | null;
  team_name?: string | null;
  team_short?: string | null;
  age?: number | null;
  date_of_birth?: string | null;
  nationality?: string | null;
  market_value_eur?: number | null;
  valuation_date?: string | null;
  cluster_id?: number | null;
  cluster_label?: string | null;
  latest_stats?: PlayerSeasonStat | null;
  history: PlayerSeasonStat[];
  valuations: Array<{ season: string; market_value_eur: number; valuation_date?: string | null }>;
}

export interface ValuePrediction {
  player_id: string;
  player_name: string;
  predicted_value_eur: number;
  actual_value_eur?: number | null;
  delta_pct?: number | null;
  model_used: string;
  drivers: Array<{ feature: string; value: number; impact: string }>;
}

export interface MatchProbability {
  home_win: number;
  draw: number;
  away_win: number;
}

export interface MatchTeamContext {
  team_name: string;
  avg_goals_scored: number;
  avg_goals_conceded: number;
  avg_shots: number;
  avg_possession: number;
  recent_form: string;
}

export interface MatchPrediction {
  home_team: string;
  away_team: string;
  prediction: MatchProbability;
  model_used: string;
  home_context?: MatchTeamContext | null;
  away_context?: MatchTeamContext | null;
}

export interface SimilarPlayer {
  player_id: string;
  name: string;
  position: string;
  team_name?: string | null;
  similarity_score: number;
  goals: number;
  assists: number;
  xg?: number | null;
  market_value_eur?: number | null;
}

export interface ScoutingSimilar {
  player_id: string;
  player_name: string;
  cluster_id?: number | null;
  cluster_label: string;
  per90_profile: Record<string, number>;
  similar_players: SimilarPlayer[];
}

export interface ClusterSummary {
  cluster_id: number;
  cluster_label: string;
  description: string;
  player_count: number;
  centroid_profile: Record<string, number>;
}

export interface ScatterPoint {
  player_id: string;
  name: string;
  position: string;
  team_name?: string | null;
  cluster_id: number;
  cluster_label: string;
  x: number;
  y: number;
  market_value_eur?: number | null;
}

export interface ScoutingExplorer {
  clusters: ClusterSummary[];
  points: ScatterPoint[];
}

export interface MatchItem {
  id: string;
  season: string;
  match_date: string;
  home_team_id: string;
  home_team_name: string;
  home_team_short?: string | null;
  away_team_id: string;
  away_team_name: string;
  away_team_short?: string | null;
  home_goals?: number | null;
  away_goals?: number | null;
  home_shots?: number | null;
  away_shots?: number | null;
  home_possession_pct?: number | null;
  away_possession_pct?: number | null;
  result?: 'H' | 'D' | 'A' | null;
}

export interface MatchDetail extends MatchItem {
  prediction: MatchProbability;
  model_used: string;
  home_players: PlayerSummary[];
  away_players: PlayerSummary[];
}

export interface ModelRun {
  id: string;
  model_type: string;
  algorithm: string;
  trained_at: string;
  metrics: Record<string, unknown>;
  artifact_path: string;
  is_active: boolean;
}

export interface OverviewData {
  players_tracked: number;
  value_signals_count: number;
  match_accuracy_pct: number;
  value_r2_pct: number;
  seasons: string[];
  spotlight_player?: PlayerDetail | null;
  spotlight_prediction?: ValuePrediction | null;
  top_value_movers: Array<{
    player_id: string;
    name: string;
    team_short: string;
    position: string;
    actual_value_m: number;
    predicted_value_m: number;
    delta_pct: number;
  }>;
  upcoming_fixtures: Array<{
    id: string;
    home: string;
    home_name: string;
    away: string;
    away_name: string;
    date: string;
    home_chance: number;
    draw_chance: number;
    away_chance: number;
  }>;
  model_runs: ModelRun[];
}
