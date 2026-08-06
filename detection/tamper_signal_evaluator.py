import time
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from detection.edr import EDRSignal
from detection.laplacian import LaplacianSignal
from detection.histogram import HistogramSignal
from detection.fssm import FSSMSignal, FSSMResult
from detection.calibration import compute_calibration, CalibrationSnapshot
from detection.quadrant_edr import QuadrantEDRSignal, QuadrantEDRResult
from detection.precedence import apply_precedence_rule, PrecedenceDecision
from detection.fov_proxy import FOVProxySignal, FOVProxyResult
from detection.sensitivity_config import SensitivityConfig
from detection import feature_vector as _fv

BASE_CONFIDENCE = 0.6
HISTOGRAM_BOOST = 0.3
MAX_CONFIDENCE = 1.0

@dataclass
class TamperEvaluation:
    node_id: str
    frame_index: int
    edr: float
    laplacian_variance: float
    histogram_intersection: Optional[float]
    edr_triggered: bool
    laplacian_triggered: bool
    histogram_confirmed: bool
    triggered: bool
    confidence: float

    settings_triggered: bool = False
    settings_dev: float = 0.0

    fssm_label: Optional[str] = None

    quadrant_edr: Optional[QuadrantEDRResult] = None

    precedence: Optional[PrecedenceDecision] = None

    fov_result: Optional[FOVProxyResult] = None

    xgb_probabilities: Optional[dict] = None

    frame_enhanced: bool = False

class TamperSignalEvaluator:

    def __init__(self, node_id: str, config: SensitivityConfig,
                 calibration: Optional[CalibrationSnapshot] = None):

        self.node_id = node_id
        self.config = config
        self._edr_signal = EDRSignal(node_id)
        self._laplacian_signal = LaplacianSignal(node_id)
        self._histogram_signal = HistogramSignal(node_id)
        self._fssm_signal: Optional[FSSMSignal] = None
        self._quadrant_edr_signal: Optional[QuadrantEDRSignal] = None
        self._fov_proxy_signal: Optional[FOVProxySignal] = None
        self._calibrated = False
        if calibration is not None:
            self._fssm_signal = FSSMSignal(node_id, calibration)
            self._quadrant_edr_signal = QuadrantEDRSignal(node_id, calibration)
            self._fov_proxy_signal = FOVProxySignal(node_id, calibration)
            self._calibrated = True
        self._frame_index = 0

        from detection.xgboost_predictor import XGBoostPredictor as _XGBPredictor
        self._XGBPredictor = _XGBPredictor
        self._xgb_predictor: Optional[_XGBPredictor] = None
        self._xgb_loaded = False

    def set_calibration(self, calibration: CalibrationSnapshot) -> None:

        if self._fssm_signal is None:
            self._fssm_signal = FSSMSignal(self.node_id, calibration)
        else:
            self._fssm_signal.recalibrate(calibration)
        if self._quadrant_edr_signal is None:
            self._quadrant_edr_signal = QuadrantEDRSignal(self.node_id, calibration)
        else:
            self._quadrant_edr_signal.recalibrate(calibration)
        if self._fov_proxy_signal is None:
            self._fov_proxy_signal = FOVProxySignal(self.node_id, calibration)
        else:
            self._fov_proxy_signal.recalibrate(calibration)
        self._calibrated = True

    def evaluate(self, image: np.ndarray, now: Optional[float] = None) -> TamperEvaluation:

        if now is None:
            now = time.monotonic()

        if not self._calibrated:
            initial_snap = compute_calibration(image)
            self._fssm_signal = FSSMSignal(self.node_id, initial_snap)
            self._quadrant_edr_signal = QuadrantEDRSignal(self.node_id, initial_snap)
            self._fov_proxy_signal = FOVProxySignal(self.node_id, initial_snap)
            self._calibrated = True

        edr_result = self._edr_signal.compute(image)
        lap_result = self._laplacian_signal.compute(image)
        hist_result = self._histogram_signal.compute(image)
        fssm_result: FSSMResult = self._fssm_signal.compute(
            image, now=now,
            dev_threshold=self.config.fssm_dev_threshold,
            cv_stable_threshold=self.config.fssm_cv_stable_threshold,
            hist_shape_threshold=self.config.fssm_hist_shape_threshold,
            confirm_seconds=self.config.fssm_confirm_seconds,
        )

        quadrant_edr_result: Optional[QuadrantEDRResult] = (
            self._quadrant_edr_signal.compute(image)
            if self._quadrant_edr_signal is not None else None
        )

        fov_result: Optional[FOVProxyResult] = None
        if self._fov_proxy_signal is not None:
            fov_result = self._fov_proxy_signal.compute(
                image, now=now,
            )

            if fov_result.triggered:
                new_snap = compute_calibration(image)
                self._fssm_signal.recalibrate(new_snap)
                self._quadrant_edr_signal.recalibrate(new_snap)
                self._fov_proxy_signal.recalibrate(new_snap)

        edr_triggered = edr_result.edr < self.config.edr_threshold
        laplacian_triggered = lap_result.variance < self.config.laplacian_threshold
        settings_triggered = fssm_result.triggered

        triggered = edr_triggered or laplacian_triggered or settings_triggered

        histogram_confirmed = (
            triggered
            and hist_result.intersection is not None
            and hist_result.intersection < self.config.histogram_confirm_threshold
        )

        if triggered:
            confidence = BASE_CONFIDENCE + (HISTOGRAM_BOOST if histogram_confirmed else 0.0)
            confidence = min(confidence, MAX_CONFIDENCE)
        else:
            confidence = 0.0

        layer2_active = edr_triggered or laplacian_triggered
        fssm_active = settings_triggered
        precedence_decision: Optional[PrecedenceDecision] = None
        if layer2_active and fssm_active and quadrant_edr_result is not None:
            layer2_label = (
                "occlusion" if edr_triggered else
                "defocus" if laplacian_triggered else None
            )
            precedence_decision = apply_precedence_rule(
                quadrant_edr_result,
                layer2_label=layer2_label,
                fssm_label=fssm_result.deviation_label,
                localized_drop_threshold=self.config.precedence_localized_drop,
                intact_quadrant_threshold=self.config.precedence_intact_threshold,
                uniform_margin=self.config.precedence_uniform_margin,
            )

        evaluation = TamperEvaluation(
            node_id=self.node_id,
            frame_index=self._frame_index,
            edr=edr_result.edr,
            laplacian_variance=lap_result.variance,
            histogram_intersection=hist_result.intersection,
            edr_triggered=edr_triggered,
            laplacian_triggered=laplacian_triggered,
            histogram_confirmed=histogram_confirmed,
            settings_triggered=settings_triggered,
            settings_dev=fssm_result.max_dev,
            fssm_label=fssm_result.deviation_label if settings_triggered else None,
            quadrant_edr=quadrant_edr_result,
            precedence=precedence_decision,
            fov_result=fov_result,
            triggered=triggered,
            confidence=confidence,
        )

        if not self._xgb_loaded:
            self._xgb_predictor = self._XGBPredictor.load()
            self._xgb_loaded = True

        if triggered and self._xgb_predictor is not None:
            evaluation.xgb_probabilities = self._xgb_predictor.predict_proba(evaluation)

        self._frame_index += 1
        return evaluation
