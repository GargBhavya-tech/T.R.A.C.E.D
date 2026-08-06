from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from detection.precedence import (
    apply_precedence_rule,
    PrecedenceDecision,
    LOCALIZED,
    UNIFORM,
    AMBIGUOUS,
    LOCALIZED_DROP_THRESHOLD,
    INTACT_QUADRANT_THRESHOLD,
    UNIFORM_MARGIN,
)
from detection.quadrant_edr import QuadrantEDRResult

def _result(drops: list) -> QuadrantEDRResult:

    n = len(drops)
    return QuadrantEDRResult(
        node_id="test",
        frame_index=0,
        live_edrs=[0.1] * n,
        quadrant_drops=drops,
        weighted_drop=sum(drops) / n,
        max_drop=max(drops),
        min_drop=min(drops),
        weights=[1.0 / n] * n,
        has_usable_quadrants=True,
    )

class TestLocalized:
    def test_one_quadrant_heavily_dropped_rest_intact(self):

        result = _result([0.60, 0.02, 0.01, 0.03])
        dec = apply_precedence_rule(result, layer2_label="occlusion", fssm_label="BRIGHTNESS_CHANGE")
        assert dec.decision == LOCALIZED
        assert dec.leading_label == "occlusion"
        assert dec.secondary_label is None

    def test_two_quadrants_heavily_dropped_two_intact(self):

        result = _result([0.50, 0.55, 0.03, 0.02])
        dec = apply_precedence_rule(result, layer2_label="defocus", fssm_label="CONTRAST_CHANGE")
        assert dec.decision == LOCALIZED
        assert dec.leading_label == "defocus"

    def test_localized_uses_provided_layer2_label(self):

        result = _result([0.70, 0.01, 0.01, 0.01])
        dec = apply_precedence_rule(result, layer2_label="defocus", fssm_label="BRIGHTNESS_CHANGE")
        assert dec.leading_label == "defocus"

    def test_localized_threshold_override(self):

        result = _result([0.25, 0.02, 0.01, 0.03])
        dec_default = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec_default.decision != LOCALIZED

        dec_override = apply_precedence_rule(
            result, "occlusion", "BRIGHTNESS_CHANGE",
            localized_drop_threshold=0.20,
        )
        assert dec_override.decision == LOCALIZED

class TestUniform:
    def test_all_drops_identical_is_uniform(self):

        result = _result([0.35, 0.35, 0.35, 0.35])
        dec = apply_precedence_rule(result, layer2_label="occlusion", fssm_label="BRIGHTNESS_CHANGE")
        assert dec.decision == UNIFORM
        assert dec.leading_label == "BRIGHTNESS_CHANGE"

    def test_drops_within_margin_is_uniform(self):

        result = _result([0.30, 0.34, 0.38, 0.44])

        dec = apply_precedence_rule(result, "occlusion", "EXPOSURE_GAMMA_CHANGE")
        assert dec.decision == UNIFORM
        assert dec.leading_label == "EXPOSURE_GAMMA_CHANGE"
        assert dec.secondary_label is None

    def test_uniform_uses_provided_fssm_label(self):
        result = _result([0.40, 0.42, 0.41, 0.40])
        dec = apply_precedence_rule(result, "occlusion", "CONTRAST_CHANGE")
        assert dec.leading_label == "CONTRAST_CHANGE"

    def test_uniform_margin_override(self):

        result = _result([0.20, 0.25, 0.30, 0.40])
        dec_default = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec_default.decision != UNIFORM

        dec_override = apply_precedence_rule(
            result, "occlusion", "BRIGHTNESS_CHANGE",
            uniform_margin=0.25,
        )
        assert dec_override.decision == UNIFORM

    def test_uniform_at_exact_margin_boundary(self):

        result = _result([0.25, 0.30, 0.35, 0.40])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec.decision == UNIFORM

class TestAmbiguous:
    def test_three_heavy_one_moderate_is_ambiguous(self):

        result = _result([0.60, 0.60, 0.60, 0.25])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec.decision == AMBIGUOUS
        assert dec.leading_label == "occlusion"
        assert dec.secondary_label == "BRIGHTNESS_CHANGE"

    def test_ambiguous_alert_note_includes_both_labels(self):
        result = _result([0.60, 0.60, 0.60, 0.25])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert "occlusion" in dec.alert_note
        assert "BRIGHTNESS_CHANGE" in dec.alert_note

    def test_ambiguous_has_secondary_label(self):
        result = _result([0.60, 0.60, 0.60, 0.25])
        dec = apply_precedence_rule(result, "defocus", "CONTRAST_CHANGE")
        assert dec.secondary_label == "CONTRAST_CHANGE"

    def test_no_heavily_dropped_no_uniform_is_ambiguous(self):

        result = _result([0.15, 0.20, 0.25, 0.40])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec.decision == AMBIGUOUS

class TestEdgeCases:
    def test_empty_drops_returns_ambiguous(self):

        result = QuadrantEDRResult(
            node_id="test", frame_index=0,
            live_edrs=[], quadrant_drops=[],
            weighted_drop=0.0, max_drop=0.0, min_drop=0.0,
            weights=[], has_usable_quadrants=False,
        )
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec.decision == AMBIGUOUS

    def test_single_quadrant_drop_above_threshold_no_intact_peer(self):

        result = _result([0.70])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")

        assert dec.decision == UNIFORM

    def test_none_layer2_label_fallback(self):

        result = _result([0.60, 0.02, 0.01, 0.03])
        dec = apply_precedence_rule(result, layer2_label=None, fssm_label="BRIGHTNESS_CHANGE")
        assert dec.decision == LOCALIZED
        assert dec.leading_label == "occlusion"

    def test_none_fssm_label_fallback(self):

        result = _result([0.40, 0.41, 0.40, 0.42])
        dec = apply_precedence_rule(result, "occlusion", fssm_label=None)
        assert dec.decision == UNIFORM
        assert dec.leading_label == "settings_change"

    def test_localized_check_requires_both_sides(self):

        result = _result([0.55, 0.60, 0.58, 0.52])
        dec = apply_precedence_rule(result, "occlusion", "BRIGHTNESS_CHANGE")
        assert dec.decision != LOCALIZED
