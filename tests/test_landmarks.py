import os

import cv2

from detection.landmarks import HandLandmarkExtractor

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "real_hand.png")

def test_detects_landmarks_on_real_hand_photo():
    img = cv2.imread(FIXTURE_PATH)
    assert img is not None, f"couldn't load fixture at {FIXTURE_PATH}"

    ext = HandLandmarkExtractor()
    hands = ext.extract(img)
    ext.close()

    assert len(hands) >= 1, "expected at least one hand detected in a real hand photo"
    assert len(hands[0]) == 21, "MediaPipe Hands should return 21 landmarks per hand"
    for x, y in hands[0]:
        assert 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0, "landmarks should be normalized to [0,1]"

def test_no_crash_and_empty_list_on_hand_free_frame():

    import numpy as np

    blank = np.zeros((240, 320, 3), dtype="uint8")
    ext = HandLandmarkExtractor()
    hands = ext.extract(blank)
    ext.close()
    assert hands == []

if __name__ == "__main__":
    test_detects_landmarks_on_real_hand_photo()
    test_no_crash_and_empty_list_on_hand_free_frame()
    print("ticket #28 checks passed")
