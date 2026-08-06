from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.feature_vector import (
    FEATURE_NAMES,
    IDX_TO_LABEL,
    LABEL_TO_IDX,
    N_FEATURES,
    extract,
    extract_batch,
)
from detection.tamper_signal_evaluator import TamperEvaluation

def _minimal_evaluation(**kwargs) -> TamperEvaluation:

    defaults = dict(
        node_id="test",
        frame_index=0,
        edr=0.5,
        laplacian_variance=3000.0,
        histogram_intersection=0.85,
        edr_triggered=False,
        laplacian_triggered=False,
        histogram_confirmed=False,
        triggered=False,
        confidence=0.0,
    )
    defaults.update(kwargs)
    return TamperEvaluation(**defaults)

class TestFeatureVectorShape:
    def test_extract_returns_correct_shape(self):
        ev = _minimal_evaluation()
        vec = extract(ev)
        assert vec.shape == (N_FEATURES,)
        assert vec.dtype == np.float32

    def test_extract_batch_returns_correct_shape(self):
        evs = [_minimal_evaluation() for _ in range(5)]
        batch = extract_batch(evs)
        assert batch.shape == (5, N_FEATURES)

    def test_n_features_matches_feature_names(self):
        assert N_FEATURES == len(FEATURE_NAMES)

class TestFeatureVectorBounds:
    def test_all_values_clipped_to_minus1_plus1(self):
        ev = _minimal_evaluation(edr=999.0, laplacian_variance=1e9)
        vec = extract(ev)
        assert vec.min() >= -1.0 - 1e-6
        assert vec.max() <= 1.0 + 1e-6

    def test_no_nan_in_output(self):
        ev = _minimal_evaluation()
        vec = extract(ev)
        assert not np.any(np.isnan(vec))

    def test_no_inf_in_output(self):
        ev = _minimal_evaluation()
        vec = extract(ev)
        assert not np.any(np.isinf(vec))

class TestFeatureVectorWithNoneFields:
    def test_none_quadrant_edr_gives_zeros(self):
        ev = _minimal_evaluation(quadrant_edr=None)
        vec = extract(ev)

        assert all(vec[i] == pytest.approx(0.0) for i in range(4))

    def test_none_fov_result_gives_zero_match_ratio(self):
        ev = _minimal_evaluation(fov_result=None)
        vec = extract(ev)
        assert vec[7] == pytest.approx(0.0)
        assert vec[8] == pytest.approx(1.0)

    def test_none_histogram_intersection_handled(self):
        ev = _minimal_evaluation(histogram_intersection=None)
        vec = extract(ev)

        assert not np.isnan(vec[6])

    def test_fully_untriggered_evaluation_is_safe(self):
        ev = _minimal_evaluation(
            edr_triggered=False,
            laplacian_triggered=False,
            settings_triggered=False,
            triggered=False,
            fssm_label=None,
            quadrant_edr=None,
            fov_result=None,
            xgb_probabilities=None,
        )
        vec = extract(ev)
        assert vec.shape == (N_FEATURES,)
        assert not np.any(np.isnan(vec))

class TestLabelMapping:
    def test_label_to_idx_and_idx_to_label_are_inverses(self):
        for label, idx in LABEL_TO_IDX.items():
            assert IDX_TO_LABEL[idx] == label

    def test_all_six_classes_present(self):
        expected = {
            "PHYSICAL_OCCLUSION", "DEFOCUS", "BRIGHTNESS_CHANGE",
            "CONTRAST_CHANGE", "EXPOSURE_GAMMA_CHANGE", "FOV_ZOOM_CHANGE"
        }
        assert set(LABEL_TO_IDX.keys()) == expected

    def test_indices_are_contiguous_from_zero(self):
        indices = sorted(IDX_TO_LABEL.keys())
        assert indices == list(range(len(indices)))
