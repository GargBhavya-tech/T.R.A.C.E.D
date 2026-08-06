import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.dwell_timer import DwellTimer

def test_half_second_flicker_never_confirms():
    timer = DwellTimer(confirm_seconds=5.0)
    t = 0.0

    for _ in range(5):
        assert timer.update(True, t) is False
        t += 0.1

    assert timer.update(False, t) is False
    t += 0.1

    for _ in range(5):
        assert timer.update(True, t) is False
        t += 0.1
    assert timer.confirmed is False

def test_five_continuous_seconds_confirms():
    timer = DwellTimer(confirm_seconds=5.0)
    t = 0.0
    confirmed = False
    for _ in range(60):
        confirmed = timer.update(True, t)
        t += 0.1
    assert confirmed is True
    assert timer.confirmed is True

def test_confirmation_happens_exactly_at_the_window_not_before():
    timer = DwellTimer(confirm_seconds=5.0)
    assert timer.update(True, now=0.0) is False
    assert timer.update(True, now=4.9) is False
    assert timer.update(True, now=5.0) is True

def test_gap_resets_even_after_long_run():
    timer = DwellTimer(confirm_seconds=5.0)
    for t in [0.0, 1.0, 2.0, 3.0, 4.0]:
        timer.update(True, t)
    assert timer.confirmed is False
    timer.update(False, 4.5)
    assert timer.update(True, 4.6) is False
    assert timer.update(True, 9.6) is True

def test_confirm_seconds_out_of_range_rejected():
    import pytest
    with pytest.raises(ValueError):
        DwellTimer(confirm_seconds=1.0)
    with pytest.raises(ValueError):
        DwellTimer(confirm_seconds=15.0)

def test_elapsed_candidate_seconds_tracks_current_streak():
    timer = DwellTimer(confirm_seconds=5.0)
    timer.update(True, now=10.0)
    assert timer.elapsed_candidate_seconds(now=12.5) == 2.5
    timer.update(False, now=13.0)
    assert timer.elapsed_candidate_seconds(now=20.0) == 0.0
