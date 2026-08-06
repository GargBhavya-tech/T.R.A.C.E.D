import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.background_model import BackgroundModel

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "object_pass.mp4"
FPS = 20
WARMUP_S, OBJECT_S, RECOVERY_S = 4.0, 3.0, 4.0

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_object_pass_clip.py", "--out", str(CLIP),
             "--warmup-seconds", str(WARMUP_S), "--object-seconds", str(OBJECT_S),
             "--recovery-seconds", str(RECOVERY_S), "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_clip_through_mog2():
    cap = cv2.VideoCapture(str(CLIP))
    bg = BackgroundModel("test_node")
    ratios = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        ratios.append(bg.apply(frame).foreground_ratio)
    cap.release()
    return ratios

def test_object_spikes_foreground_and_recovers_after():
    ratios = _run_clip_through_mog2()

    n_warmup = int(WARMUP_S * FPS)
    n_object = int(OBJECT_S * FPS)

    warmup_baseline = ratios[n_warmup - FPS:n_warmup]
    object_phase = ratios[n_warmup:n_warmup + n_object]
    recovery_tail = ratios[-FPS:]

    avg_warmup = sum(warmup_baseline) / len(warmup_baseline)
    avg_object = sum(object_phase) / len(object_phase)
    avg_recovery = sum(recovery_tail) / len(recovery_tail)

    assert avg_object > avg_warmup * 10, (
        f"object phase ({avg_object:.5f}) should spike well above warmup "
        f"baseline ({avg_warmup:.5f}) — MOG2 isn't flagging the passing object"
    )

    assert avg_recovery < avg_object * 0.1, (
        f"recovery tail ({avg_recovery:.5f}) is still close to object-phase "
        f"level ({avg_object:.5f}) — background classification did not recover"
    )

def test_background_image_is_available_after_learning():
    cap = cv2.VideoCapture(str(CLIP))
    bg = BackgroundModel("test_node_bg_img")
    for _ in range(int(WARMUP_S * FPS)):
        ok, frame = cap.read()
        assert ok
        bg.apply(frame)
    cap.release()

    bg_image = bg.get_background_image()
    assert bg_image is not None
    assert bg_image.shape[:2] == (480, 640)

def test_background_image_is_none_before_any_frames():

    bg = BackgroundModel("test_node_pre_learn")
    assert bg.get_background_image() is None, (
        "get_background_image() must return None before any frames are fed"
    )

def test_reset_discards_learned_background_not_just_decays_it():

    cap = cv2.VideoCapture(str(CLIP))
    bg = BackgroundModel("test_node_reset")
    for _ in range(int(WARMUP_S * FPS)):
        ok, frame = cap.read()
        assert ok
        bg.apply(frame)
    cap.release()

    assert bg.get_background_image() is not None, (
        "prerequisite: must have learned a background before testing reset"
    )

    bg.reset()

    assert bg.get_background_image() is None, (
        "reset() should discard the learned background outright, not "
        "leave the old (now-stale, pre-zoom) background image queryable"
    )

def test_reset_preserves_configured_parameters():

    bg = BackgroundModel(
        "test_node_params",
        history=250,
        var_threshold=25.0,
        detect_shadows=False,
    )
    bg.reset()

    assert bg.history == 250
    assert bg.var_threshold == 25.0
    assert bg.detect_shadows is False
