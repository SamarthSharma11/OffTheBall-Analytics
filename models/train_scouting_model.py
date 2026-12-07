"""Train and evaluate Module C — Player Scouting & Similarity (K-Means + Cosine Similarity + PCA)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from sqlalchemy import delete
from sqlalchemy.orm import joinedload

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api.db import (  # noqa: E402
    ModelRun,
    PlayerCluster,
    PlayerSeasonStat,
    PlayerSimilarity,
    SessionLocal,
    init_db,
)

ARTIFACTS_DIR = BASE_DIR / "models" / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

SCOUT_FEATURES = [
    "goals_p90",
    "assists_p90",
    "xg_p90",
    "xa_p90",
    "shots_p90",
    "passes_p90",
    "dribbles_p90",
    "tackles_p90",
    "interceptions_p90",
]

CLUSTER_DESCRIPTIONS = {
    "Clinical Finisher": "High-volume goal threat with strong xG/90 and penalty-box shot output.",
    "Advanced Playmaker": "Creates high-value chances through progressive passing, xA/90, and ball carrying.",
    "Wide Threat & Dribbler": "Beats defenders 1v1 and stretches defenses with dribbles, shots, and final-third entries.",
    "Box-to-Box Engine": "Balances progressive ball circulation with high work-rate tackling and pressing.",
    "Ball-Winning Midfielder": "Disrupts opposition buildup via tackles, interceptions, and disciplined screening.",
    "Ball-Playing Defender": "Anchored by high pass volume, composure in buildup, and defensive positioning.",
    "Shot Stopper": "Goalkeeping profile focused on distribution security and box command.",
}


def _label_cluster(z_centroid: Dict[str, float], used_labels: set[str]) -> Tuple[str, str]:
    candidates: List[Tuple[float, str]] = [
        (z_centroid["goals_p90"] + z_centroid["xg_p90"] + 0.6 * z_centroid["shots_p90"], "Clinical Finisher"),
        (z_centroid["xa_p90"] + z_centroid["assists_p90"] + 0.6 * z_centroid["passes_p90"], "Advanced Playmaker"),
        (z_centroid["dribbles_p90"] + 0.7 * z_centroid["shots_p90"] + 0.5 * z_centroid["xa_p90"], "Wide Threat & Dribbler"),
        (z_centroid["tackles_p90"] + z_centroid["interceptions_p90"] - 0.3 * z_centroid["shots_p90"], "Ball-Winning Midfielder"),
        (z_centroid["passes_p90"] + 0.6 * z_centroid["interceptions_p90"] - 0.5 * z_centroid["goals_p90"], "Ball-Playing Defender"),
        (0.5 * z_centroid["passes_p90"] + 0.5 * z_centroid["tackles_p90"] + 0.4 * z_centroid["xa_p90"], "Box-to-Box Engine"),
        (-z_centroid["shots_p90"] - z_centroid["tackles_p90"] - z_centroid["dribbles_p90"], "Shot Stopper"),
    ]
    candidates.sort(key=lambda x: x[0], reverse=True)
    for _, label in candidates:
        if label not in used_labels:
            used_labels.add(label)
            return label, CLUSTER_DESCRIPTIONS[label]
    fallback = f"Tactical Profile {len(used_labels) + 1}"
    used_labels.add(fallback)
    return fallback, "Balanced contributor across attacking and defensive phases."


def train_scouting_model() -> dict:
    init_db()
    db = SessionLocal()
    try:
        # Take each player's latest season with >= 360 minutes (4 full matches)
        all_stats = (
            db.query(PlayerSeasonStat)
            .options(joinedload(PlayerSeasonStat.player))
            .filter(PlayerSeasonStat.minutes_played >= 360)
            .order_by(PlayerSeasonStat.season.desc())
            .all()
        )
        latest_by_player: dict[str, PlayerSeasonStat] = {}
        for s in all_stats:
            if s.player_id not in latest_by_player:
                latest_by_player[s.player_id] = s

        records = []
        for pid, s in latest_by_player.items():
            mins = max(float(s.minutes_played), 1.0)
            p90 = 90.0 / mins
            xg = float(s.xg) if s.xg is not None else float(s.goals) * 0.85
            xa = float(s.xa) if s.xa is not None else float(s.assists) * 0.85
            shots = float(s.shots) if s.shots is not None else float(s.goals) * 5.0
            passes = float(s.passes_completed) if s.passes_completed is not None else mins * 0.4
            dribbles = float(s.dribbles_completed) if s.dribbles_completed is not None else 0.0
            tackles = float(s.tackles) if s.tackles is not None else 0.0
            interceptions = float(s.interceptions) if s.interceptions is not None else 0.0

            records.append(
                {
                    "player_id": pid,
                    "position": s.player.position,
                    "goals_p90": round(s.goals * p90, 3),
                    "assists_p90": round(s.assists * p90, 3),
                    "xg_p90": round(xg * p90, 3),
                    "xa_p90": round(xa * p90, 3),
                    "shots_p90": round(shots * p90, 3),
                    "passes_p90": round(passes * p90, 3),
                    "dribbles_p90": round(dribbles * p90, 3),
                    "tackles_p90": round(tackles * p90, 3),
                    "interceptions_p90": round(interceptions * p90, 3),
                }
            )

        df = pd.DataFrame(records)
        if len(df) < 30:
            raise RuntimeError("Insufficient player rows for scouting clustering")

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(df[SCOUT_FEATURES])

        # Silhouette sweep over k = 5..9 (ensures distinct tactical groups)
        best_k = 6
        best_sil = -1.0
        sil_scores: dict[int, float] = {}
        for k in range(5, 10):
            km = KMeans(n_clusters=k, random_state=42, n_init=15)
            labels = km.fit_predict(X_scaled)
            sil = float(silhouette_score(X_scaled, labels))
            sil_scores[k] = round(sil, 4)
            if sil > best_sil:
                best_sil = sil
                best_k = k

        kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=20)
        cluster_ids = kmeans.fit_predict(X_scaled)

        pca = PCA(n_components=2, random_state=42)
        coords = pca.fit_transform(X_scaled)

        # Label each cluster based on centroid z-scores
        used_labels: set[str] = set()
        cluster_meta: Dict[int, dict] = {}
        for cid in range(best_k):
            centroid_z = {feat: float(kmeans.cluster_centers_[cid, idx]) for idx, feat in enumerate(SCOUT_FEATURES)}
            label, desc = _label_cluster(centroid_z, used_labels)
            cluster_meta[cid] = {
                "cluster_id": cid,
                "cluster_label": label,
                "description": desc,
                "centroid": centroid_z,
            }

        artifact_path = ARTIFACTS_DIR / "scouting_cluster.joblib"
        joblib.dump(
            {
                "scaler": scaler,
                "kmeans": kmeans,
                "pca": pca,
                "features": SCOUT_FEATURES,
                "cluster_meta": cluster_meta,
                "silhouette_sweep": sil_scores,
            },
            artifact_path,
        )

        # Persist model_run + player_clusters + top-8 player_similarity
        db.query(ModelRun).filter(ModelRun.model_type == "scouting_cluster").update({"is_active": False})
        run = ModelRun(
            model_type="scouting_cluster",
            algorithm="kmeans_cosine_v1",
            metrics={
                "best_k": best_k,
                "silhouette_score": round(best_sil, 4),
                "silhouette_sweep": sil_scores,
                "players_clustered": len(df),
            },
            artifact_path=str(artifact_path.relative_to(BASE_DIR)),
            is_active=True,
        )
        db.add(run)
        db.flush()

        db.execute(delete(PlayerSimilarity))
        db.execute(delete(PlayerCluster))

        for i, row in df.iterrows():
            cid = int(cluster_ids[i])
            db.add(
                PlayerCluster(
                    player_id=row["player_id"],
                    model_run_id=run.id,
                    cluster_id=cid,
                    cluster_label=cluster_meta[cid]["cluster_label"],
                    pca_x=round(float(coords[i, 0]), 4),
                    pca_y=round(float(coords[i, 1]), 4),
                )
            )

        sim_matrix = cosine_similarity(X_scaled)
        pids = df["player_id"].tolist()
        for i, pid in enumerate(pids):
            scores = sim_matrix[i]
            # Sort descending, skip self (index i), take top 8
            top_indices = np.argsort(scores)[::-1]
            rank = 1
            for j in top_indices:
                if j == i:
                    continue
                sim_val = max(0.0, min(1.0, float(scores[j])))
                db.add(
                    PlayerSimilarity(
                        player_id=pid,
                        similar_player_id=pids[j],
                        similarity_score=round(sim_val, 4),
                        model_run_id=run.id,
                        rank=rank,
                    )
                )
                rank += 1
                if rank > 8:
                    break

        db.commit()
        print(f"Scouting clustered {len(df)} players into k={best_k} (silhouette={best_sil:.4f})")
        for cid, meta in cluster_meta.items():
            cnt = int(np.sum(cluster_ids == cid))
            print(f"  Cluster {cid}: {meta['cluster_label']} ({cnt} players)")
        return {"best_k": best_k, "silhouette_score": round(best_sil, 4), "players": len(df)}
    finally:
        db.close()


if __name__ == "__main__":
    train_scouting_model()
