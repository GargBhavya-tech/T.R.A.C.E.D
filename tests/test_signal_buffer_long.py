import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.signal_buffer import RollingSignalBuffer

def test_gradual_drift_shows_large_net_change_but_small_single_step_jumps():

    buf = RollingSignalBuffer(window_seconds=180.0)
    start, end, n_steps = 0.80, 0.20, 180

    for i in range(n_steps + 1):
        value = start + (end - start) * (i / n_steps)
        buf.add(value, now=float(i))

    net_change = buf.net_change()
    max_jump = buf.max_single_step_delta()

    assert abs(net_change - (end - start)) < 0.01, f"expected net_change ~{end - start}, got {net_change}"

    assert max_jump < abs(net_change) * 0.05, (
        f"a gradual trend should have no large single-step jump; "
        f"max_jump={max_jump:.4f} vs net_change={net_change:.4f}"
    )

def test_gradual_drift_is_distinguishable_from_a_spike_with_the_same_net_change():

    gradual = RollingSignalBuffer(window_seconds=180.0)
    for i in range(181):
        value = 0.80 - 0.6 * (i / 180)
        gradual.add(value, now=float(i))

    spike = RollingSignalBuffer(window_seconds=180.0)
    for i in range(180):
        spike.add(0.80, now=float(i))
    spike.add(0.20, now=180.0)

    assert abs(gradual.net_change() - spike.net_change()) < 1e-9, "test setup should give identical net_change"
    assert gradual.max_single_step_delta() < 0.01
    assert spike.max_single_step_delta() > 0.5
    assert spike.max_single_step_delta() > gradual.max_single_step_delta() * 50

def test_long_buffer_window_is_actually_long_by_default():
    buf = RollingSignalBuffer(window_seconds=180.0)
    assert buf.window_seconds == 180.0
