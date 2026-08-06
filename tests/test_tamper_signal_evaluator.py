import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.tamper_signal_evaluator import TamperSignalEvaluator, BASE_CONFIDENCE
from detection.sensitivity_config import SensitivityConfig

ROOT = Path(__file__).resolve().parents[1]
LIGHTING_CLIP = ROOT / "data" / "lighting_change.mp4"
LENS_COVER_CLIP = ROOT / "data" / "lens_cover.mp4"
FPS = 20

@pytest.fixture(scope="module", autouse=True)
def ensure_clips():
    if not LIGHTING_CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_lighting_change_clip.py", "--out", str(LIGHTING_CLIP),
             "--before-seconds", "4", "--after-seconds", "4", "--fps", str(FPS), "--brightness-shift", "50"],
            cwd=ROOT, check=True,
        )
    if not LENS_COVER_CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_lens_cover_clip.py", "--out", str(LENS_COVER_CLIP),
             "--normal-seconds", "4", "--covered-seconds", "4", "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_clip(clip_path):
    config = SensitivityConfig()
    evaluator = TamperSignalEvaluator("test_node", config)
    cap = cv2.VideoCapture(str(clip_path))
    evaluations = []
    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break

        evaluations.append(evaluator.evaluate(frame, now=frame_idx / FPS))
        frame_idx += 1
    cap.release()
    return evaluations

def test_lighting_change_alone_never_triggers():
    evaluations = _run_clip(LIGHTING_CLIP)
    assert not any(e.triggered for e in evaluations), (
        "a pure lighting change (no real tampering) fired a tamper event — "
        "the confirming-only guardrail is broken"
    )

    assert not any(e.histogram_confirmed for e in evaluations), (
        "histogram_confirmed should never even be evaluated as True here, "
        "since it requires triggered=True first, which never happens"
    )

    assert not any(e.settings_triggered for e in evaluations), (
        "the lighting-change fixture's brightness shift sustained close "
        "to (but should stay under, given warmup) the image-settings "
        "confirm window — if this starts failing, either the fixture's "
        "timing or the default confirm_seconds margin needs revisiting, "
        "not a silent threshold bump"
    )

def test_real_occlusion_triggers_for_entire_covered_phase():
    evaluations = _run_clip(LENS_COVER_CLIP)
    n_normal = 80
    covered_phase = evaluations[n_normal:]

    assert all(e.triggered for e in covered_phase), "every covered-phase frame should trigger on EDR alone"
    assert all(e.edr_triggered for e in covered_phase)

def test_histogram_boosts_confidence_on_top_of_real_trigger():
    evaluations = _run_clip(LENS_COVER_CLIP)
    n_normal = 80
    covered_phase = evaluations[n_normal:]

    boosted = [e for e in covered_phase if e.histogram_confirmed]
    assert boosted, "expected at least one covered-phase frame where histogram confirms on top of the EDR trigger"
    for e in boosted:
        assert e.confidence > BASE_CONFIDENCE, (
            f"frame {e.frame_index}: histogram_confirmed=True but confidence "
            f"({e.confidence}) wasn't boosted above the base trigger confidence"
        )

    non_boosted = [e for e in covered_phase if not e.histogram_confirmed]
    for e in non_boosted:
        assert e.triggered
        assert e.confidence == BASE_CONFIDENCE
