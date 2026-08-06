import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.edr import EDRSignal

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "lens_cover.mp4"
FPS = 20
NORMAL_S, COVERED_S = 4.0, 4.0

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_lens_cover_clip.py", "--out", str(CLIP),
             "--normal-seconds", str(NORMAL_S), "--covered-seconds", str(COVERED_S),
             "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_clip():
    cap = cv2.VideoCapture(str(CLIP))
    sig = EDRSignal("test_node")
    edrs = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        edrs.append(sig.compute(frame).edr)
    cap.release()
    return edrs

def test_edr_drops_consistently_when_lens_covered():
    edrs = _run_clip()
    n_normal = int(NORMAL_S * FPS)

    normal_phase = edrs[:n_normal]
    covered_phase = edrs[n_normal:]

    assert max(covered_phase) < min(normal_phase), (
        f"covered-phase max EDR ({max(covered_phase):.4f}) should be below "
        f"normal-phase min EDR ({min(normal_phase):.4f}) on every frame"
    )

    avg_normal = sum(normal_phase) / len(normal_phase)
    avg_covered = sum(covered_phase) / len(covered_phase)
    assert avg_covered < avg_normal * 0.1, (
        f"covered-phase avg EDR ({avg_covered:.4f}) should collapse to under "
        f"10% of normal-phase avg ({avg_normal:.4f})"
    )
