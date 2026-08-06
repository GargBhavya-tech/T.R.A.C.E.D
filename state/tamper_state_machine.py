from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

from detection.tamper_signal_evaluator import TamperEvaluation
from state.confidence_tiers import Tier, TierInputs, assign_tier
from state.dwell_timer import DwellTimer
from state.reference_tracker import AdaptiveReference

class State(str, Enum):
    NORMAL = "NORMAL"
    CANDIDATE = "CANDIDATE"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    COOLDOWN = "COOLDOWN"
    RESOLVED = "RESOLVED"

_CONFIRMED_STATES = (State.WARNING, State.CRITICAL)

@dataclass
class Transition:
    frame_index: int
    timestamp: float
    from_state: State
    to_state: State
    reason: str

class TamperStateMachine:

    def __init__(
        self,
        node_id: str,
        dwell_seconds: float = 5.0,
        cooldown_seconds: float = 4.0,
        reference_alpha: float = 0.01,
        relative_drop_threshold: float = 0.4,
    ):
        self.node_id = node_id
        self.state = State.NORMAL
        self.history: List[Transition] = []
        self.tier: Optional[Tier] = None

        self._dwell_timer = DwellTimer(confirm_seconds=dwell_seconds)
        self._cooldown_seconds = cooldown_seconds
        self._cooldown_started_at: Optional[float] = None
        self._relative_drop_threshold = relative_drop_threshold

        self._edr_ref: Optional[AdaptiveReference] = None
        self._lap_ref: Optional[AdaptiveReference] = None
        self._reference_alpha = reference_alpha
        self._frame_index = 0

    def _ensure_references(self, evaluation: TamperEvaluation) -> None:

        if self._edr_ref is None:
            self._edr_ref = AdaptiveReference(evaluation.edr, alpha=self._reference_alpha,
                                               signal_direction="lower_is_worse")
        if self._lap_ref is None:
            self._lap_ref = AdaptiveReference(evaluation.laplacian_variance, alpha=self._reference_alpha,
                                               signal_direction="lower_is_worse")

    def _record(self, now: float, to_state: State, reason: str) -> None:
        if to_state != self.state:
            self.history.append(Transition(
                frame_index=self._frame_index, timestamp=now,
                from_state=self.state, to_state=to_state, reason=reason,
            ))
            self.state = to_state

    def _current_tier(self, evaluation: TamperEvaluation) -> Tier:
        return assign_tier(TierInputs(
            edr_triggered=evaluation.edr_triggered,
            laplacian_triggered=evaluation.laplacian_triggered,
            histogram_confirmed=evaluation.histogram_confirmed,
            edr_relative_deviation=self._edr_ref.relative_deviation(evaluation.edr),
            laplacian_relative_deviation=self._lap_ref.relative_deviation(evaluation.laplacian_variance),
        ))

    def reset_reference_to_current(self, evaluation: TamperEvaluation) -> None:

        if self._edr_ref is not None:
            self._edr_ref.reference = evaluation.edr
        if self._lap_ref is not None:
            self._lap_ref.reference = evaluation.laplacian_variance

    def update(self, evaluation: TamperEvaluation, now: float) -> State:
        self._ensure_references(evaluation)

        edr_deviant = self._edr_ref.is_deviant(evaluation.edr, self._relative_drop_threshold)
        lap_deviant = self._lap_ref.is_deviant(evaluation.laplacian_variance, self._relative_drop_threshold)
        deviant = evaluation.triggered or edr_deviant or lap_deviant

        hold_reference = self.state != State.NORMAL
        self._edr_ref.update(evaluation.edr, hold=hold_reference)
        self._lap_ref.update(evaluation.laplacian_variance, hold=hold_reference)

        if self.state == State.NORMAL:
            if deviant:
                self._dwell_timer.reset()
                self._dwell_timer.update(True, now)
                self._record(now, State.CANDIDATE, "deviant frame observed")

        elif self.state == State.CANDIDATE:
            confirmed = self._dwell_timer.update(deviant, now)
            if not deviant:
                self._record(now, State.NORMAL, "deviance cleared before dwell window elapsed (flicker)")
            elif confirmed:
                tier = self._current_tier(evaluation)
                self.tier = tier
                self._record(now, State(tier.value), f"dwell window elapsed, tier={tier.value}")

        elif self.state in _CONFIRMED_STATES:
            if deviant:

                tier = self._current_tier(evaluation)
                self.tier = tier
                if State(tier.value) != self.state:
                    self._record(now, State(tier.value), f"tier re-assessed, now={tier.value}")
            else:
                self._cooldown_started_at = now
                self._record(now, State.COOLDOWN, "view returned to normal, entering cooldown")

        elif self.state == State.COOLDOWN:
            if deviant:

                tier = self._current_tier(evaluation)
                self.tier = tier
                self._record(now, State(tier.value), "deviance recurred during cooldown, re-confirmed")
            elif now - self._cooldown_started_at >= self._cooldown_seconds:
                self._record(now, State.RESOLVED, "cooldown elapsed with no recurrence")

        elif self.state == State.RESOLVED:

            self.tier = None
            self._record(now, State.NORMAL, "resolved event handed off, ready for next tamper")

            if deviant:
                self._dwell_timer.reset()
                self._dwell_timer.update(True, now)
                self._record(now, State.CANDIDATE, "deviant frame observed immediately after resolving")

        self._frame_index += 1
        return self.state
