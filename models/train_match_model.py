"""Train and evaluate Module B — Match Outcome Predictor (Random Forest vs XGBoost Classifier)."""
from __future__ import annotations

import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from xgboost import XGBClassifier

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api.db import Match, ModelRun, SessionLocal, Team, init_db  # noqa: E402

ARTIFACTS_DIR = BASE_DIR / "models" / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

RESULT_TO_IDX = {"H": 0, "D": 1, "A": 2}
IDX_TO_RESULT = {0: "H", 1: "D", 2: "A"}

MATCH_FEATURES = [
    "home_roll_gf",
    "home_roll_ga",
    "home_roll_shots",
    "home_roll_poss",
    "home_roll_pts",
    "home_elo",
    "away_roll_gf",
    "away_roll_ga",
    "away_roll_shots",
    "away_roll_poss",
    "away_roll_pts",
    "away_elo",
    "diff_elo",
    "diff_gf",
    "diff_ga",
    "diff_shots",
    "diff_pts",
]


def _team_rolling_snapshot(history: deque) -> Tuple[float, float, float, float, float, str]:
    if not history:
        return (1.35, 1.35, 12.0, 50.0, 1.35, "-----")
    gf = float(np.mean([h["gf"] for h in history]))
    ga = float(np.mean([h["ga"] for h in history]))
    shots = float(np.mean([h["shots"] for h in history]))
    poss = float(np.mean([h["poss"] for h in history]))
    pts = float(np.mean([h["pts"] for h in history]))
    form = "".join(h["res"] for h in list(history)[-5:])
    return (gf, ga, shots, poss, pts, form)


def build_match_feature_dict(h_snap: tuple, h_elo: float, a_snap: tuple, a_elo: float) -> Dict[str, float]:
    h_gf, h_ga, h_sh, h_poss, h_pts, _ = h_snap
    a_gf, a_ga, a_sh, a_poss, a_pts, _ = a_snap
    return {
        "home_roll_gf": h_gf,
        "home_roll_ga": h_ga,
        "home_roll_shots": h_sh,
        "home_roll_poss": h_poss,
        "home_roll_pts": h_pts,
        "home_elo": h_elo,
        "away_roll_gf": a_gf,
        "away_roll_ga": a_ga,
        "away_roll_shots": a_sh,
        "away_roll_poss": a_poss,
        "away_roll_pts": a_pts,
        "away_elo": a_elo,
        "diff_elo": h_elo - a_elo,
        "diff_gf": h_gf - a_gf,
        "diff_ga": h_ga - a_ga,
        "diff_shots": h_sh - a_sh,
        "diff_pts": h_pts - a_pts,
    }


def _update_elo(h_elo: float, a_elo: float, result: str, k: float = 20.0) -> Tuple[float, float]:
    home_adv = 55.0
    exp_h = 1.0 / (1.0 + 10.0 ** ((a_elo - (h_elo + home_adv)) / 400.0))
    actual_h = 1.0 if result == "H" else 0.5 if result == "D" else 0.0
    delta = k * (actual_h - exp_h)
    return h_elo + delta, a_elo - delta


