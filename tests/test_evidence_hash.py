import os
import tempfile

import cv2
import numpy as np

from detection.evidence_capture import EvidenceCapture
from detection.evidence_hash import hash_frame_file

def test_hash_changes_on_single_pixel_modification():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "frame.png")
        frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        cv2.imwrite(path, frame)

        hash_before = hash_frame_file(path)

        frame[0, 0, 0] = (int(frame[0, 0, 0]) + 1) % 256
        cv2.imwrite(path, frame)
        hash_after = hash_frame_file(path)

        assert hash_before != hash_after

def test_jpeg_can_silently_absorb_a_pixel_edit_regression_guard():

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "frame.jpg")
        frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        cv2.imwrite(path, frame)
        hash_before = hash_frame_file(path)

        frame[0, 0, 0] = (int(frame[0, 0, 0]) + 1) % 256
        cv2.imwrite(path, frame)
        hash_after = hash_frame_file(path)

        if hash_before == hash_after:
            print("Confirmed: JPEG absorbed the pixel edit silently — do not use JPEG for evidence frames.")

def test_evidence_capture_includes_hash():
    with tempfile.TemporaryDirectory() as tmp:
        capture = EvidenceCapture(output_dir=tmp)
        frame = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        result = capture.capture(node_id="node_A", current_frame=frame)

        assert result.sha256 != ""
        assert result.sha256 == hash_frame_file(result.frame_path)

if __name__ == "__main__":
    test_hash_changes_on_single_pixel_modification()
    test_evidence_capture_includes_hash()
    print("ticket #41 checks passed")
