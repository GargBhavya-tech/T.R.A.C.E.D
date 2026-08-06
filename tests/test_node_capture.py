import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch, MagicMock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capture.node_capture import NodeCapture, Frame

SAMPLE_CLIP = Path(__file__).resolve().parents[1] / "data" / "sample.mp4"

@pytest.fixture(scope="module", autouse=True)
def ensure_sample_clip():
    if not SAMPLE_CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_synthetic_clip.py", "--out", str(SAMPLE_CLIP), "--seconds", "3"],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )
    yield

def test_file_source_yields_frames():
    cap = NodeCapture("node_file_test", str(SAMPLE_CLIP))
    frame = cap.read()
    assert frame is not None
    assert isinstance(frame, Frame)
    assert frame.node_id == "node_file_test"
    assert frame.index == 0
    assert isinstance(frame.image, np.ndarray)
    assert frame.image.ndim == 3
    cap.release()

def test_file_source_exhausts_cleanly():
    cap = NodeCapture("node_file_test", str(SAMPLE_CLIP))
    count = 0
    while True:
        frame = cap.read()
        if frame is None:
            break
        count += 1
    assert count > 0, "expected at least one real frame before exhaustion"

    assert cap.read() is None
    cap.release()

def test_missing_file_raises_clear_error():
    with pytest.raises(RuntimeError):
        NodeCapture("node_bad", "data/does_not_exist.mp4")

def test_webcam_and_file_share_identical_interface():

    file_cap = NodeCapture("node_file_test", str(SAMPLE_CLIP))
    file_frame = file_cap.read()
    file_cap.release()

    fake_backend = MagicMock()
    fake_backend.isOpened.return_value = True
    fake_backend.get.return_value = 30.0
    fake_backend.grab.return_value = True
    fake_backend.retrieve.return_value = (True, np.zeros((480, 640, 3), dtype=np.uint8))

    with patch("capture.node_capture.cv2.VideoCapture", return_value=fake_backend) as mocked_ctor:
        webcam_cap = NodeCapture("node_live_test", 0)
        webcam_frame = webcam_cap.read()
        mocked_ctor.assert_called_once_with(0)
        webcam_cap.release()

    assert isinstance(file_frame, Frame)
    assert isinstance(webcam_frame, Frame)
    assert type(file_frame.image) is type(webcam_frame.image)
    assert webcam_cap.is_webcam() is True
    assert file_cap.is_webcam() is False

def test_get_native_fps_returns_positive_value():
    cap = NodeCapture("node_file_test", str(SAMPLE_CLIP))
    fps = cap.get_native_fps()
    assert fps > 0
    cap.release()

def test_context_manager_releases():
    with NodeCapture("node_file_test", str(SAMPLE_CLIP)) as cap:
        frame = cap.read()
        assert frame is not None

LONG_CLIP = Path(__file__).resolve().parents[1] / "data" / "sample_long.mp4"

@pytest.fixture(scope="module", autouse=True)
def ensure_long_clip():

    if not LONG_CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_synthetic_clip.py", "--out", str(LONG_CLIP),
             "--seconds", "65", "--fps", "20", "--height", "720"],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
        )
    yield

def test_downscale_resizes_to_target_height():

    cap = NodeCapture("node_downscale_test", str(LONG_CLIP), downscale_height=480)
    frame = cap.read()
    assert frame.image.shape[0] == 480
    cap.release()

def test_downscale_disabled_keeps_native_resolution():
    cap = NodeCapture("node_no_downscale_test", str(LONG_CLIP), downscale_height=None)
    frame = cap.read()
    assert frame.image.shape[0] == 720
    cap.release()

def test_downscale_never_upscales_smaller_source():

    cap = NodeCapture("node_no_upscale_test", str(SAMPLE_CLIP), downscale_height=1080)
    frame = cap.read()
    assert frame.image.shape[0] == 480
    cap.release()

def test_measured_output_fps_within_target_range():

    target_fps = 4.0
    cap = NodeCapture("node_rate_test", str(LONG_CLIP), target_fps=target_fps)

    frame_count = 0
    start = time.monotonic()
    while time.monotonic() - start < 60:
        frame = cap.read()
        if frame is None:
            break
        frame_count += 1
    elapsed = time.monotonic() - start
    cap.release()

    measured_fps = frame_count / elapsed
    assert 3.0 <= measured_fps <= 5.0, (
        f"measured {measured_fps:.2f} FPS over {elapsed:.1f}s "
        f"({frame_count} frames) — expected 3-5 FPS, not native rate"
    )
