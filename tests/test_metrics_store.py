from __future__ import annotations

import math
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.stores import MetricsStore

class TestFSSMConfusionMatrix:
    def test_single_prediction_appears_in_matrix(self):
        ms = MetricsStore()
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "BRIGHTNESS_CHANGE")
        cm = ms.get_fssm_confusion_matrix()
        assert cm["BRIGHTNESS_CHANGE"]["BRIGHTNESS_CHANGE"] == 1

    def test_none_predicted_maps_to_NO_FSSM_row(self):
        ms = MetricsStore()
        ms.record_fssm_prediction(None, "BRIGHTNESS_CHANGE")
        cm = ms.get_fssm_confusion_matrix()
        assert "NO_FSSM" in cm
        assert cm["NO_FSSM"]["BRIGHTNESS_CHANGE"] == 1

    def test_none_ground_truth_maps_to_unknown_column(self):
        ms = MetricsStore()
        ms.record_fssm_prediction("CONTRAST_CHANGE", None)
        cm = ms.get_fssm_confusion_matrix()
        assert cm["CONTRAST_CHANGE"]["unknown"] == 1

    def test_multiple_predictions_accumulate(self):
        ms = MetricsStore()
        for _ in range(3):
            ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "BRIGHTNESS_CHANGE")
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "CONTRAST_CHANGE")
        cm = ms.get_fssm_confusion_matrix()
        assert cm["BRIGHTNESS_CHANGE"]["BRIGHTNESS_CHANGE"] == 3
        assert cm["BRIGHTNESS_CHANGE"]["CONTRAST_CHANGE"] == 1

    def test_different_predicted_labels_are_separate_rows(self):
        ms = MetricsStore()
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "BRIGHTNESS_CHANGE")
        ms.record_fssm_prediction("CONTRAST_CHANGE", "CONTRAST_CHANGE")
        cm = ms.get_fssm_confusion_matrix()
        assert "BRIGHTNESS_CHANGE" in cm
        assert "CONTRAST_CHANGE" in cm
        assert len(cm) == 2

    def test_get_returns_copy_not_reference(self):

        ms = MetricsStore()
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "gt")
        cm = ms.get_fssm_confusion_matrix()
        cm["BRIGHTNESS_CHANGE"]["injected"] = 999
        cm2 = ms.get_fssm_confusion_matrix()
        assert "injected" not in cm2.get("BRIGHTNESS_CHANGE", {})

class TestOcclusionRecall:
    def test_major_occlusion_tp_increments(self):
        ms = MetricsStore(major_coverage_threshold=0.50)
        ms.record_occlusion_event(detected=True, coverage_fraction=0.70)
        recall = ms.get_occlusion_recall()
        assert recall["major"]["TP"] == 1
        assert recall["major"]["FN"] == 0
        assert recall["minor"]["TP"] == 0

    def test_minor_occlusion_tp_increments(self):
        ms = MetricsStore(major_coverage_threshold=0.50)
        ms.record_occlusion_event(detected=True, coverage_fraction=0.30)
        recall = ms.get_occlusion_recall()
        assert recall["minor"]["TP"] == 1
        assert recall["major"]["TP"] == 0

    def test_fn_increments_on_missed_detection(self):
        ms = MetricsStore()
        ms.record_occlusion_event(detected=False, coverage_fraction=0.80)
        recall = ms.get_occlusion_recall()
        assert recall["major"]["FN"] == 1
        assert recall["major"]["TP"] == 0

    def test_recall_computed_correctly(self):
        ms = MetricsStore()

        for _ in range(3):
            ms.record_occlusion_event(detected=True, coverage_fraction=0.80)
        ms.record_occlusion_event(detected=False, coverage_fraction=0.80)
        recall = ms.get_occlusion_recall()
        assert abs(recall["major"]["recall"] - 0.75) < 1e-9

    def test_recall_is_nan_when_no_events(self):
        ms = MetricsStore()
        recall = ms.get_occlusion_recall()
        assert math.isnan(recall["major"]["recall"])
        assert math.isnan(recall["minor"]["recall"])

    def test_major_and_minor_reported_separately(self):
        ms = MetricsStore(major_coverage_threshold=0.50)
        ms.record_occlusion_event(detected=True, coverage_fraction=0.80)
        ms.record_occlusion_event(detected=False, coverage_fraction=0.20)
        recall = ms.get_occlusion_recall()
        assert recall["major"]["TP"] == 1
        assert recall["major"]["FN"] == 0
        assert recall["minor"]["TP"] == 0
        assert recall["minor"]["FN"] == 1

    def test_at_threshold_boundary_counts_as_major(self):

        ms = MetricsStore(major_coverage_threshold=0.50)
        ms.record_occlusion_event(detected=True, coverage_fraction=0.50)
        recall = ms.get_occlusion_recall()
        assert recall["major"]["TP"] == 1
        assert recall["minor"]["TP"] == 0

class TestMetricsReset:
    def test_reset_clears_confusion_matrix(self):
        ms = MetricsStore()
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "gt")
        ms.reset()
        assert ms.get_fssm_confusion_matrix() == {}

    def test_reset_clears_occlusion_recall(self):
        ms = MetricsStore()
        ms.record_occlusion_event(detected=True, coverage_fraction=0.80)
        ms.reset()
        recall = ms.get_occlusion_recall()
        assert recall["major"]["TP"] == 0
        assert math.isnan(recall["major"]["recall"])

class TestMetricsSnapshot:
    def test_snapshot_contains_both_tables(self):
        ms = MetricsStore()
        snap = ms.snapshot()
        assert "fssm_confusion_matrix" in snap
        assert "occlusion_recall" in snap

    def test_snapshot_reflects_accumulated_data(self):
        ms = MetricsStore()
        ms.record_fssm_prediction("BRIGHTNESS_CHANGE", "BRIGHTNESS_CHANGE")
        ms.record_occlusion_event(detected=True, coverage_fraction=0.80)
        snap = ms.snapshot()
        assert snap["fssm_confusion_matrix"]["BRIGHTNESS_CHANGE"]["BRIGHTNESS_CHANGE"] == 1
        assert snap["occlusion_recall"]["major"]["TP"] == 1

class TestMetricsThreadSafety:
    def test_concurrent_fssm_writes_do_not_corrupt(self):
        ms = MetricsStore()
        errors = []

        def write(label: str):
            try:
                for _ in range(50):
                    ms.record_fssm_prediction(label, "gt")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=write, args=(f"LABEL_{i}",)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Thread-safety errors: {errors}"
        cm = ms.get_fssm_confusion_matrix()
        total = sum(
            count
            for row in cm.values()
            for count in row.values()
        )
        assert total == 250

    def test_concurrent_occlusion_writes_do_not_corrupt(self):
        ms = MetricsStore()
        errors = []

        def write():
            try:
                for _ in range(40):
                    ms.record_occlusion_event(detected=True, coverage_fraction=0.80)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=write) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        recall = ms.get_occlusion_recall()
        assert recall["major"]["TP"] == 160
