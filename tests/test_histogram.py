import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.histogram import HistogramSignal

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "lighting_change.mp4"
FPS = 20
BEFORE_S, AFTER_S = 4.0, 4.0
BRIGHTNESS_SHIFT = 50

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_lighting_change_clip.py", "--out", str(CLIP),
             "--before-seconds", str(BEFORE_S), "--after-seconds", str(AFTER_S),
             "--fps", str(FPS), "--brightness-shift", str(BRIGHTNESS_SHIFT)],
            cwd=ROOT, check=True,
        )
    yield

def test_intersection_dips_sharply_at_lighting_transition():
    cap = cv2.VideoCapture(str(CLIP))
    sig = HistogramSignal("test_node")
    values = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        r = sig.compute(frame)
        values.append(r.intersection)
    cap.release()

    n_before = int(BEFORE_S * FPS)
    transition_value = values[n_before]
    steady_state = [v for v in values[1:n_before] + values[n_before + 1:] if v is not None]
    avg_steady_state = sum(steady_state) / len(steady_state)

    assert values[0] is None, "first frame has no previous frame to compare against"
    assert transition_value < avg_steady_state * 0.85, (
        f"transition frame intersection ({transition_value:.3f}) should dip "
        f"noticeably below steady-state average ({avg_steady_state:.3f})"
    )
