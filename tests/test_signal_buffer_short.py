import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.signal_buffer import RollingSignalBuffer

def test_sudden_cover_produces_a_sharp_jump_in_short_term_buffer():
    buf = RollingSignalBuffer(window_seconds=3.0)
    t = 0.0
    step = 0.1

    normal_values = [0.80, 0.81, 0.79, 0.80, 0.82, 0.78, 0.80, 0.81]
    for v in normal_values:
        buf.add(v, t)
        t += step

    pre_cover_jump = buf.max_single_step_delta()
    assert pre_cover_jump < 0.05, f"normal noise alone already reads as a jump: {pre_cover_jump}"

    buf.add(0.02, t)
    t += step

    post_cover_jump = buf.max_single_step_delta()
    assert post_cover_jump > 0.5, (
        f"sudden cover should produce a sharp single-step jump, got {post_cover_jump:.3f}"
    )
    assert post_cover_jump > pre_cover_jump * 10

def test_short_buffer_forgets_the_jump_once_it_ages_out_of_the_window():
    buf = RollingSignalBuffer(window_seconds=3.0)
    t = 0.0
    buf.add(0.80, t)
    t += 0.1
    buf.add(0.02, t)
    t += 3.5

    buf.add(0.02, t)
    assert buf.max_single_step_delta() < 0.05, (
        "the short-term buffer should no longer show the old jump once it's outside the window"
    )

def test_empty_or_single_entry_buffer_reports_no_jump():
    buf = RollingSignalBuffer(window_seconds=3.0)
    assert buf.max_single_step_delta() == 0.0
    buf.add(0.5, now=0.0)
    assert buf.max_single_step_delta() == 0.0
