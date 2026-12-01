"""Players, Teams, and Matches REST routers."""
from __future__ import annotations

from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from api.db import Match, Player, PlayerCluster, PlayerSeasonStat, Team, Transfer, get_db
from api.model_registry import registry
from api.schemas import (
    MatchDetailOut,
    MatchOut,
    MatchProbability,
    PlayerDetailOut,
    PlayerListResponse,
    PlayerSeasonStatOut,
    PlayerSummaryOut,
    TeamOut,
)
from models.train_match_model import MATCH_FEATURES, build_match_feature_dict
from models.train_value_model import compute_age

router = APIRouter(tags=["players-and-matches"])


def _latest_stat_map(db: Session, player_ids: list[str], season: Optional[str] = None) -> dict[str, PlayerSeasonStat]:
    if not player_ids:
        return {}
    q = db.query(PlayerSeasonStat).options(joinedload(PlayerSeasonStat.team)).filter(
        PlayerSeasonStat.player_id.in_(player_ids)
    )
    if season:
        q = q.filter(PlayerSeasonStat.season == season)
    q = q.order_by(PlayerSeasonStat.season.desc())
    out: dict[str, PlayerSeasonStat] = {}
    for row in q.all():
        if row.player_id not in out:
            out[row.player_id] = row
    return out


def _latest_transfer_map(db: Session, player_ids: list[str]) -> dict[str, Transfer]:
    if not player_ids:
        return {}
    rows = (
        db.query(Transfer)
        .filter(Transfer.player_id.in_(player_ids))
        .order_by(Transfer.season.desc())
        .all()
    )
    out: dict[str, Transfer] = {}
    for r in rows:
        if r.player_id not in out:
            out[r.player_id] = r
    return out


def _cluster_map(db: Session, player_ids: list[str]) -> dict[str, PlayerCluster]:
    if not player_ids:
        return {}
    rows = db.query(PlayerCluster).filter(PlayerCluster.player_id.in_(player_ids)).all()
    return {r.player_id: r for r in rows}


def to_player_summary(
    p: Player,
    stat: Optional[PlayerSeasonStat],
    tr: Optional[Transfer],
    cl: Optional[PlayerCluster],
) -> PlayerSummaryOut:
    season_str = stat.season if stat else "2025-26"
    age = int(round(compute_age(p.date_of_birth, season_str))) if p.date_of_birth else None
    team = (stat.team if stat and stat.team else p.current_team)
    return PlayerSummaryOut(
        id=p.id,
        full_name=p.full_name,
        position=p.position,
        team_id=team.id if team else None,
        team_name=team.name if team else None,
        team_short=team.short_name if team else None,
        age=age,
        nationality=p.nationality,
        latest_season=stat.season if stat else None,
        goals=stat.goals if stat else 0,
        assists=stat.assists if stat else 0,
        minutes_played=stat.minutes_played if stat else 0,
        xg=stat.xg if stat else None,
        market_value_eur=tr.market_value_eur if tr else None,
        cluster_id=cl.cluster_id if cl else None,
        cluster_label=cl.cluster_label if cl else None,
    )


@router.get("/teams", response_model=list[TeamOut])
def list_teams(db: Session = Depends(get_db)):
    teams = db.query(Team).order_by(Team.name.asc()).all()
    return [TeamOut(id=t.id, name=t.name, short_name=t.short_name) for t in teams]