def train_match_models() -> dict:
    init_db()
    db = SessionLocal()
    try:
        teams = {t.id: t.name for t in db.query(Team).all()}
        matches = (
            db.query(Match)
            .filter(Match.result.isnot(None))
            .order_by(Match.match_date.asc())
            .all()
        )
        if len(matches) < 200:
            raise RuntimeError("Insufficient played matches for training")

        history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=5))
        elo: Dict[str, float] = defaultdict(lambda: 1500.0)

        rows: List[dict] = []
        for m in matches:
            h_name = teams.get(m.home_team_id, m.home_team_id)
            a_name = teams.get(m.away_team_id, m.away_team_id)
            h_snap = _team_rolling_snapshot(history[h_name])
            a_snap = _team_rolling_snapshot(history[a_name])

            # Skip the very first 3 matches per team from feature matrix so rolling form is meaningful,
            # while still updating Elo & rolling history from matchday 1.
            if len(history[h_name]) >= 3 and len(history[a_name]) >= 3:
                feat = build_match_feature_dict(h_snap, elo[h_name], a_snap, elo[a_name])
                feat["season"] = m.season
                feat["match_date"] = m.match_date
                feat["target"] = RESULT_TO_IDX[m.result]
                rows.append(feat)

            # Update rolling state strictly AFTER extracting pre-match features
            hg = m.home_goals or 0
            ag = m.away_goals or 0
            hs = m.home_shots if m.home_shots is not None else 12
            as_ = m.away_shots if m.away_shots is not None else 11
            hp = m.home_possession_pct if m.home_possession_pct is not None else 50.0
            ap = m.away_possession_pct if m.away_possession_pct is not None else 50.0

            h_pts = 3.0 if m.result == "H" else 1.0 if m.result == "D" else 0.0
            a_pts = 3.0 if m.result == "A" else 1.0 if m.result == "D" else 0.0
            h_res = "W" if m.result == "H" else "D" if m.result == "D" else "L"
            a_res = "W" if m.result == "A" else "D" if m.result == "D" else "L"

            history[h_name].append({"gf": hg, "ga": ag, "shots": hs, "poss": hp, "pts": h_pts, "res": h_res})
            history[a_name].append({"gf": ag, "ga": hg, "shots": as_, "poss": ap, "pts": a_pts, "res": a_res})
            elo[h_name], elo[a_name] = _update_elo(elo[h_name], elo[a_name], m.result)

        df = pd.DataFrame(rows)
        # Strict chronological split: train on <= 2023-24, evaluate on 2024-25 + 2025-26 + 2026-27
        test_seasons = {"2024-25", "2025-26", "2026-27"}
        train_df = df[~df["season"].isin(test_seasons)]
        test_df = df[df["season"].isin(test_seasons)]
        if len(test_df) < 50:
            cutoff = int(len(df) * 0.8)
            train_df = df.iloc[:cutoff]
            test_df = df.iloc[cutoff:]

        X_train, y_train = train_df[MATCH_FEATURES], train_df["target"]
        X_test, y_test = test_df[MATCH_FEATURES], test_df["target"]

        majority_class = int(y_train.mode()[0])
        baseline_acc = float(accuracy_score(y_test, np.full(len(y_test), majority_class)))

        rf = RandomForestClassifier(
            n_estimators=300,
            max_depth=6,
            min_samples_leaf=8,
            random_state=42,
        )
        rf.fit(X_train, y_train)
        rf_preds = rf.predict(X_test)
        rf_metrics = {
            "accuracy": round(float(accuracy_score(y_test, rf_preds)), 4),
            "f1_macro": round(float(f1_score(y_test, rf_preds, average="macro")), 4),
            "majority_baseline_acc": round(baseline_acc, 4),
            "confusion_matrix": confusion_matrix(y_test, rf_preds).tolist(),
            "train_rows": len(X_train),
            "test_rows": len(X_test),
        }

        xgb = XGBClassifier(
            n_estimators=220,
            max_depth=3,
            learning_rate=0.04,
            subsample=0.8,
            colsample_bytree=0.8,
            reg_lambda=3.0,
            random_state=42,
            eval_metric="mlogloss",
        )
        xgb.fit(X_train, y_train)
        xgb_preds = xgb.predict(X_test)
        xgb_metrics = {
            "accuracy": round(float(accuracy_score(y_test, xgb_preds)), 4),
            "f1_macro": round(float(f1_score(y_test, xgb_preds, average="macro")), 4),
            "majority_baseline_acc": round(baseline_acc, 4),
            "confusion_matrix": confusion_matrix(y_test, xgb_preds).tolist(),
            "train_rows": len(X_train),
            "test_rows": len(X_test),
        }

        print(f"Match dataset: train={len(X_train)}, test={len(X_test)}, majority_baseline={baseline_acc:.4f}")
        print("  Random Forest:     ", {k: v for k, v in rf_metrics.items() if k != "confusion_matrix"})
        print("  XGBoost Classifier:", {k: v for k, v in xgb_metrics.items() if k != "confusion_matrix"})

        use_xgb = xgb_metrics["accuracy"] >= rf_metrics["accuracy"]
        best_model = xgb if use_xgb else rf
        best_algo = "xgboost_classifier_v1" if use_xgb else "random_forest_classifier_v1"

        # Save latest rolling team snapshots & Elo for live /predict/match inference
        team_states = {}
        for t_name in set(teams.values()):
            gf, ga, sh, poss, pts, form = _team_rolling_snapshot(history[t_name])
            team_states[t_name] = {
                "snap": (gf, ga, sh, poss, pts, form),
                "elo": float(elo[t_name]),
            }

        artifact_path = ARTIFACTS_DIR / "match_classifier.joblib"
        joblib.dump(
            {
                "model": best_model,
                "algorithm": best_algo,
                "features": MATCH_FEATURES,
                "team_states": team_states,
                "metrics": {"random_forest": rf_metrics, "xgboost": xgb_metrics},
            },
            artifact_path,
        )

        db.query(ModelRun).filter(ModelRun.model_type == "match_classifier").update({"is_active": False})
        db.add(
            ModelRun(
                model_type="match_classifier",
                algorithm="random_forest_baseline",
                metrics=rf_metrics,
                artifact_path=str(artifact_path.relative_to(BASE_DIR)),
                is_active=not use_xgb,
            )
        )
        db.add(
            ModelRun(
                model_type="match_classifier",
                algorithm="xgboost_classifier_v1",
                metrics=xgb_metrics,
                artifact_path=str(artifact_path.relative_to(BASE_DIR)),
                is_active=use_xgb,
            )
        )
        db.commit()
        return {"random_forest": rf_metrics, "xgboost": xgb_metrics, "active": best_algo}
    finally:
        db.close()


if __name__ == "__main__":
    train_match_models()
