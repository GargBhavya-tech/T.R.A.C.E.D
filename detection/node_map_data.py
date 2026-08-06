from __future__ import annotations

from dataclasses import dataclass, field

from detection.escalation import CorrelationStatus, EscalationResult

@dataclass
class NodeMapNode:
    node_id: str
    status: str = "NORMAL"

@dataclass
class NodeMapEdge:
    node_a: str
    node_b: str
    status: str

@dataclass
class NodeMapData:
    nodes: dict[str, NodeMapNode] = field(default_factory=dict)
    edges: list[NodeMapEdge] = field(default_factory=list)

    def to_dict(self) -> dict:

        return {
            "nodes": [
                {"node_id": n.node_id, "status": n.status} for n in self.nodes.values()
            ],
            "edges": [
                {"node_a": e.node_a, "node_b": e.node_b, "status": e.status}
                for e in self.edges
            ],
        }

def build_node_map(all_node_ids: list[str], escalation_results: list[EscalationResult]) -> NodeMapData:
    data = NodeMapData()
    for node_id in all_node_ids:
        data.nodes[node_id] = NodeMapNode(node_id=node_id, status="NORMAL")

    for result in escalation_results:
        a_id = result.matched_pair.alert_a.node_id
        b_id = result.matched_pair.alert_b.node_id
        status_str = result.status.value

        data.edges.append(NodeMapEdge(node_a=a_id, node_b=b_id, status=status_str))

        data.nodes[a_id].status = status_str
        data.nodes[b_id].status = status_str

    return data
