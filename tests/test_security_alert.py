import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.tamper_signal_evaluator import TamperEvaluation
from state.security_alert import infer_tamper_type_from_evaluation

def _eval(edr_triggered=False, laplacian_triggered=False, settings_triggered=False, triggered=True):
    return TamperEvaluation(
        node_id="n", frame_index=0, edr=0.1, laplacian_variance=100.0,
        histogram_intersection=0.5, edr_triggered=edr_triggered,
        laplacian_triggered=laplacian_triggered, histogram_confirmed=False,
        triggered=triggered, confidence=0.6,
        settings_triggered=settings_triggered, settings_dev=0.4 if settings_triggered else 0.0,
    )

def test_edr_triggered_infers_occlusion():
    assert infer_tamper_type_from_evaluation(_eval(edr_triggered=True)) == "occlusion"

def test_laplacian_triggered_infers_defocus():
    assert infer_tamper_type_from_evaluation(_eval(laplacian_triggered=True)) == "defocus"

def test_settings_triggered_infers_image_settings():

    assert infer_tamper_type_from_evaluation(_eval(settings_triggered=True)) == "image_settings"

def test_occlusion_takes_precedence_over_defocus_and_settings():
    ev = _eval(edr_triggered=True, laplacian_triggered=True, settings_triggered=True)
    assert infer_tamper_type_from_evaluation(ev) == "occlusion"

def test_defocus_takes_precedence_over_settings():
    ev = _eval(laplacian_triggered=True, settings_triggered=True)
    assert infer_tamper_type_from_evaluation(ev) == "defocus"

def test_not_triggered_raises():
    with pytest.raises(ValueError):
        infer_tamper_type_from_evaluation(_eval(triggered=False))
