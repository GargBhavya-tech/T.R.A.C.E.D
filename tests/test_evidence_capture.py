import os
import tempfile

import numpy as np

from detection.evidence_capture import EvidenceCapture

def test_deliberately_bad_frame_still_saved_not_skipped():

    with tempfile.TemporaryDirectory() as tmp:
        capture = EvidenceCapture(output_dir=tmp)

        bad_frame = np.full((240, 320, 3), 10, dtype=np.uint8)
        capture.observe(bad_frame)

        result = capture.capture(node_id="node_A", current_frame=bad_frame)

        assert result is not None
        assert os.path.exists(result.frame_path)
        assert os.path.getsize(result.frame_path) > 0

def test_empty_buffer_still_produces_a_file():

    with tempfile.TemporaryDirectory() as tmp:
        capture = EvidenceCapture(output_dir=tmp)
        result = capture.capture(node_id="node_A")
        assert result is not None
        assert os.path.exists(result.frame_path)

def test_sharpest_of_buffer_is_selected():
    with tempfile.TemporaryDirectory() as tmp:
        capture = EvidenceCapture(output_dir=tmp, buffer_size=3)
        flat = np.full((100, 100, 3), 128, dtype=np.uint8)
        sharp = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)

        capture.observe(flat)
        capture.observe(flat)
        capture.observe(sharp)

        result = capture.capture(node_id="node_A")

        assert result.sharpness > 0

if __name__ == "__main__":
    test_deliberately_bad_frame_still_saved_not_skipped()
    test_empty_buffer_still_produces_a_file()
    test_sharpest_of_buffer_is_selected()
    print("ticket #31 checks passed")
