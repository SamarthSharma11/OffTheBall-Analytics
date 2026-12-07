"""Train and evaluate Module A — Transfer Value Predictor (Linear Regression baseline vs XGBoost Regressor)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import joinedload
from xgboost import XGBRegressor

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from api.db import ModelRun, Player, PlayerSeasonStat, SessionLocal, Transfer, init_db  # noqa: E402

ARTIFACTS_DIR = BASE_DIR / "models" / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

NUMERIC_FEATURES = [
    "age",
    "minutes_played",
    "goals",
    "assists",
    "xg",
    "xa",
    "shots",
    "passes_completed",
    "dribbles_completed",
    "tackles",
    "interceptions",
    "goals_p90",
    "assists_p90",
    "xg_p90",
    "xa_p90",
    "shots_p90",
    "passes_p90",
    "tackles_p90",
    "interceptions_p90",
]
CATEGORICAL_FEATURES = ["position"]


def compute_age(dob: date | None, season: str) -> float:
    if not dob:
        return 25.0
    try:
        start_year = int(season.split("-")[0])
        ref = date(start_year, 12, 31)
        return max(16.0, min(42.0, (ref - dob).days / 365.25))
    except Exception:
        return 25.0


def build_feature_row(stat: PlayerSeasonStat, player: Player) -> Dict[str, Any]:
    mins = max(float(stat.minutes_played or 0), 1.0)
    per90 = 90.0 / mins
    xg = float(stat.xg) if stat.xg is not None else float(stat.goals) * 0.85
    xa = float(stat.xa) if stat.xa is not None else float(stat.assists) * 0.85
    shots = float(stat.shots) if stat.shots is not None else float(stat.goals) * 5.0
    passes = float(stat.passes_completed) if stat.passes_completed is not None else mins * 0.4
    dribbles = float(stat.dribbles_completed) if stat.dribbles_completed is not None else 0.0
    tackles = float(stat.tackles) if stat.tackles is not None else 0.0
    interceptions = float(stat.interceptions) if stat.interceptions is not None else 0.0

    return {
        "age": compute_age(player.date_of_birth, stat.season),
        "minutes_played": float(stat.minutes_played or 0),
        "goals": float(stat.goals or 0),
        "assists": float(stat.assists or 0),
        "xg": xg,
        "xa": xa,
        "shots": shots,
        "passes_completed": passes,
        "dribbles_completed": dribbles,
        "tackles": tackles,
        "interceptions": interceptions,
        "goals_p90": float(stat.goals or 0) * per90,
        "assists_p90": float(stat.assists or 0) * per90,
        "xg_p90": xg * per90,
        "xa_p90": xa * per90,
        "shots_p90": shots * per90,
        "passes_p90": passes * per90,
        "tackles_p90": tackles * per90,
        "interceptions_p90": interceptions * per90,
        "position": player.position or "MID",
    }


def _evaluate(y_true_log: np.ndarray, y_pred_log: np.ndarray) -> dict:
    y_true_eur = np.expm1(y_true_log)
    y_pred_eur = np.clip(np.expm1(y_pred_log), 100_000.0, None)
    rmse_eur = float(np.sqrt(mean_squared_error(y_true_eur, y_pred_eur)))
    mae_eur = float(mean_absolute_error(y_true_eur, y_pred_eur))
    r2_log = float(r2_score(y_true_log, y_pred_log))
    r2_eur = float(r2_score(y_true_eur, y_pred_eur))
    return {
        "rmse_eur": round(rmse_eur, 2),
        "rmse_m": round(rmse_eur / 1e6, 2),
        "mae_eur": round(mae_eur, 2),
        "mae_m": round(mae_eur / 1e6, 2),
        "r2_log": round(r2_log, 4),
        "r2_eur": round(r2_eur, 4),
    }


def train_value_models() -> dict:
    init_db()
    db = SessionLocal()
    try:
        rows: List[Dict[str, Any]] = []
        transfers = db.query(Transfer).all()
        transfer_map = {(t.player_id, t.season): t.market_value_eur for t in transfers}
        latest_transfer: dict[str, float] = {}
        for t in sorted(transfers, key=lambda x: x.season):
            latest_transfer[t.player_id] = t.market_value_eur

        stats = db.query(PlayerSeasonStat).options(joinedload(PlayerSeasonStat.player)).all()
        for s in stats:
            if s.minutes_played < 270:
                continue
            val = transfer_map.get((s.player_id, s.season))
            if val is None and s.season >= "2024-25":
                val = latest_transfer.get(s.player_id)
            if not val or val < 100_000:
                continue
            feat = build_feature_row(s, s.player)
            feat["target_eur"] = float(val)
            rows.append(feat)

        df = pd.DataFrame(rows)
        print(f"Value model dataset size: {len(df)} player-seasons")
        if len(df) < 50:
            raise RuntimeError("Insufficient matched player valuation rows for training")

        X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
        y_log = np.log1p(df["target_eur"].to_numpy())

        X_train, X_test, y_train, y_test = train_test_split(
            X, y_log, test_size=0.2, random_state=42, stratify=df["position"]
        )

        preprocessor = ColumnTransformer(
            transformers=[
                (
                    "num",
                    Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]),
                    NUMERIC_FEATURES,
                ),
                ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
            ]
        )

        ridge_pipe = Pipeline(
            [
                ("prep", preprocessor),
                ("model", Ridge(alpha=5.0)),
            ]
        )
        ridge_pipe.fit(X_train, y_train)
        ridge_metrics = _evaluate(y_test, ridge_pipe.predict(X_test))

        xgb_pipe = Pipeline(
            [
                ("prep", preprocessor),
                (
                    "model",
                    XGBRegressor(
                        n_estimators=280,
                        max_depth=4,
                        learning_rate=0.05,
                        subsample=0.85,
                        colsample_bytree=0.85,
                        reg_lambda=2.0,
                        random_state=42,
                    ),
                ),
            ]
        )
        xgb_pipe.fit(X_train, y_train)
        xgb_metrics = _evaluate(y_test, xgb_pipe.predict(X_test))

        print("  Linear/Ridge baseline:", ridge_metrics)
        print("  XGBoost Regressor:    ", xgb_metrics)

        use_xgb = xgb_metrics["r2_eur"] >= ridge_metrics["r2_eur"]
        best_pipe = xgb_pipe if use_xgb else ridge_pipe
        best_algo = "xgboost_regressor_v1" if use_xgb else "ridge_regressor_v1"

        artifact_path = ARTIFACTS_DIR / "value_regressor.joblib"
        joblib.dump(
            {
                "pipeline": best_pipe,
                "algorithm": best_algo,
                "numeric_features": NUMERIC_FEATURES,
                "categorical_features": CATEGORICAL_FEATURES,
                "metrics": {"linear_baseline": ridge_metrics, "xgboost": xgb_metrics},
                "train_size": len(X_train),
                "test_size": len(X_test),
            },
            artifact_path,
        )

        # Log runs in model_runs
        db.query(ModelRun).filter(ModelRun.model_type == "value_regressor").update({"is_active": False})
        db.add(
            ModelRun(
                model_type="value_regressor",
                algorithm="ridge_linear_baseline",
                metrics={**ridge_metrics, "train_rows": len(X_train), "test_rows": len(X_test)},
                artifact_path=str(artifact_path.relative_to(BASE_DIR)),
                is_active=not use_xgb,
            )
        )
        db.add(
            ModelRun(
                model_type="value_regressor",
                algorithm="xgboost_regressor_v1",
                metrics={**xgb_metrics, "train_rows": len(X_train), "test_rows": len(X_test)},
                artifact_path=str(artifact_path.relative_to(BASE_DIR)),
                is_active=use_xgb,
            )
        )
        db.commit()
        return {"linear_baseline": ridge_metrics, "xgboost": xgb_metrics, "active": best_algo}
    finally:
        db.close()


if __name__ == "__main__":
    train_value_models()
