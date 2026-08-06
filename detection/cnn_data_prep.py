from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

LABEL_TO_IDX = {"none": 0, "occlusion": 1, "defocus": 2}
IDX_TO_LABEL = {v: k for k, v in LABEL_TO_IDX.items()}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}

def _extract_mid_frame(clip_path: str) -> np.ndarray | None:
    cap = cv2.VideoCapture(clip_path)
    if not cap.isOpened():
        cap.release()
        return None
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    mid = max(total // 2, 0)
    cap.set(cv2.CAP_PROP_POS_FRAMES, mid)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    return frame

def _load_frame(media_path: str) -> np.ndarray | None:

    ext = Path(media_path).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        frame = cv2.imread(media_path)
        return frame
    if ext in VIDEO_EXTENSIONS:
        return _extract_mid_frame(media_path)
    raise ValueError(
        f"unrecognized media extension {ext!r} for {media_path!r} — expected "
        f"one of {IMAGE_EXTENSIONS | VIDEO_EXTENSIONS}"
    )

def _add_sensor_noise(frame: np.ndarray, rng: np.random.Generator, sigma_range=(3, 18)) -> np.ndarray:

    sigma = rng.uniform(*sigma_range)
    noise = rng.normal(0, sigma, frame.shape).astype(np.float32)
    return np.clip(frame.astype(np.float32) + noise, 0, 255).astype(np.uint8)

def _add_jpeg_artifacts(frame: np.ndarray, rng: np.random.Generator, quality_range=(15, 45)) -> np.ndarray:

    quality = int(rng.uniform(*quality_range))
    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        return frame
    decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    return decoded if decoded is not None else frame

def _simulate_ir_grayscale(frame: np.ndarray) -> np.ndarray:

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

def _add_directional_motion_blur(frame: np.ndarray, rng: np.random.Generator, kernel_size_range=(5, 15)) -> np.ndarray:

    k = int(rng.integers(*kernel_size_range))
    if k % 2 == 0:
        k += 1
    kernel = np.zeros((k, k), dtype=np.float32)
    angle = rng.uniform(0, 180)
    kernel[k // 2, :] = 1.0
    rot_mat = cv2.getRotationMatrix2D((k / 2, k / 2), angle, 1.0)
    kernel = cv2.warpAffine(kernel, rot_mat, (k, k))
    kernel /= max(kernel.sum(), 1e-6)
    return cv2.filter2D(frame, -1, kernel)

def _augment(frame: np.ndarray, tamper_type: str, rng: np.random.Generator) -> np.ndarray:

    out = frame
    if rng.random() < 0.5:
        out = _add_sensor_noise(out, rng)
    if rng.random() < 0.4:
        out = _add_jpeg_artifacts(out, rng)
    if tamper_type == "none":
        if rng.random() < 0.25:
            out = _simulate_ir_grayscale(out)
        if rng.random() < 0.2:
            out = _add_directional_motion_blur(out, rng)
    return out

def _preprocess(frame_bgr: np.ndarray, size: int = 224) -> torch.Tensor:
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(frame_rgb, (size, size), interpolation=cv2.INTER_AREA)
    normed = (resized.astype(np.float32) / 255.0 - IMAGENET_MEAN) / IMAGENET_STD
    chw = np.transpose(normed, (2, 0, 1))
    return torch.from_numpy(chw).float()

class TamperCropDataset(Dataset):
    def __init__(self, manifest_csv: str, split: str, augment: bool = False, augment_seed: int = 0):

        with open(manifest_csv, newline="") as f:
            rows = list(csv.DictReader(f))
        self.rows = [r for r in rows if r["split"] == split]
        self.augment = augment
        self._rng = np.random.default_rng(augment_seed)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, idx):
        row = self.rows[idx]
        frame = _load_frame(row["clip_path"])
        if frame is None:
            raise RuntimeError(f"could not read a frame from {row['clip_path']}")
        if self.augment:
            frame = _augment(frame, row["tamper_type"], self._rng)
        tensor = _preprocess(frame)
        label = LABEL_TO_IDX[row["tamper_type"]]
        return tensor, label

def build_dataloaders(manifest_csv: str, batch_size: int = 4):
    train_ds = TamperCropDataset(manifest_csv, split="tuning", augment=True)
    val_ds = TamperCropDataset(manifest_csv, split="eval", augment=False)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)
    return train_loader, val_loader

def build_own_camera_check_loader(manifest_csv: str, batch_size: int = 4) -> DataLoader:

    ds = TamperCropDataset(manifest_csv, split="own_camera_check", augment=False)
    if len(ds) == 0:
        return None
    return DataLoader(ds, batch_size=batch_size, shuffle=False)
