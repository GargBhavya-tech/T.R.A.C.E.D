from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

import numpy as np

from detection.feature_vector import IDX_TO_LABEL, N_FEATURES, extract
from detection.tamper_signal_evaluator import TamperEvaluation

log = logging.getLogger(__name__)

_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"
_UBJ_PATH = _MODELS_DIR / "tamperguard_classifier.ubj"
_SO_PATH = _MODELS_DIR / "tamperguard_classifier.so"

MIN_REPORT_PROBABILITY = 0.40

class XGBoostPredictor:

    def __init__(self, _backend: str, _model):
        self._backend = _backend
        self._model = _model
        self._labels = [IDX_TO_LABEL[i] for i in sorted(IDX_TO_LABEL)]

    @classmethod
    def load(cls) -> Optional["XGBoostPredictor"]:

        if _SO_PATH.exists():
            try:
                import tl2cgen
                predictor = tl2cgen.Predictor(str(_SO_PATH))
                log.info("XGBoostPredictor: loaded TL2cgen binary %s", _SO_PATH)
                return cls("tl2cgen", predictor)
            except Exception as e:
                log.warning("TL2cgen load failed (%s) — falling back to XGBoost Python", e)

        if _UBJ_PATH.exists():
            try:
                import xgboost as xgb
                model = xgb.XGBClassifier()
                model.load_model(str(_UBJ_PATH))
                log.info("XGBoostPredictor: loaded XGBoost model %s", _UBJ_PATH)
                return cls("xgboost", model)
            except Exception as e:
                log.warning("XGBoost load failed (%s) — CLASSICAL_ONLY mode", e)

        log.info("XGBoostPredictor: no model file found — running in CLASSICAL_ONLY mode")
        return None

    def predict_proba(
        self,
        evaluation: TamperEvaluation,
    ) -> Optional[dict[str, float]]:

        try:
            vec = extract(evaluation).reshape(1, N_FEATURES)
            return self._run(vec)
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
        if self._backend == "tl2cgen":
            import tl2cgen
            dmat = tl2cgen.DMatrix(vec)
            raw = self._model.predict(dmat)
            proba = raw[0].tolist()
        else:
            proba = self._model.predict_proba(vec)[0].tolist()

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
