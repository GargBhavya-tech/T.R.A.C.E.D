import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.cnn_fusion import FusionOutcome, resolve

IDX_TO_LABEL = {0: "none", 1: "occlusion", 2: "defocus"}

def test_no_cnn_available_falls_back_to_classical_only():
    result = resolve(cnn_result=None, idx_to_label=IDX_TO_LABEL)
    assert result.outcome == FusionOutcome.CLASSICAL_ONLY
    assert result.cnn_predicted_class is None

def test_cnn_agrees_with_occlusion_produces_alarm():
    cnn_result = {"predicted_class_idx": 1, "probs": [0.05, 0.90, 0.05]}
    result = resolve(cnn_result, IDX_TO_LABEL)
    assert result.outcome == FusionOutcome.ALARM
    assert result.cnn_predicted_class == "occlusion"
    assert result.cnn_confidence == 0.90

def test_cnn_agrees_with_defocus_produces_alarm():
    cnn_result = {"predicted_class_idx": 2, "probs": [0.1, 0.1, 0.8]}
    result = resolve(cnn_result, IDX_TO_LABEL)
    assert result.outcome == FusionOutcome.ALARM
    assert result.cnn_predicted_class == "defocus"

def test_cnn_disagrees_produces_veto_not_override():

    cnn_result = {"predicted_class_idx": 0, "probs": [0.85, 0.10, 0.05]}
    result = resolve(cnn_result, IDX_TO_LABEL)
    assert result.outcome == FusionOutcome.CNN_VETOED
    assert result.cnn_predicted_class == "none"
    assert result.cnn_confidence == 0.85

def test_confidence_reported_is_for_the_predicted_class_not_argmax_of_something_else():
    cnn_result = {"predicted_class_idx": 1, "probs": [0.3, 0.4, 0.3]}
    result = resolve(cnn_result, IDX_TO_LABEL)
    assert result.cnn_confidence == 0.4
