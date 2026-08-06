from typing import List, Optional, Tuple

from detection.zone_mask import Zone

Point = Tuple[float, float]

class ZoneDrawSession:

    def __init__(self, zone_id: str, label: str = ""):
        self.zone_id = zone_id
        self.label = label
        self._points: List[Point] = []
        self._mode: Optional[str] = None

    def click(self, x: float, y: float) -> "ZoneDrawSession":
        if self._mode == "box":
            raise ValueError(
                f"session '{self.zone_id}' already started in box mode "
                "(drag_box was called) — cannot add individual clicks to it"
            )
        self._mode = "polygon"
        self._points.append((x, y))
        return self

    def drag_box(self, x1: float, y1: float, x2: float, y2: float) -> "ZoneDrawSession":
        if self._points:
            raise ValueError(
                f"session '{self.zone_id}' already has points from prior "
                "clicks — drag_box cannot be combined with click() in the "
                "same session"
            )
        self._mode = "box"

        left, right = sorted((x1, x2))
        top, bottom = sorted((y1, y2))
        self._points = [(left, top), (right, top), (right, bottom), (left, bottom)]
        return self

    def undo_last_click(self) -> "ZoneDrawSession":
        if self._mode != "polygon":
            raise ValueError("undo_last_click only applies in polygon mode")
        if self._points:
            self._points.pop()
        return self

    def point_count(self) -> int:
        return len(self._points)

    def finish(self) -> Zone:
        if len(self._points) < 3:
            raise ValueError(
                f"session '{self.zone_id}' has only {len(self._points)} "
                "point(s) — a zone needs at least 3 to form a polygon"
            )
        return Zone(zone_id=self.zone_id, points=list(self._points), label=self.label)

    def reset(self) -> "ZoneDrawSession":
        self._points = []
        self._mode = None
        return self
