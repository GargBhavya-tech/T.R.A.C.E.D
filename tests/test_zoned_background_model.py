import subprocess
import sys
from pathlib import Path

import cv2
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.background_model import BackgroundModel
from detection.zone_mask import Zone, ZoneSet
from detection.zoned_background_model import ZonedBackgroundModel
from scripts.make_flag_clip import FLAG_BOX

ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "data" / "flag.mp4"
FPS = 20
SECONDS = 8.0

@pytest.fixture(scope="module", autouse=True)
def ensure_clip():
    if not CLIP.exists():
        subprocess.run(
            [sys.executable, "scripts/make_flag_clip.py", "--out", str(CLIP),
             "--seconds", str(SECONDS), "--fps", str(FPS)],
            cwd=ROOT, check=True,
        )
    yield

def _run_clip(zone_set: ZoneSet):
    cap = cv2.VideoCapture(str(CLIP))
    bg = BackgroundModel(zone_set.node_id)
    zoned_bg = ZonedBackgroundModel(bg, zone_set)
    masks = []
    ratios = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        result = zoned_bg.apply(frame)
        masks.append(result.mask)
        ratios.append(result.foreground_ratio)
    cap.release()
    return masks, ratios

def test_zoned_flag_region_produces_zero_signal():
    x1, y1, x2, y2 = FLAG_BOX
    zs = ZoneSet(node_id="test_node_zoned")
    zs.add_zone(Zone(zone_id="flag_zone", points=[(x1, y1), (x2, y1), (x2, y2), (x1, y2)]))

    masks, ratios = _run_clip(zs)

    for i, mask in enumerate(masks):
        region = mask[y1:y2, x1:x2]
        assert region.sum() == 0, f"frame {i}: zoned region has nonzero foreground signal"

def test_unzoned_same_object_still_registers():
    x1, y1, x2, y2 = FLAG_BOX
    zs = ZoneSet(node_id="test_node_unzoned")

    masks, ratios = _run_clip(zs)

    any_registered = any(mask[y1:y2, x1:x2].sum() > 0 for mask in masks)
    assert any_registered, (
        "the object never registered as foreground even with no zone applied — "
        "the zoned test above would be meaningless without this control"
    )

def test_ignored_pixel_count_matches_zone_area():
    x1, y1, x2, y2 = FLAG_BOX
    zs = ZoneSet(node_id="test_node_count")
    zs.add_zone(Zone(zone_id="flag_zone", points=[(x1, y1), (x2, y1), (x2, y2), (x1, y2)]))

    bg = BackgroundModel("test_node_count")
    zoned_bg = ZonedBackgroundModel(bg, zs)

    cap = cv2.VideoCapture(str(CLIP))
    ok, frame = cap.read()
    assert ok
    result = zoned_bg.apply(frame)
    cap.release()

    expected_area = (x2 - x1) * (y2 - y1)
    assert abs(result.ignored_pixel_count - expected_area) <= (x2 - x1) + (y2 - y1) + 1
