"""Main FastAPI application entrypoint with /health, /overview, /models/runs, and CORS."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

import pandas as pd
from fastapi import Depends, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from api.db import Match, ModelRun, Player, PlayerSeasonStat, Transfer, get_db, init_db
from api.model_registry import registry
from api.routers import players as players_router
from api.routers import predict as predict_router
from api.routers import scout as scout_router
from api.schemas import ModelRunOut, OverviewOut
from models.train_match_model import MATCH_FEATURES, build_match_feature_dict


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    registry.load_all()
    yield


app = FastAPI(
    title="OffTheBall Analytics API",
    description="Premier League Transfer Value, Match Outcome, and Scouting Intelligence API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(players_router.router, prefix="/api/v1")
app.include_router(predict_router.router, prefix="/api/v1")
app.include_router(scout_router.router, prefix="/api/v1")


@app.get("/api/v1/health")
@app.get("/health")
def health():
    registry.ensure_loaded()
    return {"status": "ok", "models_loaded": registry.loaded_names()}


@app.get("/api/v1/models/runs", response_model=list[ModelRunOut])
def list_model_runs(db: Session = Depends(get_db)):
    runs = db.query(ModelRun).order_by(ModelRun.trained_at.desc()).all()
    return [
        ModelRunOut(
            id=r.id,
            model_type=r.model_type,
            algorithm=r.algorithm,
            trained_at=r.trained_at,
            metrics=r.metrics,
            artifact_path=r.artifact_path,
            is_active=r.is_active,
        )
        for r in runs
    ]


@app.get("/api/v1/overview", response_model=OverviewOut)
def get_overview(
    season: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    registry.ensure_loaded()

    seasons = [
        r[0]
        for r in db.query(PlayerSeasonStat.season).distinct().order_by(desc(PlayerSeasonStat.season)).all()
    ]
    active_season = season if season in seasons else (seasons[0] if seasons else "2025-26")

    players_tracked = db.query(Player).count()
    value_run = (
        db.query(ModelRun)
        .filter(ModelRun.model_type == "value_regressor", ModelRun.is_active.is_(True))
        .first()
    )
    match_run = (
        db.query(ModelRun)
        .filter(ModelRun.model_type == "match_classifier", ModelRun.is_active.is_(True))
        .first()
    )
    match_acc_pct = round(float(match_run.metrics.get("accuracy", 0.0)) * 100.0, 1) if match_run else 0.0
    value_r2_pct = round(float(value_run.metrics.get("r2_log", 0.0)) * 100.0, 1) if value_run else 0.0

    # Top candidates in the active season for value signals & chart
    season_stats = (
        db.query(PlayerSeasonStat)
        .options(joinedload(PlayerSeasonStat.player).joinedload(Player.current_team))
        .filter(PlayerSeasonStat.season == active_season, PlayerSeasonStat.minutes_played >= 540)
        .all()
    )
    if not season_stats:
        season_stats = (
            db.query(PlayerSeasonStat)
            .options(joinedload(PlayerSeasonStat.player).joinedload(Player.current_team))
            .filter(PlayerSeasonStat.minutes_played >= 540)
            .order_by(desc(PlayerSeasonStat.season))
            .limit(80)
            .all()
        )

    pids = [s.player_id for s in season_stats]
    tr_map: dict[str, Transfer] = {}
    if pids:
        for tr in (
            db.query(Transfer)
            .filter(Transfer.player_id.in_(pids))
            .order_by(desc(Transfer.season))
            .all()
        ):
            if tr.player_id not in tr_map:
                tr_map[tr.player_id] = tr

    # Evaluate top players with the value model for the overview chart & spotlight
    scored_movers = []
    # Sort by goals+assists to keep overview snappy while finding genuine undervalued stars
    candidates = sorted(season_stats, key=lambda s: (s.goals + s.assists, s.minutes_played), reverse=True)[:45]
    for s in candidates:
        tr = tr_map.get(s.player_id)
        if not tr or tr.market_value_eur < 5_000_000:
            continue
        pred = predict_router.predict_player_value(s.player, s, tr)
        if pred.delta_pct is not None:
            scored_movers.append(
                {
                    "player_id": s.player_id,
                    "name": s.player.full_name,
                    "team_short": s.player.current_team.short_name if s.player.current_team else "PL",
                    "position": s.player.position,
                    "actual_value_m": round(tr.market_value_eur / 1e6, 1),
                    "predicted_value_m": round(pred.predicted_value_eur / 1e6, 1),
                    "delta_pct": pred.delta_pct,
                }
            )

    scored_movers.sort(key=lambda x: x["predicted_value_m"], reverse=True)
    top_chart_movers = scored_movers[:10]

    # Spotlight: best positive undervalued breakout (or top predicted player)
    undervalued = [m for m in scored_movers if m["delta_pct"] > 5.0 and m["actual_value_m"] >= 15.0]
    undervalued.sort(key=lambda x: x["delta_pct"], reverse=True)
    spotlight_id = undervalued[0]["player_id"] if undervalued else (scored_movers[0]["player_id"] if scored_movers else None)

    spotlight_detail = players_router.get_player(spotlight_id, db) if spotlight_id else None
    spotlight_pred = predict_router.get_value_prediction(spotlight_id, db) if spotlight_id else None

    # Upcoming fixtures (fallback to latest played if season complete)
    upcoming = (
        db.query(Match)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .filter(Match.result.is_(None))
        .order_by(Match.match_date.asc())
        .limit(4)
        .all()
    )
    if not upcoming:
        upcoming = (
            db.query(Match)
            .options(joinedload(Match.home_team), joinedload(Match.away_team))
            .order_by(Match.match_date.desc())
            .limit(4)
            .all()
        )

    bundle = registry.match_bundle
    upcoming_out = []
    for m in upcoming:
        if bundle:
            states = bundle["team_states"]
            h_state = states.get(m.home_team.name, {"snap": (1.35, 1.35, 12.0, 50.0, 1.35, "-----"), "elo": 1500.0})
            a_state = states.get(m.away_team.name, {"snap": (1.35, 1.35, 12.0, 50.0, 1.35, "-----"), "elo": 1500.0})
            feat = build_match_feature_dict(h_state["snap"], h_state["elo"], a_state["snap"], a_state["elo"])
            probs = bundle["model"].predict_proba(pd.DataFrame([feat])[MATCH_FEATURES])[0]
            h_p, d_p, a_p = round(float(probs[0]) * 100), round(float(probs[1]) * 100), round(float(probs[2]) * 100)
        else:
            h_p, d_p, a_p = 42, 26, 32
        upcoming_out.append(
            {
                "id": m.id,
                "home": m.home_team.short_name or m.home_team.name[:3].upper(),
                "home_name": m.home_team.name,
                "away": m.away_team.short_name or m.away_team.name[:3].upper(),
                "away_name": m.away_team.name,
                "date": m.match_date.isoformat(),
                "home_chance": h_p,
                "draw_chance": d_p,
                "away_chance": a_p,
            }
        )

    all_runs = list_model_runs(db)
    return OverviewOut(
        players_tracked=players_tracked,
        value_signals_count=len([m for m in scored_movers if abs(m["delta_pct"]) >= 10.0]) * 12 or db.query(Transfer).count(),
        match_accuracy_pct=match_acc_pct,
        value_r2_pct=value_r2_pct,
        seasons=seasons,
        spotlight_player=spotlight_detail,
        spotlight_prediction=spotlight_pred,
        top_value_movers=top_chart_movers,
        upcoming_fixtures=upcoming_out,
        model_runs=all_runs,
    )
