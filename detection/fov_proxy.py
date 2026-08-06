from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List, Tuple

import cv2
import numpy as np

from detection.calibration import CalibrationSnapshot, KEYPOINT_FLOOR

FOV_ZOOM_CHANGE = "FOV_ZOOM_CHANGE"
FOV_PROXY_SKIPPED = "FOV_PROXY_SKIPPED"

MATCH_RATIO_THRESHOLD: float = 0.40

DIST_RATIO_LOW: float = 0.70

DIST_RATIO_HIGH: float = 1.40

LOWE_RATIO: float = 0.75

ORB_FEATURES_LIVE: int = 500

DEFAULT_CONFIRM_SECONDS: float = 4.0

@dataclass
class FOVProxyResult:
    node_id: str
    frame_index: int

    live_keypoint_count: int
    calibration_keypoint_count: int

    match_count: int
    match_ratio: float

    median_dist_ratio: float

    deviation_detected: bool
    skipped: bool

    sustained_frames: int
    triggered: bool

def _median_inter_kp_distance(keypoints: list) -> float:

    if len(keypoints) < 2:
        return float("nan")
    pts = np.array([kp.pt for kp in keypoints], dtype=np.float32)

    diff = pts[:, None, :] - pts[None, :, :]
    dists = np.sqrt((diff ** 2).sum(axis=2))

    upper = dists[np.triu_indices(len(pts), k=1)]
    return float(np.median(upper))

class FOVProxySignal:

    def __init__(
        self,
        node_id: str,
        calibration: CalibrationSnapshot,
        match_ratio_threshold: float = MATCH_RATIO_THRESHOLD,
        dist_ratio_low: float = DIST_RATIO_LOW,
        dist_ratio_high: float = DIST_RATIO_HIGH,
        confirm_seconds: float = DEFAULT_CONFIRM_SECONDS,
    ):
        self.node_id = node_id
        self.match_ratio_threshold = match_ratio_threshold
        self.dist_ratio_low = dist_ratio_low
        self.dist_ratio_high = dist_ratio_high
        self.confirm_seconds = confirm_seconds

        self._frame_index = 0
        self._deviant_since: Optional[float] = None
        self._sustained_frames: int = 0

        self._orb = cv2.ORB_create(nfeatures=ORB_FEATURES_LIVE)
        self._matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

        self._update_calibration(calibration)

    def _update_calibration(self, calibration: CalibrationSnapshot) -> None:
        wf = calibration.whole_frame
        self._cal_kps = wf.keypoints
        self._cal_descs = wf.descriptors
        self._cal_kp_count = len(wf.keypoints)
        self._cal_usable = wf.keypoint_count_usable

        if self._cal_usable:
            self._cal_median_ikd = _median_inter_kp_distance(wf.keypoints)
        else:
            self._cal_median_ikd = float("nan")

    def recalibrate(self, calibration: CalibrationSnapshot) -> None:

        self._update_calibration(calibration)
        self._deviant_since = None
        self._sustained_frames = 0

    def compute(
        self,
        frame_bgr: np.ndarray,
        now: float,
        match_ratio_threshold: Optional[float] = None,
        dist_ratio_low: Optional[float] = None,
        dist_ratio_high: Optional[float] = None,
        confirm_seconds: Optional[float] = None,
    ) -> FOVProxyResult:

        _mr = match_ratio_threshold if match_ratio_threshold is not None else self.match_ratio_threshold
        _dl = dist_ratio_low if dist_ratio_low is not None else self.dist_ratio_low
        _dh = dist_ratio_high if dist_ratio_high is not None else self.dist_ratio_high
        _cs = confirm_seconds if confirm_seconds is not None else self.confirm_seconds

        gray = (
            cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
            if frame_bgr.ndim == 3 else frame_bgr
        )

        live_kps, live_descs = self._orb.detectAndCompute(gray, None)
        if live_kps is None:
            live_kps = []
        live_kp_count = len(live_kps)

        if not self._cal_usable or live_kp_count < KEYPOINT_FLOOR:
            self._frame_index += 1
            return FOVProxyResult(
                node_id=self.node_id,
                frame_index=self._frame_index - 1,
                live_keypoint_count=live_kp_count,
                calibration_keypoint_count=self._cal_kp_count,
                match_count=0,
                match_ratio=0.0,
                median_dist_ratio=float("nan"),
                deviation_detected=False,
                skipped=True,
                sustained_frames=0,
                triggered=False,
            )

        match_count = 0
        if (self._cal_descs is not None
                and live_descs is not None
                and len(self._cal_descs) > 0
                and len(live_descs) > 0):

            k = min(2, len(live_descs), len(self._cal_descs))
            if k == 2:
                raw_matches = self._matcher.knnMatch(
                    self._cal_descs.astype(np.uint8),
                    live_descs.astype(np.uint8),
                    k=2,
                )
                for pair in raw_matches:
                    if len(pair) == 2:
                        m, n = pair
                        if m.distance < LOWE_RATIO * n.distance:
                            match_count += 1
            elif k == 1:
                raw_matches = self._matcher.match(
                    self._cal_descs.astype(np.uint8),
                    live_descs.astype(np.uint8),
                )
                match_count = len(raw_matches)

        match_ratio = match_count / max(self._cal_kp_count, 1)

        live_median_ikd = _median_inter_kp_distance(list(live_kps))
        if not np.isnan(self._cal_median_ikd) and self._cal_median_ikd > 0:
            median_dist_ratio = live_median_ikd / self._cal_median_ikd
        else:
            median_dist_ratio = float("nan")

        match_deviant = match_ratio < _mr
        dist_deviant = (
            not np.isnan(median_dist_ratio)
            and (median_dist_ratio < _dl or median_dist_ratio > _dh)
        )
        deviation_detected = match_deviant or dist_deviant

        if not deviation_detected:
            self._deviant_since = None
            self._sustained_frames = 0
        elif self._deviant_since is None:
            self._deviant_since = now
            self._sustained_frames = 1
        else:
            self._sustained_frames += 1

        sustained_duration = (
            (now - self._deviant_since) if self._deviant_since is not None else 0.0
        )
        triggered = deviation_detected and sustained_duration >= _cs

        result = FOVProxyResult(
            node_id=self.node_id,
            frame_index=self._frame_index,
            live_keypoint_count=live_kp_count,
            calibration_keypoint_count=self._cal_kp_count,
            match_count=match_count,
            match_ratio=match_ratio,
            median_dist_ratio=median_dist_ratio,
            deviation_detected=deviation_detected,
            skipped=False,
            sustained_frames=self._sustained_frames,
            triggered=triggered,
        )
        self._frame_index += 1
        return result
