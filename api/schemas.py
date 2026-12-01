"""Pydantic response schemas for the OffTheBall Analytics REST API."""
from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class TeamOut(BaseModel):
    id: str
    name: str
    short_name: Optional[str] = None


class PlayerSeasonStatOut(BaseModel):
    season: str
    team_name: Optional[str] = None
    minutes_played: int
    goals: int
    assists: int
    xg: Optional[float] = None
    xa: Optional[float] = None
    shots: Optional[int] = None
    passes_completed: Optional[int] = None
    pass_accuracy_pct: Optional[float] = None
    dribbles_completed: Optional[int] = None
    tackles: Optional[int] = None
    interceptions: Optional[int] = None


class PlayerSummaryOut(BaseModel):
    id: str
    full_name: str
    position: str
    team_id: Optional[str] = None
    team_name: Optional[str] = None
    team_short: Optional[str] = None
    age: Optional[int] = None
    nationality: Optional[str] = None
    latest_season: Optional[str] = None
    goals: int = 0
    assists: int = 0
    minutes_played: int = 0
    xg: Optional[float] = None
    market_value_eur: Optional[float] = None
    cluster_id: Optional[int] = None
    cluster_label: Optional[str] = None


class PlayerListResponse(BaseModel):
    items: List[PlayerSummaryOut]
    total: int
    limit: int
    offset: int


class PlayerDetailOut(BaseModel):
    id: str
    full_name: str
    position: str
    team_id: Optional[str] = None
    team_name: Optional[str] = None
    team_short: Optional[str] = None
    age: Optional[int] = None
    date_of_birth: Optional[date] = None
    nationality: Optional[str] = None
    market_value_eur: Optional[float] = None
    valuation_date: Optional[date] = None
    cluster_id: Optional[int] = None
    cluster_label: Optional[str] = None
    latest_stats: Optional[PlayerSeasonStatOut] = None
    history: List[PlayerSeasonStatOut] = []
    valuations: List[dict] = []


class ValueFeatureDriver(BaseModel):
    feature: str
    value: float
    impact: str


class ValuePredictionOut(BaseModel):
    player_id: str
    player_name: str
    predicted_value_eur: float
    actual_value_eur: Optional[float] = None
    delta_pct: Optional[float] = None
    model_used: str
    drivers: List[ValueFeatureDriver] = []


class MatchProbability(BaseModel):
    home_win: float
    draw: float
    away_win: float


class MatchTeamContext(BaseModel):
    team_name: str
    avg_goals_scored: float
    avg_goals_conceded: float
    avg_shots: float
    avg_possession: float
    recent_form: str


class MatchPredictionOut(BaseModel):
    home_team: str
    away_team: str
    prediction: MatchProbability
    model_used: str
    home_context: Optional[MatchTeamContext] = None
    away_context: Optional[MatchTeamContext] = None


class SimilarPlayerOut(BaseModel):
    player_id: str
    name: str
    position: str
    team_name: Optional[str] = None
    similarity_score: float
    goals: int = 0
    assists: int = 0
    xg: Optional[float] = None
    market_value_eur: Optional[float] = None


class ScoutingSimilarOut(BaseModel):
    player_id: str
    player_name: str
    cluster_id: Optional[int] = None
    cluster_label: str
    per90_profile: Dict[str, float] = {}
    similar_players: List[SimilarPlayerOut] = []


class ClusterSummaryOut(BaseModel):
    cluster_id: int
    cluster_label: str
    description: str
    player_count: int
    centroid_profile: Dict[str, float] = {}


class ScatterPointOut(BaseModel):
    player_id: str
    name: str
    position: str
    team_name: Optional[str] = None
    cluster_id: int
    cluster_label: str
    x: float
    y: float
    market_value_eur: Optional[float] = None


class ScoutingExplorerOut(BaseModel):
    clusters: List[ClusterSummaryOut]
    points: List[ScatterPointOut]


class MatchOut(BaseModel):
    id: str
    season: str
    match_date: date
    home_team_id: str
    home_team_name: str
    home_team_short: Optional[str] = None
    away_team_id: str
    away_team_name: str
    away_team_short: Optional[str] = None
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    home_shots: Optional[int] = None
    away_shots: Optional[int] = None
    home_possession_pct: Optional[float] = None
    away_possession_pct: Optional[float] = None
    result: Optional[str] = None


class MatchDetailOut(MatchOut):
    prediction: MatchProbability
    model_used: str
    home_players: List[PlayerSummaryOut] = []
    away_players: List[PlayerSummaryOut] = []


class ModelRunOut(BaseModel):
    id: str
    model_type: str
    algorithm: str
    trained_at: datetime
    metrics: dict
    artifact_path: str
    is_active: bool


class OverviewOut(BaseModel):
    players_tracked: int
    value_signals_count: int
    match_accuracy_pct: float
    value_r2_pct: float
    seasons: List[str]
    spotlight_player: Optional[PlayerDetailOut] = None
    spotlight_prediction: Optional[ValuePredictionOut] = None
    top_value_movers: List[dict] = []
    upcoming_fixtures: List[dict] = []
    model_runs: List[ModelRunOut] = []
