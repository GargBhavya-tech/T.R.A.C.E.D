from collections import deque
from dataclasses import dataclass
from typing import List

@dataclass
class BufferEntry:
    timestamp: float
    value: float

class RollingSignalBuffer:

    def __init__(self, window_seconds: float):
        if window_seconds <= 0:
            raise ValueError(f"window_seconds must be positive, got {window_seconds}")
        self.window_seconds = window_seconds
        self._entries: deque = deque()

    def add(self, value: float, now: float) -> None:
        self._entries.append(BufferEntry(now, value))
        self._evict_old(now)

    def _evict_old(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._entries and self._entries[0].timestamp < cutoff:
            self._entries.popleft()

    def values(self) -> List[float]:
        return [e.value for e in self._entries]

    def net_change(self) -> float:

        if len(self._entries) < 2:
            return 0.0
        return self._entries[-1].value - self._entries[0].value

    def max_single_step_delta(self) -> float:

        if len(self._entries) < 2:
            return 0.0
        vals = self.values()
        return max(abs(vals[i + 1] - vals[i]) for i in range(len(vals) - 1))

    def duration_covered(self) -> float:
        if len(self._entries) < 2:
            return 0.0
        return self._entries[-1].timestamp - self._entries[0].timestamp

    def rate_of_change(self) -> float:

        duration = self.duration_covered()
        if duration <= 0:
            return 0.0
        return self.net_change() / duration