@router.get("/players", response_model=PlayerListResponse)
def list_players(
    search: Optional[str] = Query(default=None),
    position: Optional[str] = Query(default=None),
    team_id: Optional[str] = Query(default=None),
    cluster_id: Optional[int] = Query(default=None),
    season: Optional[str] = Query(default=None),
    limit: int = Query(default=24, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Player).options(joinedload(Player.current_team))
    if search and search.strip():
        q = q.filter(Player.full_name.ilike(f"%{search.strip()}%"))
    if position and position.upper() in {"GK", "DEF", "MID", "FWD"}:
        q = q.filter(Player.position == position.upper())
    if team_id:
        q = q.filter(Player.current_team_id == team_id)
    if cluster_id is not None:
        pids_in_cluster = [
            r[0] for r in db.query(PlayerCluster.player_id).filter(PlayerCluster.cluster_id == cluster_id).all()
        ]
        if not pids_in_cluster:
            return PlayerListResponse(items=[], total=0, limit=limit, offset=offset)
        q = q.filter(Player.id.in_(pids_in_cluster))
    if season:
        pids_in_season = [
            r[0] for r in db.query(PlayerSeasonStat.player_id).filter(PlayerSeasonStat.season == season).all()
        ]
        if not pids_in_season:
            return PlayerListResponse(items=[], total=0, limit=limit, offset=offset)
        q = q.filter(Player.id.in_(pids_in_season))

    all_matching = q.all()
    pids = [p.id for p in all_matching]
    stat_map = _latest_stat_map(db, pids, season=season)
    tr_map = _latest_transfer_map(db, pids)
    cl_map = _cluster_map(db, pids)

    # Sort meaningfully: highest valuation / goals+assists / minutes first
    summaries = [
        to_player_summary(p, stat_map.get(p.id), tr_map.get(p.id), cl_map.get(p.id))
        for p in all_matching
    ]
    summaries.sort(
        key=lambda x: (
            x.market_value_eur or 0.0,
            x.goals + x.assists,
            x.minutes_played,
        ),
        reverse=True,
    )
    total = len(summaries)
    return PlayerListResponse(items=summaries[offset : offset + limit], total=total, limit=limit, offset=offset)


@router.get("/players/{player_id}", response_model=PlayerDetailOut)
def get_player(player_id: str, db: Session = Depends(get_db)):
    p = (
        db.query(Player)
        .options(joinedload(Player.current_team))
        .filter(Player.id == player_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Player not found")

    stats = (
        db.query(PlayerSeasonStat)
        .options(joinedload(PlayerSeasonStat.team))
        .filter(PlayerSeasonStat.player_id == p.id)
        .order_by(desc(PlayerSeasonStat.season))
        .all()
    )
    transfers = (
        db.query(Transfer)
        .filter(Transfer.player_id == p.id)
        .order_by(desc(Transfer.season))
        .all()
    )
    cluster = db.query(PlayerCluster).filter(PlayerCluster.player_id == p.id).first()

    history = [
        PlayerSeasonStatOut(
            season=s.season,
            team_name=s.team.name if s.team else None,
            minutes_played=s.minutes_played,
            goals=s.goals,
            assists=s.assists,
            xg=s.xg,
            xa=s.xa,
            shots=s.shots,
            passes_completed=s.passes_completed,
            pass_accuracy_pct=s.pass_accuracy_pct,
            dribbles_completed=s.dribbles_completed,
            tackles=s.tackles,
            interceptions=s.interceptions,
        )
        for s in stats
    ]
    latest = history[0] if history else None
    latest_tr = transfers[0] if transfers else None
    age = int(round(compute_age(p.date_of_birth, latest.season if latest else "2025-26"))) if p.date_of_birth else None

    return PlayerDetailOut(
        id=p.id,
        full_name=p.full_name,
        position=p.position,
        team_id=p.current_team.id if p.current_team else None,
        team_name=p.current_team.name if p.current_team else None,
        team_short=p.current_team.short_name if p.current_team else None,
        age=age,
        date_of_birth=p.date_of_birth,
        nationality=p.nationality,
        market_value_eur=latest_tr.market_value_eur if latest_tr else None,
        valuation_date=latest_tr.valuation_date if latest_tr else None,
        cluster_id=cluster.cluster_id if cluster else None,
        cluster_label=cluster.cluster_label if cluster else None,
        latest_stats=latest,
        history=history,
        valuations=[
            {
                "season": t.season,
                "market_value_eur": t.market_value_eur,
                "valuation_date": t.valuation_date.isoformat() if t.valuation_date else None,
            }
            for t in reversed(transfers)
        ],
    )


@router.get("/matches", response_model=list[MatchOut])
def list_matches(
    season: Optional[str] = Query(default=None),
    status: str = Query(default="all", pattern="^(all|played|upcoming)$"),
    team_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=400),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Match).options(joinedload(Match.home_team), joinedload(Match.away_team))
    if season:
        q = q.filter(Match.season == season)
    if status == "played":
        q = q.filter(Match.result.isnot(None)).order_by(Match.match_date.desc())
    elif status == "upcoming":
        q = q.filter(Match.result.is_(None)).order_by(Match.match_date.asc())
    else:
        q = q.order_by(Match.match_date.desc())

    if team_id:
        q = q.filter((Match.home_team_id == team_id) | (Match.away_team_id == team_id))

    matches = q.offset(offset).limit(limit).all()
    return [
        MatchOut(
            id=m.id,
            season=m.season,
            match_date=m.match_date,
            home_team_id=m.home_team_id,
            home_team_name=m.home_team.name,
            home_team_short=m.home_team.short_name,
            away_team_id=m.away_team_id,
            away_team_name=m.away_team.name,
            away_team_short=m.away_team.short_name,
            home_goals=m.home_goals,
            away_goals=m.away_goals,
            home_shots=m.home_shots,
            away_shots=m.away_shots,
            home_possession_pct=m.home_possession_pct,
            away_possession_pct=m.away_possession_pct,
            result=m.result,
        )
        for m in matches
    ]


@router.get("/matches/{match_id}", response_model=MatchDetailOut)
def get_match(match_id: str, db: Session = Depends(get_db)):
    m = (
        db.query(Match)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .filter(Match.id == match_id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=404, detail="Match not found")

    registry.ensure_loaded()
    bundle = registry.match_bundle
    if bundle:
        states = bundle["team_states"]
        h_state = states.get(m.home_team.name, {"snap": (1.35, 1.35, 12.0, 50.0, 1.35, "-----"), "elo": 1500.0})
        a_state = states.get(m.away_team.name, {"snap": (1.35, 1.35, 12.0, 50.0, 1.35, "-----"), "elo": 1500.0})
        feat = build_match_feature_dict(h_state["snap"], h_state["elo"], a_state["snap"], a_state["elo"])
        probs = bundle["model"].predict_proba(pd.DataFrame([feat])[MATCH_FEATURES])[0]
        pred = MatchProbability(
            home_win=round(float(probs[0]), 4),
            draw=round(float(probs[1]), 4),
            away_win=round(float(probs[2]), 4),
        )
        model_used = bundle["algorithm"]
    else:
        pred = MatchProbability(home_win=0.42, draw=0.26, away_win=0.32)
        model_used = "fallback"

    def top_roster(team_id: str) -> list[PlayerSummaryOut]:
        plist = db.query(Player).options(joinedload(Player.current_team)).filter(Player.current_team_id == team_id).all()
        pids = [p.id for p in plist]
        smap = _latest_stat_map(db, pids)
        tmap = _latest_transfer_map(db, pids)
        cmap = _cluster_map(db, pids)
        out = [to_player_summary(p, smap.get(p.id), tmap.get(p.id), cmap.get(p.id)) for p in plist]
        out.sort(key=lambda x: (x.goals + x.assists, x.minutes_played), reverse=True)
        return out[:6]

    return MatchDetailOut(
        id=m.id,
        season=m.season,
        match_date=m.match_date,
        home_team_id=m.home_team_id,
        home_team_name=m.home_team.name,
        home_team_short=m.home_team.short_name,
        away_team_id=m.away_team_id,
        away_team_name=m.away_team.name,
        away_team_short=m.away_team.short_name,
        home_goals=m.home_goals,
        away_goals=m.away_goals,
        home_shots=m.home_shots,
        away_shots=m.away_shots,
        home_possession_pct=m.home_possession_pct,
        away_possession_pct=m.away_possession_pct,
        result=m.result,
        prediction=pred,
        model_used=model_used,
        home_players=top_roster(m.home_team_id),
        away_players=top_roster(m.away_team_id),
    )
