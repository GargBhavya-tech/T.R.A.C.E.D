import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.confidence_tiers import Tier, TierInputs, assign_tier

def test_partial_occlusion_tiers_as_warning():

    inputs = TierInputs(
        edr_triggered=True,
        laplacian_triggered=False,
        histogram_confirmed=False,
        edr_relative_deviation=0.45,
        laplacian_relative_deviation=0.05,
    )
    assert assign_tier(inputs) == Tier.WARNING

def test_full_lens_cover_tiers_as_critical_via_severe_deviation():

    inputs = TierInputs(
        edr_triggered=True,
        laplacian_triggered=False,
        histogram_confirmed=False,
        edr_relative_deviation=0.97,
        laplacian_relative_deviation=0.10,
    )
    assert assign_tier(inputs) == Tier.CRITICAL

def test_full_lens_cover_tiers_as_critical_via_signal_agreement():

    inputs = TierInputs(
        edr_triggered=True,
        laplacian_triggered=True,
        histogram_confirmed=True,
        edr_relative_deviation=0.5,
        laplacian_relative_deviation=0.5,
    )
    assert assign_tier(inputs) == Tier.CRITICAL

def test_single_borderline_signal_alone_stays_warning():
    inputs = TierInputs(
        edr_triggered=True,
        laplacian_triggered=False,
        histogram_confirmed=False,
        edr_relative_deviation=0.41,
        laplacian_relative_deviation=0.0,
    )
    assert assign_tier(inputs) == Tier.WARNING

def test_severity_visibly_differs_between_partial_and_full():

    partial = TierInputs(
        edr_triggered=True, laplacian_triggered=False, histogram_confirmed=False,
        edr_relative_deviation=0.45, laplacian_relative_deviation=0.05,
    )
    full = TierInputs(
        edr_triggered=True, laplacian_triggered=True, histogram_confirmed=True,
        edr_relative_deviation=0.98, laplacian_relative_deviation=0.90,
    )
    assert assign_tier(partial) != assign_tier(full)
    assert assign_tier(partial) == Tier.WARNING
    assert assign_tier(full) == Tier.CRITICAL
