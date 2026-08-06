from dataclasses import dataclass

@dataclass
class ReferenceSnapshot:
    reference: float
    updates_applied: int
    updates_held: int

class AdaptiveReference:

    def __init__(self, initial_value: float, alpha: float = 0.01,
                 signal_direction: str = "lower_is_worse"):
        if signal_direction not in ("lower_is_worse", "higher_is_worse"):
            raise ValueError(f"unknown signal_direction={signal_direction!r}")
        self.reference = initial_value
        self.alpha = alpha
        self.signal_direction = signal_direction
        self.updates_applied = 0
        self.updates_held = 0

    def update(self, value: float, hold: bool) -> float:
        if hold:
            self.updates_held += 1
        else:
            self.reference = (1 - self.alpha) * self.reference + self.alpha * value
            self.updates_applied += 1
        return self.reference

    def relative_deviation(self, value: float) -> float:

        if self.reference == 0:
            return 0.0
        if self.signal_direction == "lower_is_worse":
            return (self.reference - value) / self.reference
        return (value - self.reference) / self.reference

    def is_deviant(self, value: float, relative_drop_threshold: float = 0.4) -> bool:

        return self.relative_deviation(value) >= relative_drop_threshold

    def snapshot(self) -> ReferenceSnapshot:
        return ReferenceSnapshot(
            reference=self.reference,
            updates_applied=self.updates_applied,
            updates_held=self.updates_held,
        )
