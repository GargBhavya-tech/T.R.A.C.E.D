import json
import sys
from pathlib import Path

REQUIRED_KEYS = {"node_id", "source_type", "source", "simulated_physical_zone", "adjacent_zone"}

def validate(config_path: str = "data/node_config.json"):
    data = json.loads(Path(config_path).read_text())
    nodes = data.get("nodes", [])

    if not nodes:
        raise ValueError("node_config.json has no nodes defined.")

    seen_ids = set()
    errors = []

    for i, node in enumerate(nodes):
        missing = REQUIRED_KEYS - node.keys()
        if missing:
            errors.append(f"node[{i}] missing keys: {missing}")
            continue
        if node["node_id"] in seen_ids:
            errors.append(f"duplicate node_id: {node['node_id']}")
        seen_ids.add(node["node_id"])
        if node["source_type"] not in ("webcam", "file"):
            errors.append(f"node {node['node_id']}: source_type must be 'webcam' or 'file', got {node['source_type']!r}")

    if errors:
        raise ValueError("Node config validation failed:\n  " + "\n  ".join(errors))

    print(f"OK: {len(nodes)} nodes validated.")
    clusters = {}
    for node in nodes:
        clusters.setdefault(node["adjacent_zone"], []).append(node["node_id"])
    for cluster, members in clusters.items():
        print(f"  cluster '{cluster}': {members}")

    return nodes

if __name__ == "__main__":
    try:
        validate()
    except ValueError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        sys.exit(1)
