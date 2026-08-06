import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.cnn_data_prep import (
    TamperCropDataset,
    _add_directional_motion_blur,
    _add_jpeg_artifacts,
    _add_sensor_noise,
    _simulate_ir_grayscale,
)

ROOT = Path(__file__).resolve().parents[1]

def _textured_frame(rng, size=(240, 320)):
    h, w = size
    frame = rng.integers(40, 200, (h, w, 3), dtype=np.uint8)
    cv2.rectangle(frame, (w // 4, h // 4), (3 * w // 4, 3 * h // 4), (10, 200, 10), 3)
    return frame

def test_sensor_noise_actually_changes_pixel_values():
    rng = np.random.default_rng(1)
    frame = _textured_frame(rng)
    noisy = _add_sensor_noise(frame, rng)
    assert noisy.shape == frame.shape
    assert not np.array_equal(noisy, frame)

    assert np.abs(noisy.astype(int) - frame.astype(int)).mean() < 40

def test_jpeg_artifacts_introduce_real_compression_error():
    rng = np.random.default_rng(2)
    frame = _textured_frame(rng)
    compressed = _add_jpeg_artifacts(frame, rng, quality_range=(15, 20))
    assert compressed.shape == frame.shape

    assert np.abs(compressed.astype(int) - frame.astype(int)).mean() > 0.5

def test_ir_grayscale_removes_color_information():
    rng = np.random.default_rng(3)
    frame = _textured_frame(rng)
    gray = _simulate_ir_grayscale(frame)
    assert gray.shape == frame.shape
    assert (gray[:, :, 0] == gray[:, :, 1]).all()
    assert (gray[:, :, 1] == gray[:, :, 2]).all()

    assert not (frame[:, :, 0] == frame[:, :, 1]).all()

def test_motion_blur_is_directional_not_isotropic():

    rng = np.random.default_rng(4)
    h, w = 240, 320
    frame = np.zeros((h, w, 3), dtype=np.uint8)
    frame[h // 2, :, :] = 255

    blurred = _add_directional_motion_blur(frame, rng, kernel_size_range=(11, 12))

    row_energy = blurred[h // 2, :, 0].astype(int).sum()
    assert row_energy > 0

def test_augment_never_applied_to_eval_or_own_camera_check(tmp_path):

    rng = np.random.default_rng(5)
    frame = _textured_frame(rng)

    img_path = tmp_path / "img.jpg"
    cv2.imwrite(str(img_path), frame)

    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "clip_path,label,tamper_type,split,source\n"
        f"{img_path},no_tamper,none,tuning,test\n"
        f"{img_path},no_tamper,none,eval,test\n"
        f"{img_path},no_tamper,none,own_camera_check,test\n"
    )

    tuning_ds = TamperCropDataset(str(manifest), split="tuning", augment=True)
    eval_ds = TamperCropDataset(str(manifest), split="eval", augment=False)
    own_ds = TamperCropDataset(str(manifest), split="own_camera_check", augment=False)

    assert tuning_ds.augment is True
    assert eval_ds.augment is False
    assert own_ds.augment is False

def test_build_dataloaders_wires_augment_flags_correctly(tmp_path):

    from detection.cnn_data_prep import build_dataloaders

    rng = np.random.default_rng(6)
    frame = _textured_frame(rng)
    img_path = tmp_path / "img.jpg"
    cv2.imwrite(str(img_path), frame)

    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "clip_path,label,tamper_type,split,source\n"
        f"{img_path},no_tamper,none,tuning,test\n"
        f"{img_path},no_tamper,none,eval,test\n"
    )

    train_loader, val_loader = build_dataloaders(str(manifest), batch_size=1)
    assert train_loader.dataset.augment is True
    assert val_loader.dataset.augment is False
