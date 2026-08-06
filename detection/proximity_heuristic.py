from __future__ import annotations

import math
from collections import deque

def _hand_centroid(hand_landmarks: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [p[0] for p in hand_landmarks]
    ys = [p[1] for p in hand_landmarks]
    return sum(xs) / len(xs), sum(ys) / len(ys)

def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])

class ProximityVelocityTracker:

    def __init__(self, lens_center: tuple[float, float] = (0.5, 0.5), history_len: int = 5):
        self.lens_center = lens_center
        self._history: deque[tuple[float, float]] = deque(maxlen=history_len)

    def update(self, hand_landmarks: list[tuple[float, float]]) -> dict:

        centroid = _hand_centroid(hand_landmarks)
        distance = _distance(centroid, self.lens_center)

        velocity = 0.0
        if self._history:
            prev_distance = self._history[-1]
            velocity = prev_distance - distance

        self._history.append(distance)

        proximity_component = max(0.0, 1.0 - distance)
        velocity_component = max(0.0, velocity)
        score = proximity_component * 0.4 + velocity_component * 0.6

        return {"distance": distance, "velocity": velocity, "score": score}

    def reset(self):
        self._history.clear()
