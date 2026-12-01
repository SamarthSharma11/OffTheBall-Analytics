"""Scouting similarity and style-cluster endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from api.db import Player, PlayerCluster, PlayerSeasonStat, PlayerSimilarity, Transfer, get_db
from api.model_registry import registry
from api.schemas import ClusterSummaryOut, ScatterPointOut, ScoutingExplorerOut, ScoutingSimilarOut, SimilarPlayerOut
from models.train_scouting_model import CLUSTER_DESCRIPTIONS

router = APIRouter(prefix="/scout", tags=["scouting"])


def _per90_profile(stat: PlayerSeasonStat | None) -> dict[str, float]:
    if not stat or stat.minutes_played <= 0:
        return {}
    p90 = 90.0 / float(stat.minutes_played)
    xg = float(stat.xg) if stat.xg is not None else float(stat.goals) * 0.85
    xa = float(stat.xa) if stat.xa is not None else float(stat.assists) * 0.85
    shots = float(stat.shots) if stat.shots is not None else float(stat.goals) * 5.0
    passes = float(stat.passes_completed) if stat.passes_completed is not None else stat.minutes_played * 0.4
    dribbles = float(stat.dribbles_completed) if stat.dribbles_completed is not None else 0.0
    tackles = float(stat.tackles) if stat.tackles is not None else 0.0
    interceptions = float(stat.interceptions) if stat.interceptions is not None else 0.0
    return {
        "goals_p90": round(stat.goals * p90, 2),
        "assists_p90": round(stat.assists * p90, 2),
        "xg_p90": round(xg * p90, 2),
        "xa_p90": round(xa * p90, 2),
        "shots_p90": round(shots * p90, 2),
        "passes_p90": round(passes * p90, 1),
        "dribbles_p90": round(dribbles * p90, 2),
        "tackles_p90": round(tackles * p90, 2),
        "interceptions_p90": round(interceptions * p90, 2),
    }


@router.get("/similar", response_model=ScoutingSimilarOut)
def get_similar_players(
    player_id: str = Query(...),
    top_n: int = Query(default=6, ge=1, le=8),
    db: Session = Depends(get_db),
):
    player = db.query(Player).filter(Player.id == player_id).first()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    cluster = db.query(PlayerCluster).filter(PlayerCluster.player_id == player.id).first()
    latest_stat = (
        db.query(PlayerSeasonStat)
        .filter(PlayerSeasonStat.player_id == player.id)
        .order_by(desc(PlayerSeasonStat.season))
        .first()
    )

    sims = (
        db.query(PlayerSimilarity)
        .filter(PlayerSimilarity.player_id == player.id)
        .order_by(PlayerSimilarity.rank.asc())
        .limit(top_n)
        .all()
    )

    sim_ids = [s.similar_player_id for s in sims]
    sim_players = {
        p.id: p
        for p in db.query(Player).options(joinedload(Player.current_team)).filter(Player.id.in_(sim_ids)).all()
    } if sim_ids else {}

    stat_map: dict[str, PlayerSeasonStat] = {}
    if sim_ids:
        for st in (
            db.query(PlayerSeasonStat)
            .filter(PlayerSeasonStat.player_id.in_(sim_ids))
            .order_by(desc(PlayerSeasonStat.season))
            .all()
        ):
            if st.player_id not in stat_map:
                stat_map[st.player_id] = st

    tr_map: dict[str, float] = {}
    if sim_ids:
        for tr in (
            db.query(Transfer)
            .filter(Transfer.player_id.in_(sim_ids))
            .order_by(desc(Transfer.season))
            .all()
        ):
            if tr.player_id not in tr_map:
                tr_map[tr.player_id] = tr.market_value_eur

    results = []
    for s in sims:
        sp = sim_players.get(s.similar_player_id)
        if not sp:
            continue
        st = stat_map.get(sp.id)
        results.append(
            SimilarPlayerOut(
                player_id=sp.id,
                name=sp.full_name,
                position=sp.position,
                team_name=sp.current_team.name if sp.current_team else None,
                similarity_score=round(float(s.similarity_score), 4),
                goals=st.goals if st else 0,
                assists=st.assists if st else 0,
                xg=st.xg if st else None,
                market_value_eur=tr_map.get(sp.id),
            )
        )

    return ScoutingSimilarOut(
        player_id=player.id,
        player_name=player.full_name,
        cluster_id=cluster.cluster_id if cluster else None,
        cluster_label=cluster.cluster_label if cluster and cluster.cluster_label else "Unclustered (Low Minutes)",
        per90_profile=_per90_profile(latest_stat),
        similar_players=results,
    )


@router.get("/clusters", response_model=ScoutingExplorerOut)
def get_clusters(db: Session = Depends(get_db)):
    registry.ensure_loaded()
    bundle = registry.scout_bundle or {}
    meta_map = bundle.get("cluster_meta", {})

    rows = db.query(PlayerCluster).all()
    pids = [r.player_id for r in rows]
    players = {
        p.id: p
        for p in db.query(Player).options(joinedload(Player.current_team)).filter(Player.id.in_(pids)).all()
    } if pids else {}
    tr_map: dict[str, float] = {}
    if pids:
        for tr in (
            db.query(Transfer)
            .filter(Transfer.player_id.in_(pids))
            .order_by(desc(Transfer.season))
            .all()
        ):
            if tr.player_id not in tr_map:
                tr_map[tr.player_id] = tr.market_value_eur

    counts: dict[int, int] = {}
    labels: dict[int, str] = {}
    points: list[ScatterPointOut] = []
    for r in rows:
        counts[r.cluster_id] = counts.get(r.cluster_id, 0) + 1
        labels[r.cluster_id] = r.cluster_label or f"Cluster {r.cluster_id}"
        p = players.get(r.player_id)
        if not p:
            continue
        points.append(
            ScatterPointOut(
                player_id=p.id,
                name=p.full_name,
                position=p.position,
                team_name=p.current_team.name if p.current_team else None,
                cluster_id=r.cluster_id,
                cluster_label=labels[r.cluster_id],
                x=float(r.pca_x or 0.0),
                y=float(r.pca_y or 0.0),
                market_value_eur=tr_map.get(p.id),
            )
        )

    clusters: list[ClusterSummaryOut] = []
    for cid in sorted(counts.keys()):
        label = labels[cid]
        cmeta = meta_map.get(cid, {})
        clusters.append(
            ClusterSummaryOut(
                cluster_id=cid,
                cluster_label=label,
                description=cmeta.get("description") or CLUSTER_DESCRIPTIONS.get(label, "Style cluster derived from per-90 player metrics."),
                player_count=counts[cid],
                centroid_profile={k: round(float(v), 2) for k, v in cmeta.get("centroid", {}).items()},
            )
        )

    return ScoutingExplorerOut(clusters=clusters, points=points)
