import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state.signal_buffer import RollingSignalBuffer
from state.drift_router import DriftRouter, RouteDecision

SHORT_WINDOW_S = 3.0
LONG_WINDOW_S = 180.0

def _run_sudden_cover_scenario() -> RouteDecision:

    short_buf = RollingSignalBuffer(window_seconds=SHORT_WINDOW_S)
    long_buf = RollingSignalBuffer(window_seconds=LONG_WINDOW_S)
    router = DriftRouter(short_buf, long_buf)

    t = 0.0

    for _ in range(170):
        for buf in (short_buf, long_buf):
            buf.add(0.80, t)
        t += 1.0

    for _ in range(4):
        for buf in (short_buf, long_buf):
            buf.add(0.02, t)
        t += 0.5

    return router.route().decision

def _run_gradual_drift_scenario() -> RouteDecision:

    short_buf = RollingSignalBuffer(window_seconds=SHORT_WINDOW_S)
    long_buf = RollingSignalBuffer(window_seconds=LONG_WINDOW_S)
    router = DriftRouter(short_buf, long_buf)

    start, end, n_steps = 0.80, 0.20, 180
    for i in range(n_steps + 1):
        value = start + (end - start) * (i / n_steps)
        for buf in (short_buf, long_buf):
            buf.add(value, now=float(i))

    return router.route().decision

def test_sudden_cover_routes_to_security_alert():
    decision = _run_sudden_cover_scenario()
    assert decision == RouteDecision.SECURITY_ALERT

def test_gradual_drift_routes_to_maintenance_ticket():
    decision = _run_gradual_drift_scenario()
    assert decision == RouteDecision.MAINTENANCE_TICKET

def test_both_scenarios_route_consistently_across_repeated_runs():
    sudden_decisions = [_run_sudden_cover_scenario() for _ in range(5)]
    gradual_decisions = [_run_gradual_drift_scenario() for _ in range(5)]

    assert len(set(sudden_decisions)) == 1 and sudden_decisions[0] == RouteDecision.SECURITY_ALERT
    assert len(set(gradual_decisions)) == 1 and gradual_decisions[0] == RouteDecision.MAINTENANCE_TICKET

def test_route_comparison_exposes_the_rates_that_drove_the_decision():

    short_buf = RollingSignalBuffer(window_seconds=SHORT_WINDOW_S)
    long_buf = RollingSignalBuffer(window_seconds=LONG_WINDOW_S)
    router = DriftRouter(short_buf, long_buf)

    t = 0.0
    for _ in range(170):
        short_buf.add(0.80, t)
        long_buf.add(0.80, t)
        t += 1.0
    for _ in range(4):
        short_buf.add(0.02, t)
        long_buf.add(0.02, t)
        t += 0.5

    comparison = router.route()
    assert comparison.short_term_rate > comparison.long_term_rate
    assert comparison.rate_ratio >= 5.0
    assert comparison.decision == RouteDecision.SECURITY_ALERT

def test_zero_long_term_rate_with_nonzero_short_term_rate_still_routes_sudden():

    class _FixedRateBuffer:
        def __init__(self, rate: float):
            self._rate = rate

        def rate_of_change(self) -> float:
            return self._rate

    router = DriftRouter(short_buffer=_FixedRateBuffer(0.3), long_buffer=_FixedRateBuffer(0.0))
    comparison = router.route()

    assert comparison.long_term_rate == 0.0
    assert comparison.rate_ratio == float("inf")
    assert comparison.decision == RouteDecision.SECURITY_ALERT

def test_both_rates_zero_routes_to_maintenance_not_a_crash():
    class _FixedRateBuffer:
        def __init__(self, rate: float):
            self._rate = rate

        def rate_of_change(self) -> float:
            return self._rate

    router = DriftRouter(short_buffer=_FixedRateBuffer(0.0), long_buffer=_FixedRateBuffer(0.0))
    comparison = router.route()

    assert comparison.rate_ratio == 0.0
    assert comparison.decision == RouteDecision.MAINTENANCE_TICKET
