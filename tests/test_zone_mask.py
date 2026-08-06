import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.zone_mask import Zone, ZoneSet

def test_zone_requires_at_least_three_points():
    with pytest.raises(ValueError):
        Zone(zone_id="z1", points=[(0, 0), (10, 10)])

def test_zone_set_save_and_reload_round_trips(tmp_path):
    zs = ZoneSet(node_id="node_test")
    zs.add_zone(Zone(zone_id="flag_pole", points=[(10, 10), (60, 10), (60, 80), (10, 80)], label="fluttering flag"))
    zs.add_zone(Zone(zone_id="wall_clock", points=[(400, 20), (440, 20), (440, 60), (400, 60)], label="ticking clock"))

    path = tmp_path / "zones.json"
    zs.save(str(path))

    reloaded = ZoneSet.load(str(path))

    assert reloaded.node_id == zs.node_id
    assert len(reloaded.zones) == 2
    assert {z.zone_id for z in reloaded.zones} == {"flag_pole", "wall_clock"}
    flag = next(z for z in reloaded.zones if z.zone_id == "flag_pole")
    assert flag.points == [(10.0, 10.0), (60.0, 10.0), (60.0, 80.0), (10.0, 80.0)]
    assert flag.label == "fluttering flag"

def test_duplicate_zone_id_rejected():
    zs = ZoneSet(node_id="node_test")
    zs.add_zone(Zone(zone_id="z1", points=[(0, 0), (10, 0), (10, 10)]))
    with pytest.raises(ValueError):
        zs.add_zone(Zone(zone_id="z1", points=[(20, 20), (30, 20), (30, 30)]))

def test_remove_zone():
    zs = ZoneSet(node_id="node_test")
    zs.add_zone(Zone(zone_id="z1", points=[(0, 0), (10, 0), (10, 10)]))
    zs.remove_zone("z1")
    assert zs.zones == []

def test_to_mask_marks_inside_points_and_not_outside():
    zs = ZoneSet(node_id="node_test")
    zs.add_zone(Zone(zone_id="square", points=[(10, 10), (60, 10), (60, 60), (10, 60)]))

    mask = zs.to_mask((100, 100))
    assert mask.shape == (100, 100)
    assert mask.dtype == np.uint8
    assert mask[30, 30] == 255
    assert mask[90, 90] == 0

def test_empty_zone_set_produces_all_zero_mask():
    zs = ZoneSet(node_id="node_test")
    mask = zs.to_mask((50, 50))
    assert mask.sum() == 0
