from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

import numpy as np

from detection.feature_vector import IDX_TO_LABEL, N_FEATURES, extract
from detection.tamper_signal_evaluator import TamperEvaluation

log = logging.getLogger(__name__)

import pickle
import warnings

_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
_JSON_PATH = _MODELS_DIR / "tamperguard_xgboost.json"
_SCALER_PATH = _MODELS_DIR / "tamperguard_scaler.pkl"
_LABEL_MAP_PATH = _MODELS_DIR / "tamperguard_label_map.pkl"

MIN_REPORT_PROBABILITY = 0.40

class XGBoostPredictor:

    def __init__(self, _model, _scaler, _labels):
        self._backend = "xgboost"
        self._model = _model
        self._scaler = _scaler
        self._labels = _labels

    @classmethod
    def load(cls) -> Optional["XGBoostPredictor"]:
        try:
            import xgboost as xgb
            model = xgb.XGBClassifier()
            model.load_model(str(_JSON_PATH))
            
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=UserWarning)
                with open(str(_SCALER_PATH), "rb") as f:
                    scaler = pickle.load(f)


            with open(str(_LABEL_MAP_PATH), "rb") as f:
                label_map = pickle.load(f)
                
            labels = [label_map[i] for i in sorted(label_map)]
            
            log.info("XGBoostPredictor: loaded XGBoost JSON model and scaler")
            return cls(model, scaler, labels)
        except Exception as e:
            log.warning("XGBoost load failed (%s) — CLASSICAL_ONLY mode", e)
            return None

    def predict_proba(
        self,
        evaluation: TamperEvaluation,
    ) -> Optional[dict[str, float]]:

        try:
            vec = extract(evaluation).reshape(1, N_FEATURES)
            return self.predict_proba_vector(vec)
        except Exception as e:
            log.warning("XGBoostPredictor.predict_proba failed: %s", e)
            return None

    def predict_proba_vector(
        self,
        vec: np.ndarray,
    ) -> Optional[dict[str, float]]:

        try:
            if vec.ndim == 1:
                vec = vec.reshape(1, N_FEATURES)
            return self._run(vec)
        except Exception as e:
            log.warning("XGBoostPredictor.predict_proba_vector failed: %s", e)
            return None

    def _run(self, vec: np.ndarray) -> dict[str, float]:
        # The trained model expects 8 features, but the live extractor provides 15.
        # Subset to the 8 exact features: edr, laplacian, hist, fov_match, fov_skips, 
        # fssm_fg, fssm_bg, fov_trig.
        subset_vec = vec[:, [0, 1, 2, 3, 4, 9, 10, 7]]
        
        # Suppress scikit-learn scaler warnings about missing feature names
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            scaled_vec = self._scaler.transform(subset_vec)
            
        proba = self._model.predict_proba(scaled_vec)[0].tolist()

        n = len(self._labels)
        while len(proba) < n:
            proba.append(0.0)
        return {label: float(p) for label, p in zip(self._labels, proba[:n])}

    def top1(self, proba: dict[str, float]) -> tuple[str, float]:

        if not proba:
            return ("UNKNOWN", 0.0)
        best = max(proba, key=lambda k: proba[k])
        return (best, proba[best])

    def agreement(
        self,
        proba: dict[str, float],
        fssm_label: Optional[str],
    ) -> bool:

        if not fssm_label or not proba:
            return False
        top_class, _ = self.top1(proba)
        return top_class == fssm_label

    def format_alert_note(
        self,
        proba: dict[str, float],
        fssm_label: Optional[str],
    ) -> str:

        if not proba:
            return ""
        top_class, top_p = self.top1(proba)
        if top_p < MIN_REPORT_PROBABILITY:
            return "(model inconclusive)"
        pct = int(round(top_p * 100))
        if fssm_label and top_class == fssm_label:
            return f"(model: {pct}% {top_class})"
        if fssm_label:
            return f"(FSSM: {fssm_label}, model: {pct}% {top_class})"
        return f"(model: {pct}% {top_class})"
