import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.laplacian import LaplacianSignal

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "defocus.mp4"
FPS = 20
SHARP_S, DEFOCUSED_S = 4.0, 4.0

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_defocus_clip.py", "--out", str(CLIP),
             "--sharp-seconds", str(SHARP_S), "--defocused-seconds", str(DEFOCUSED_S),
             "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_clip():
    cap = cv2.VideoCapture(str(CLIP))
    sig = LaplacianSignal("test_node")
    values = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        values.append(sig.compute(frame).variance)
    cap.release()
    return values

def test_variance_drops_consistently_when_defocused():
    values = _run_clip()
    n_sharp = int(SHARP_S * FPS)

    sharp_phase = values[:n_sharp]
    defocused_phase = values[n_sharp:]

    assert max(defocused_phase) < min(sharp_phase), (
        f"defocused-phase max variance ({max(defocused_phase):.2f}) should be "
        f"below sharp-phase min variance ({min(sharp_phase):.2f}) on every frame"
    )

    avg_sharp = sum(sharp_phase) / len(sharp_phase)
    avg_defocused = sum(defocused_phase) / len(defocused_phase)
    assert avg_defocused < avg_sharp * 0.05, (
        f"defocused-phase avg variance ({avg_defocused:.2f}) should collapse to "
        f"under 5% of sharp-phase avg ({avg_sharp:.2f})"
    )
