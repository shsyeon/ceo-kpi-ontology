"""
메트릭 관계 그래프 (Metric Ontology Graph)

relations.yaml을 NetworkX DiGraph로 로딩하고,
노드/엣지 탐색, 경로 탐색, 이웃 조회 기능을 제공합니다.
"""
import yaml
import networkx as nx
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


@dataclass
class MetricNode:
    metric_id: str
    name: str
    domain: str
    type: str  # stock/flow/ratio
    unit: str
    description: str


@dataclass
class RelationEdge:
    edge_id: str
    source: str  # metric_id or list
    target: str
    relation: str  # inflow/outflow/drives/inverse/derived_from/context/part_of
    status: str  # confirmed/hypothesis
    correlation: Optional[float] = None
    elasticity: Optional[float] = None
    lag_weeks: Optional[int] = None
    description: str = ""


class OntologyGraph:
    def __init__(self, relations_path: str = None):
        """relations.yaml 경로. None이면 기본 경로 사용."""
        if relations_path is None:
            relations_path = str(Path(__file__).parent.parent.parent / "schemas" / "relations.yaml")
        self.graph = nx.DiGraph()
        self._raw = {}
        self._load(relations_path)

    def _load(self, path: str):
        """YAML 로딩 -> NetworkX 그래프 구성"""
        with open(path, encoding="utf-8") as f:
            self._raw = yaml.safe_load(f)

        # 노드 추가 — nodes는 metric_id를 key로 하는 dict
        for metric_id, info in self._raw.get("nodes", {}).items():
            self.graph.add_node(metric_id, **info)

        # 세그먼트 노드 추가 (v2.0+)
        for metric_id, info in self._raw.get("segment_nodes", {}).items():
            info["is_segment"] = True
            self.graph.add_node(metric_id, **info)

        # 엣지 추가 — edges는 list of dict, 키는 'from'/'to'
        for edge in self._raw.get("edges", []):
            self._add_edge(edge)

        # 세그먼트 엣지 추가 (v2.0+)
        for edge in self._raw.get("segment_edges", []):
            self._add_edge(edge)

    def _add_edge(self, edge: dict):
        """단일 엣지를 그래프에 추가"""
        source = edge.get("from")
        target = edge.get("to")
        if not source or not target:
            return
        edge_attrs = {k: v for k, v in edge.items() if k not in ("from", "to")}
        if isinstance(source, list):
            for s in source:
                self.graph.add_edge(s, target, **edge_attrs)
        else:
            self.graph.add_edge(source, target, **edge_attrs)

    def get_node(self, metric_id: str) -> Optional[dict]:
        """노드 정보 조회"""
        if metric_id in self.graph:
            return dict(self.graph.nodes[metric_id])
        return None

    def get_predecessors(self, metric_id: str) -> list[tuple[str, dict]]:
        """이 메트릭에 영향을 주는 노드들 (원인) — 역방향 탐색"""
        result = []
        for pred in self.graph.predecessors(metric_id):
            edge_data = dict(self.graph.edges[pred, metric_id])
            result.append((pred, edge_data))
        return result

    def get_successors(self, metric_id: str) -> list[tuple[str, dict]]:
        """이 메트릭이 영향을 주는 노드들 (결과) — 순방향 탐색"""
        result = []
        for succ in self.graph.successors(metric_id):
            edge_data = dict(self.graph.edges[metric_id, succ])
            result.append((succ, edge_data))
        return result

    def get_path(self, source: str, target: str) -> list[str]:
        """두 노드 간 최단 경로"""
        try:
            return nx.shortest_path(self.graph, source, target)
        except nx.NetworkXNoPath:
            return []
        except nx.NodeNotFound:
            return []

    def get_feedback_loops(self) -> dict:
        """피드백 루프 목록 (dict keyed by loop id)"""
        return self._raw.get("feedback_loops", {})

    def get_why_rules(self) -> dict:
        """Why Engine 탐색 규칙"""
        return self._raw.get("why_rules", {})

    def get_segments(self, parent_metric: str) -> list[str]:
        """특정 메트릭의 세그먼트 노드 목록 반환"""
        return [
            n for n, d in self.graph.nodes(data=True)
            if d.get("parent") == parent_metric
        ]

    def is_segment(self, metric_id: str) -> bool:
        """세그먼트 노드 여부"""
        if metric_id not in self.graph:
            return False
        return self.graph.nodes[metric_id].get("is_segment", False)

    def get_parent(self, metric_id: str) -> Optional[str]:
        """세그먼트 노드의 상위(집계) 메트릭 반환"""
        if metric_id not in self.graph:
            return None
        return self.graph.nodes[metric_id].get("parent")

    def summary(self) -> dict:
        """그래프 요약 통계"""
        nodes_data = list(self.graph.nodes(data=True))
        segment_count = sum(1 for _, d in nodes_data if d.get("is_segment"))
        return {
            "nodes": self.graph.number_of_nodes(),
            "aggregate_nodes": self.graph.number_of_nodes() - segment_count,
            "segment_nodes": segment_count,
            "edges": self.graph.number_of_edges(),
            "confirmed_edges": len([
                1 for u, v, d in self.graph.edges(data=True)
                if d.get("status") == "confirmed"
            ]),
            "hypothesis_edges": len([
                1 for u, v, d in self.graph.edges(data=True)
                if d.get("status") == "hypothesis"
            ]),
            "domains": list(set(
                d.get("domain", "unknown")
                for n, d in nodes_data
            )),
        }
