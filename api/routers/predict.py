"""ML prediction endpoints: /predict/value and /predict/match."""
from __future__ import annotations

import uuid

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from api.db import Player, PlayerSeasonStat, Team, Transfer, get_db
from api.model_registry import registry
from api.schemas import (
    MatchPredictionOut,
    MatchProbability,
    MatchTeamContext,
    ValueFeatureDriver,
    ValuePredictionOut,
)
from etl.normalize import normalize_team
from models.train_match_model import MATCH_FEATURES, build_match_feature_dict
from models.train_value_model import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_feature_row

router = APIRouter(prefix="/predict", tags=["predictions"])


def predict_player_value(player: Player, stat: PlayerSeasonStat, actual_tr: Transfer | None) -> ValuePredictionOut:
    registry.ensure_loaded()
    bundle = registry.value_bundle
    if not bundle:
        raise HTTPException(status_code=503, detail="Value model artifact not loaded")

    feat = build_feature_row(stat, player)
    X = pd.DataFrame([feat])[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    pred_log = float(bundle["pipeline"].predict(X)[0])
    pred_eur = round(float(np.clip(np.expm1(pred_log), 100_000.0, 250_000_000.0)), 2)

    actual_eur = float(actual_tr.market_value_eur) if actual_tr else None
    delta_pct = round(((pred_eur - actual_eur) / actual_eur) * 100.0, 2) if actual_eur and actual_eur > 0 else None

    drivers = [
        ValueFeatureDriver(feature="xG / 90", value=round(feat["xg_p90"], 2), impact="positive" if feat["xg_p90"] >= 0.25 else "neutral"),
        ValueFeatureDriver(feature="xA / 90", value=round(feat["xa_p90"], 2), impact="positive" if feat["xa_p90"] >= 0.15 else "neutral"),
        ValueFeatureDriver(feature="Minutes played", value=round(feat["minutes_played"], 0), impact="positive" if feat["minutes_played"] >= 1800 else "neutral"),
        ValueFeatureDriver(feature="Age", value=round(feat["age"], 1), impact="positive" if feat["age"] <= 25 else "negative" if feat["age"] >= 30 else "neutral"),
        ValueFeatureDriver(feature="Goals + Assists", value=round(feat["goals"] + feat["assists"], 0), impact="positive" if (feat["goals"] + feat["assists"]) >= 10 else "neutral"),
    ]

    return ValuePredictionOut(
        player_id=player.id,
        player_name=player.full_name,
        predicted_value_eur=pred_eur,
        actual_value_eur=actual_eur,
        delta_pct=delta_pct,
        model_used=bundle["algorithm"],
        drivers=drivers,
    )


@router.get("/value", response_model=ValuePredictionOut)
def get_value_prediction(
    player_id: str = Query(..., description="Player UUID"),
    db: Session = Depends(get_db),
):
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    stat = (
        db.query(PlayerSeasonStat)
        .filter(PlayerSeasonStat.player_id == player.id)
        .order_by(desc(PlayerSeasonStat.season))
        .first()
    )
    if not stat:
        raise HTTPException(status_code=404, detail="No season stats available for this player")

    actual_tr = (
        db.query(Transfer)
        .filter(Transfer.player_id == player.id)
        .order_by(desc(Transfer.season))
        .first()
    )
    return predict_player_value(player, stat, actual_tr)


def _resolve_team_name(db: Session, raw: str) -> str:
    try:
        uuid.UUID(raw)
        is_uuid = True
    except ValueError:
        is_uuid = False
    if is_uuid:
        by_id = db.query(Team).filter(Team.id == raw).first()
        if by_id:
            return by_id.name
    canon = normalize_team(raw)
    if canon:
        by_name = db.query(Team).filter(Team.name == canon).first()
        if by_name:
            return by_name.name
    raise HTTPException(status_code=404, detail=f"Team '{raw}' not found")


@router.get("/match", response_model=MatchPredictionOut)
def get_match_prediction(
    home: str = Query(..., description="Home team name or UUID"),
    away: str = Query(..., description="Away team name or UUID"),
    db: Session = Depends(get_db),
):
    home_name = _resolve_team_name(db, home)
    away_name = _resolve_team_name(db, away)
    if home_name == away_name:
        raise HTTPException(status_code=400, detail="Home and away teams must be different")

    registry.ensure_loaded()
    bundle = registry.match_bundle
    if not bundle:
        raise HTTPException(status_code=503, detail="Match model artifact not loaded")

    states = bundle["team_states"]
    default_state = {"snap": (1.35, 1.35, 12.0, 50.0, 1.35, "-----"), "elo": 1500.0}
    h_state = states.get(home_name, default_state)
    a_state = states.get(away_name, default_state)

    feat = build_match_feature_dict(h_state["snap"], h_state["elo"], a_state["snap"], a_state["elo"])
    probs = bundle["model"].predict_proba(pd.DataFrame([feat])[MATCH_FEATURES])[0]

    h_gf, h_ga, h_sh, h_poss, _, h_form = h_state["snap"]
    a_gf, a_ga, a_sh, a_poss, _, a_form = a_state["snap"]

    return MatchPredictionOut(
        home_team=home_name,
        away_team=away_name,
        prediction=MatchProbability(
            home_win=round(float(probs[0]), 4),
            draw=round(float(probs[1]), 4),
            away_win=round(float(probs[2]), 4),
        ),
        model_used=bundle["algorithm"],
        home_context=MatchTeamContext(
            team_name=home_name,
            avg_goals_scored=round(h_gf, 2),
            avg_goals_conceded=round(h_ga, 2),
            avg_shots=round(h_sh, 1),
            avg_possession=round(h_poss, 1),
            recent_form=h_form,
        ),
        away_context=MatchTeamContext(
            team_name=away_name,
            avg_goals_scored=round(a_gf, 2),
            avg_goals_conceded=round(a_ga, 2),
            avg_shots=round(a_sh, 1),
            avg_possession=round(a_poss, 1),
            recent_form=a_form,
        ),
    )
