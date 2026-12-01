"""Singleton loader for serialized ML artifacts (.joblib)."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import joblib

BASE_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = BASE_DIR / "models" / "artifacts"


class ModelRegistry:
    def __init__(self) -> None:
        self.value_bundle: Optional[Dict[str, Any]] = None
        self.match_bundle: Optional[Dict[str, Any]] = None
        self.scout_bundle: Optional[Dict[str, Any]] = None

    def load_all(self) -> None:
        val_p = ARTIFACTS_DIR / "value_regressor.joblib"
        mat_p = ARTIFACTS_DIR / "match_classifier.joblib"
        sct_p = ARTIFACTS_DIR / "scouting_cluster.joblib"

        if val_p.exists():
            self.value_bundle = joblib.load(val_p)
        if mat_p.exists():
            self.match_bundle = joblib.load(mat_p)
        if sct_p.exists():
            self.scout_bundle = joblib.load(sct_p)

    def ensure_loaded(self) -> None:
        if self.value_bundle is None or self.match_bundle is None or self.scout_bundle is None:
            self.load_all()

    def loaded_names(self) -> list[str]:
        names = []
        if self.value_bundle:
            names.append(self.value_bundle.get("algorithm", "value_regressor"))
        if self.match_bundle:
            names.append(self.match_bundle.get("algorithm", "match_classifier"))
        if self.scout_bundle:
            names.append("kmeans_cosine_v1")
        return names


registry = ModelRegistry()
