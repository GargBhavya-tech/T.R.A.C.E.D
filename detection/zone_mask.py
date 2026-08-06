import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np

Point = Tuple[float, float]

@dataclass
class Zone:

    zone_id: str
    points: List[Point]
    label: str = ""

    def __post_init__(self):
        if len(self.points) < 3:
            raise ValueError(
                f"Zone '{self.zone_id}' needs at least 3 points to form a "
                f"polygon, got {len(self.points)}"
            )

    def to_dict(self) -> dict:
        return {
            "zone_id": self.zone_id,
            "points": [[float(x), float(y)] for x, y in self.points],
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Zone":
        return cls(
            zone_id=d["zone_id"],
            points=[(p[0], p[1]) for p in d["points"]],
            label=d.get("label", ""),
        )

@dataclass
class ZoneSet:

    node_id: str
    zones: List[Zone] = field(default_factory=list)

    def add_zone(self, zone: Zone) -> None:
        if any(z.zone_id == zone.zone_id for z in self.zones):
            raise ValueError(f"duplicate zone_id '{zone.zone_id}' for node '{self.node_id}'")
        self.zones.append(zone)

    def remove_zone(self, zone_id: str) -> None:
        self.zones = [z for z in self.zones if z.zone_id != zone_id]

    def to_dict(self) -> dict:
        return {"node_id": self.node_id, "zones": [z.to_dict() for z in self.zones]}

    @classmethod
    def from_dict(cls, d: dict) -> "ZoneSet":
        return cls(node_id=d["node_id"], zones=[Zone.from_dict(z) for z in d.get("zones", [])])

    def save(self, path: str) -> None:
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(self.to_dict(), indent=2))

    @classmethod
    def load(cls, path: str) -> "ZoneSet":
        return cls.from_dict(json.loads(Path(path).read_text()))

    def to_mask(self, frame_shape: Tuple[int, int]) -> np.ndarray:

        h, w = frame_shape[0], frame_shape[1]
        mask = np.zeros((h, w), dtype=np.uint8)
        for zone in self.zones:
            pts = np.array(zone.points, dtype=np.int32).reshape(-1, 1, 2)
            cv2.fillPoly(mask, [pts], 255)
        return mask
