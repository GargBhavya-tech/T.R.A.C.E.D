import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.zone_editor import ZoneDrawSession

def test_polygon_mode_clicks_produce_matching_zone():
    session = ZoneDrawSession(zone_id="flag_pole", label="fluttering flag")
    session.click(10, 10).click(60, 10).click(60, 80).click(10, 80)
    zone = session.finish()

    assert zone.zone_id == "flag_pole"
    assert zone.label == "fluttering flag"
    assert zone.points == [(10, 10), (60, 10), (60, 80), (10, 80)]

def test_box_mode_drag_produces_four_corner_rectangle():
    session = ZoneDrawSession(zone_id="wall_clock")
    session.drag_box(400, 20, 440, 60)
    zone = session.finish()

    assert zone.points == [(400, 20), (440, 20), (440, 60), (400, 60)]

def test_box_mode_normalizes_reversed_drag_direction():

    session = ZoneDrawSession(zone_id="wall_clock_reversed")
    session.drag_box(440, 60, 400, 20)
    zone = session.finish()

    assert zone.points == [(400, 20), (440, 20), (440, 60), (400, 60)]

def test_finish_with_fewer_than_three_points_raises():
    session = ZoneDrawSession(zone_id="too_few")
    session.click(0, 0).click(10, 10)
    with pytest.raises(ValueError):
        session.finish()

def test_undo_last_click_removes_most_recent_point():
    session = ZoneDrawSession(zone_id="undo_test")
    session.click(0, 0).click(10, 0).click(10, 10).click(999, 999)
    session.undo_last_click()

    assert session.point_count() == 3
    zone = session.finish()
    assert zone.points == [(0, 0), (10, 0), (10, 10)]

def test_cannot_mix_click_and_drag_box_in_same_session():
    session = ZoneDrawSession(zone_id="mixed")
    session.click(0, 0)
    with pytest.raises(ValueError):
        session.drag_box(1, 1, 2, 2)

    session2 = ZoneDrawSession(zone_id="mixed2")
    session2.drag_box(1, 1, 2, 2)
    with pytest.raises(ValueError):
        session2.click(0, 0)

def test_reset_clears_session_for_reuse():
    session = ZoneDrawSession(zone_id="reuse")
    session.click(0, 0).click(10, 0).click(10, 10)
    session.reset()
    session.drag_box(5, 5, 15, 15)
    zone = session.finish()
    assert zone.points == [(5, 5), (15, 5), (15, 15), (5, 15)]
