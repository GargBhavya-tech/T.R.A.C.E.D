import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.reference_tracker import AdaptiveReference

def test_slow_legitimate_drift_is_absorbed_without_false_deviation():

    ref = AdaptiveReference(initial_value=0.8, alpha=0.01)
    n_frames = 2000
    start, end = 0.8, 0.5
    max_deviation_seen = 0.0

    for i in range(n_frames):
        value = start + (end - start) * (i / n_frames)
        deviant = ref.is_deviant(value, relative_drop_threshold=0.4)
        assert not deviant, (
            f"frame {i}: value={value:.3f} ref={ref.reference:.3f} falsely "
            f"read as deviant during legitimate slow drift"
        )
        max_deviation_seen = max(max_deviation_seen, ref.relative_deviation(value))
        ref.update(value, hold=False)

    assert abs(ref.reference - end) < 0.05, (
        f"reference ({ref.reference:.3f}) did not adapt to the drift target ({end})"
    )
    assert max_deviation_seen < 0.4

def test_active_tamper_is_not_erased_by_reference_adaptation():

    ref = AdaptiveReference(initial_value=0.8, alpha=0.01)
    tamper_value = 0.05

    deviations = []
    for _ in range(500):
        deviant = ref.is_deviant(tamper_value, relative_drop_threshold=0.4)
        deviations.append(ref.relative_deviation(tamper_value))
        assert deviant, "an active, sustained tamper must keep reading as deviant"
        ref.update(tamper_value, hold=True)

    assert deviations[-1] >= deviations[0] * 0.99, (
        f"deviation shrank from {deviations[0]:.3f} to {deviations[-1]:.3f} while "
        f"held — the reference is erasing the active tamper"
    )
    assert ref.updates_held == 500
    assert ref.updates_applied == 0
    assert ref.reference == 0.8

def test_reference_recovers_normal_updates_after_tamper_resolves():
    ref = AdaptiveReference(initial_value=0.8, alpha=0.01)
    for _ in range(100):
        ref.update(0.05, hold=True)
    assert ref.reference == 0.8

    for _ in range(50):
        ref.update(0.8, hold=False)
    assert ref.updates_applied == 50
    assert ref.reference == 0.8

def test_higher_is_worse_direction_flips_deviation_sign_convention():
    ref = AdaptiveReference(initial_value=10.0, alpha=0.01, signal_direction="higher_is_worse")
    assert ref.relative_deviation(15.0) > 0
    assert ref.relative_deviation(5.0) < 0

def test_zero_reference_does_not_divide_by_zero():
    ref = AdaptiveReference(initial_value=0.0, alpha=0.01)
    assert ref.relative_deviation(5.0) == 0.0
    assert ref.is_deviant(5.0) is False
