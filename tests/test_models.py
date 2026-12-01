"""Model validation tests ensuring trained artifacts exist and outperform baselines."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from models.train_match_model import MATCH_FEATURES
from models.train_value_model import CATEGORICAL_FEATURES, NUMERIC_FEATURES

ARTIFACTS = Path(__file__).resolve().parent.parent / "models" / "artifacts"


def test_value_model_artifact_beats_baseline():
    bundle = joblib.load(ARTIFACTS / "value_regressor.joblib")
    metrics = bundle["metrics"]
    assert metrics["xgboost"]["r2_log"] > metrics["linear_baseline"]["r2_log"]
    assert metrics["xgboost"]["r2_log"] > 0.50

    sample = pd.DataFrame(
        [
            {
                "age": 23.0,
                "minutes_played": 2800.0,
                "goals": 18.0,
                "assists": 9.0,
                "xg": 16.2,
                "xa": 7.8,
                "shots": 95.0,
                "passes_completed": 1150.0,
                "dribbles_completed": 55.0,
                "tackles": 32.0,
                "interceptions": 18.0,
                "goals_p90": 0.58,
                "assists_p90": 0.29,
                "xg_p90": 0.52,
                "xa_p90": 0.25,
                "shots_p90": 3.05,
                "passes_p90": 37.0,
                "tackles_p90": 1.03,
                "interceptions_p90": 0.58,
                "position": "FWD",
            }
        ]
    )[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    pred_eur = float(np.expm1(bundle["pipeline"].predict(sample)[0]))
    assert 5_000_000 < pred_eur < 250_000_000


def test_match_model_beats_majority_baseline():
    bundle = joblib.load(ARTIFACTS / "match_classifier.joblib")
    xgb_m = bundle["metrics"]["xgboost"]
    assert xgb_m["accuracy"] > xgb_m["majority_baseline_acc"]
    assert "Arsenal" in bundle["team_states"]

    sample = pd.DataFrame(
        [{f: 1.5 if "gf" in f or "pts" in f else 1500.0 if "elo" in f else 12.0 if "shots" in f else 50.0 if "poss" in f else 0.0 for f in MATCH_FEATURES}]
    )[MATCH_FEATURES]
    probs = bundle["model"].predict_proba(sample)[0]
    assert len(probs) == 3
    assert abs(sum(probs) - 1.0) < 1e-4


def test_scouting_cluster_artifact():
    bundle = joblib.load(ARTIFACTS / "scouting_cluster.joblib")
    assert len(bundle["cluster_meta"]) >= 5
    assert max(bundle["silhouette_sweep"].values()) > 0.15
