from dataclasses import dataclass
from enum import Enum

from state.signal_buffer import RollingSignalBuffer

SUDDEN_RATE_RATIO_THRESHOLD = 5.0

class RouteDecision(str, Enum):
    SECURITY_ALERT = "SECURITY_ALERT"
    MAINTENANCE_TICKET = "MAINTENANCE_TICKET"

@dataclass
class DriftComparison:
    short_term_rate: float
    long_term_rate: float
    rate_ratio: float
    decision: RouteDecision

class DriftRouter:

    def __init__(self, short_buffer: RollingSignalBuffer, long_buffer: RollingSignalBuffer,
                 sudden_rate_ratio_threshold: float = SUDDEN_RATE_RATIO_THRESHOLD):
        self.short_buffer = short_buffer
        self.long_buffer = long_buffer
        self.sudden_rate_ratio_threshold = sudden_rate_ratio_threshold

    def route(self) -> DriftComparison:
        short_rate = abs(self.short_buffer.rate_of_change())
        long_rate = abs(self.long_buffer.rate_of_change())

        if long_rate == 0.0:

            ratio = float("inf") if short_rate > 0.0 else 0.0
        else:
            ratio = short_rate / long_rate

        decision = (
            RouteDecision.SECURITY_ALERT
            if ratio >= self.sudden_rate_ratio_threshold
            else RouteDecision.MAINTENANCE_TICKET
        )

        return DriftComparison(
            short_term_rate=short_rate,
            long_term_rate=long_rate,
            rate_ratio=ratio,
            decision=decision,
        )
