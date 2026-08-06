from __future__ import annotations

import json
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "data" / "node_config.json"

class AdjacencyConfig:
    def __init__(self, config_path: str | Path = DEFAULT_CONFIG_PATH, nodes: list[dict] | None = None):
        if nodes is None:
            with open(config_path) as f:
                nodes = json.load(f)["nodes"]
        self.nodes = nodes

        self._zone_of: dict[str, str] = {n["node_id"]: n["adjacent_zone"] for n in nodes}
        self._by_zone: dict[str, set[str]] = {}
        for node_id, zone in self._zone_of.items():
            self._by_zone.setdefault(zone, set()).add(node_id)

    def is_adjacent(self, node_a: str, node_b: str) -> bool:
        if node_a not in self._zone_of or node_b not in self._zone_of:
            raise KeyError(f"unknown node(s): {node_a}, {node_b}")
        if node_a == node_b:
            return False
        return self._zone_of[node_a] == self._zone_of[node_b]

    def neighbors_of(self, node_id: str) -> set[str]:
        zone = self._zone_of.get(node_id)
        if zone is None:
            return set()
        return self._by_zone[zone] - {node_id}

    def all_node_ids(self) -> list[str]:
        return list(self._zone_of.keys())

if __name__ == "__main__":
    cfg = AdjacencyConfig()
    for node_id in cfg.all_node_ids():
        print(f"{node_id}: adjacent_to={sorted(cfg.neighbors_of(node_id))}")
    print("\nDONE WHEN (ticket #32): adjacency is queryable per node pair.")
