from __future__ import annotations

import mediapipe as mp
import numpy as np

mp_hands = mp.solutions.hands

class HandLandmarkExtractor:
    def __init__(self, max_num_hands: int = 2, min_detection_confidence: float = 0.5):
        self._hands = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_num_hands,
            min_detection_confidence=min_detection_confidence,
        )

    def extract(self, frame_bgr: np.ndarray) -> list[list[tuple[float, float]]]:

        frame_rgb = frame_bgr[:, :, ::-1]
        results = self._hands.process(frame_rgb)
        if not results.multi_hand_landmarks:
            return []
        hands = []
        for hand_landmarks in results.multi_hand_landmarks:
            hands.append([(lm.x, lm.y) for lm in hand_landmarks.landmark])
        return hands

    def close(self):
        self._hands.close()
