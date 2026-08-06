import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.sensitivity_config import SensitivityConfig
from detection.tamper_signal_evaluator import TamperSignalEvaluator
from state.tamper_state_machine import State, TamperStateMachine

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "state_machine_test.mp4"
FPS = 20

NORMAL_1_S, FLICKER_S, NORMAL_2_S, COVERED_S, NORMAL_3_S = 6.0, 1.0, 6.0, 8.0, 8.0

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_state_machine_test_clip.py", "--out", str(CLIP),
             "--normal-seconds-1", str(NORMAL_1_S), "--flicker-seconds", str(FLICKER_S),
             "--normal-seconds-2", str(NORMAL_2_S), "--covered-seconds", str(COVERED_S),
             "--normal-seconds-3", str(NORMAL_3_S), "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_full_clip(dwell_seconds=5.0, cooldown_seconds=4.0):
    config = SensitivityConfig()
    evaluator = TamperSignalEvaluator("test_node", config)
    machine = TamperStateMachine("test_node", dwell_seconds=dwell_seconds, cooldown_seconds=cooldown_seconds)

    cap = cv2.VideoCapture(str(CLIP))
    frame_index = 0
    states = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        now = frame_index / FPS
        evaluation = evaluator.evaluate(frame)
        state = machine.update(evaluation, now=now)
        states.append(state)
        frame_index += 1
    cap.release()
    return machine, states

def test_flicker_does_not_confirm_but_full_cover_reaches_critical():

    machine, states = _run_full_clip()

    flicker_start = int(NORMAL_1_S * FPS)
    flicker_end = int((NORMAL_1_S + FLICKER_S) * FPS)
    cover_start = int((NORMAL_1_S + FLICKER_S + NORMAL_2_S) * FPS)
    cover_end = int((NORMAL_1_S + FLICKER_S + NORMAL_2_S + COVERED_S) * FPS)

    flicker_and_after = states[flicker_start:flicker_end + int(2 * FPS)]
    assert not any(s in (State.WARNING, State.CRITICAL) for s in flicker_and_after), (
        "the brief flicker incorrectly confirmed an event"
    )

    cover_and_after = states[cover_start:cover_end]
    assert State.CRITICAL in cover_and_after, (
        f"full lens-cover never reached CRITICAL; states seen: {set(cover_and_after)}"
    )

def test_cover_then_uncover_produces_warning_or_critical_then_cooldown_then_resolved():

    machine, states = _run_full_clip()

    confirmed_states = {State.WARNING, State.CRITICAL}
    transition_states = [t.to_state for t in machine.history]

    first_confirm_idx = next(
        i for i, s in enumerate(transition_states) if s in confirmed_states
    )
    remaining = transition_states[first_confirm_idx:]

    family_sequence = []
    for s in remaining:
        family = "CONFIRMED" if s in confirmed_states else s.value
        if not family_sequence or family_sequence[-1] != family:
            family_sequence.append(family)

    assert family_sequence[:3] == ["CONFIRMED", "COOLDOWN", "RESOLVED"], (
        f"expected CONFIRMED -> COOLDOWN -> RESOLVED, got: {family_sequence}"
    )

def test_resolved_transitions_to_normal_without_manual_reset():

    machine, states = _run_full_clip()
    assert State.RESOLVED in states, "clip never reached RESOLVED — check phase durations"

    resolved_index = states.index(State.RESOLVED)

    assert states[resolved_index + 1] == State.NORMAL

def test_full_transition_sequence_has_no_dead_ends_or_stuck_states():

    machine, states = _run_full_clip()

    tail = states[-int(2 * FPS):]
    assert all(s == State.NORMAL for s in tail), (
        f"machine did not settle back to NORMAL by the end of the clip; tail states: {set(tail)}"
    )

def test_reference_is_held_throughout_the_confirmed_event_not_erased():

    machine, states = _run_full_clip()

    assert machine._edr_ref.reference > 0.5, (
        f"EDR reference ({machine._edr_ref.reference:.3f}) looks eroded by "
        f"the tamper event instead of having been held"
    )

def test_reset_reference_to_current_snaps_immediately_not_gradually():

    from detection.tamper_signal_evaluator import TamperEvaluation

    machine = TamperStateMachine("test_node")
    seed_eval = TamperEvaluation(
        node_id="test_node", frame_index=0, edr=0.8, edr_triggered=False,
        laplacian_variance=8000.0, laplacian_triggered=False,
        histogram_intersection=0.9, histogram_confirmed=False,
        triggered=False, confidence=0.0,
    )
    machine.update(seed_eval, now=0.0)
    assert machine._edr_ref.reference == 0.8

    shifted_eval = TamperEvaluation(
        node_id="test_node", frame_index=1, edr=0.1, edr_triggered=True,
        laplacian_variance=8000.0, laplacian_triggered=False,
        histogram_intersection=0.5, histogram_confirmed=False,
        triggered=True, confidence=0.6,
    )
    machine.reset_reference_to_current(shifted_eval)
    assert machine._edr_ref.reference == 0.1
    assert machine._lap_ref.reference == 8000.0

def test_reset_reference_to_current_is_a_safe_noop_before_first_update():

    from detection.tamper_signal_evaluator import TamperEvaluation

    machine = TamperStateMachine("fresh_node")
    an_eval = TamperEvaluation(
        node_id="fresh_node", frame_index=0, edr=0.1, edr_triggered=True,
        laplacian_variance=8000.0, laplacian_triggered=False,
        histogram_intersection=0.5, histogram_confirmed=False,
        triggered=True, confidence=0.6,
    )
    machine.reset_reference_to_current(an_eval)
