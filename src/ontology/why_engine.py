"""
Why Engine -- 역방향 원인 추론

"구독자가 줄었는데 왜?" -> usr_PU 감소 -> 원인 체인 탐색

탐색 우선순위 (ontology-design.md 섹션 5.2):
  1순위: inflow, outflow (정의상 관계)
  2순위: derived_from (산식 관계)
  3순위: drives, inverse (r >= 0.4, confirmed)
  4순위: drives, inverse (0.3 <= r < 0.4, hypothesis)
  5순위: context (보조 설명)
"""
from dataclasses import dataclass, field
from typing import Optional
from .graph import OntologyGraph


@dataclass
class CauseChainNode:
    metric_id: str
    name: str
    relation: str  # 이 노드가 타겟에 미치는 관계 유형
    depth: int
    correlation: Optional[float] = None
    elasticity: Optional[float] = None
    status: str = "hypothesis"
    confidence: str = "low"
    children: list = field(default_factory=list)  # 더 깊은 원인들


@dataclass
class WhyResult:
    target_metric: str
    target_name: str
    direction: str  # "decrease" or "increase"
    cause_chain: list[CauseChainNode]
    feedback_loops: list[dict]  # 관련 피드백 루프
    summary: str  # CEO용 1줄 요약


class WhyEngine:
    # 관계 유형별 우선순위 (낮을수록 높은 우선순위)
    RELATION_PRIORITY = {
        "inflow": 1,
        "outflow": 1,
        "derived_from": 2,
        "drives": 3,
        "inverse": 3,
        "part_of": 4,
        "context": 5,
    }

    def __init__(self, graph: OntologyGraph = None):
        self.graph = graph or OntologyGraph()
        rules = self.graph.get_why_rules()
        traversal = rules.get("traversal", {})
        self.max_depth = traversal.get("max_depth", 3)
        self.min_correlation = traversal.get("min_correlation", 0.3)

    def why(self, metric_id: str, direction: str = "decrease") -> WhyResult:
        """
        역방향 원인 탐색.

        Args:
            metric_id: 변화가 관찰된 메트릭 (예: usr_PU)
            direction: "decrease" 또는 "increase"

        Returns:
            WhyResult with cause chain
        """
        visited = set()
        cause_chain = self._trace_causes(metric_id, direction, depth=0, visited=visited)

        # 관련 피드백 루프 찾기
        loops = self._find_related_loops(metric_id)

        node_info = self.graph.get_node(metric_id) or {}
        target_name = node_info.get("name", metric_id)

        summary = self._generate_summary(metric_id, target_name, direction, cause_chain)

        return WhyResult(
            target_metric=metric_id,
            target_name=target_name,
            direction=direction,
            cause_chain=cause_chain,
            feedback_loops=loops,
            summary=summary,
        )

    def _trace_causes(self, metric_id, direction, depth, visited):
        """재귀적 원인 탐색 (역방향: predecessors)"""
        if depth >= self.max_depth or metric_id in visited:
            return []

        visited.add(metric_id)
        predecessors = self.graph.get_predecessors(metric_id)

        # 우선순위 정렬: relation type 기준
        predecessors.sort(key=lambda x: self._priority_score(x[1]))

        causes = []
        for pred_id, edge_data in predecessors:
            corr = edge_data.get("correlation")
            # min_correlation 필터: correlation이 측정된 경우만 적용
            # null(미측정)이면 통과 (Phase 3 전이므로 대부분 null)
            if corr is not None and abs(corr) < self.min_correlation:
                continue

            pred_info = self.graph.get_node(pred_id) or {}

            node = CauseChainNode(
                metric_id=pred_id,
                name=pred_info.get("name", pred_id),
                relation=edge_data.get("relation", "unknown"),
                depth=depth + 1,
                correlation=corr,
                elasticity=edge_data.get("elasticity"),
                status=edge_data.get("status", "hypothesis"),
                confidence=edge_data.get("confidence", "low"),
                children=self._trace_causes(pred_id, direction, depth + 1, visited.copy()),
            )
            causes.append(node)

        return causes

    def _priority_score(self, edge_data):
        """엣지 우선순위 점수 (낮을수록 높은 우선순위)"""
        relation = edge_data.get("relation", "context")
        base = self.RELATION_PRIORITY.get(relation, 6)

        # confirmed 관계는 같은 유형 내에서 우선
        if edge_data.get("status") == "confirmed":
            return base
        # hypothesis는 confidence에 따라 세분화
        confidence = edge_data.get("confidence", "low")
        if confidence == "high":
            return base + 0.1
        elif confidence == "medium":
            return base + 0.5
        else:
            return base + 0.9

    def _find_related_loops(self, metric_id):
        """메트릭이 포함된 피드백 루프"""
        loops = self.graph.get_feedback_loops()
        related = []
        for loop_id, loop_data in loops.items():
            if isinstance(loop_data, dict):
                nodes = loop_data.get("nodes", [])
                if metric_id in nodes:
                    related.append({"id": loop_id, **loop_data})
        return related

    def _generate_summary(self, metric_id, name, direction, causes):
        """CEO용 요약 생성"""
        if not causes:
            return f"{name} {direction} 원인을 파악할 수 없습니다."

        dir_kr = "감소" if direction == "decrease" else "증가"

        # confirmed 관계 우선, 없으면 전체에서 상위 2개
        top_causes = [c for c in causes if c.status == "confirmed"][:2]
        if not top_causes:
            top_causes = causes[:2]

        rel_descriptions = {
            "inflow": "유입 변화",
            "outflow": "유출 변화",
            "drives": "연동 변화",
            "inverse": "역관계 변화",
            "derived_from": "산식 연동",
            "part_of": "부분 변화",
            "context": "맥락 기여",
        }

        parts = [f"{name} {dir_kr} 주요 원인:"]
        for i, c in enumerate(top_causes, 1):
            rel_desc = rel_descriptions.get(c.relation, c.relation)
            conf_tag = "" if c.status == "confirmed" else " [가설]"
            parts.append(f"{i}. {c.name} ({rel_desc}){conf_tag}")

        return " ".join(parts)

    def why_segment(self, metric_id: str, direction: str = "decrease") -> dict:
        """
        세그먼트 드릴다운: 집계 메트릭의 원인을 세그먼트 수준까지 분해.

        예: why_segment("usr_PU", "decrease")
        → 기존 원인 체인 + "프리미엄/스탠다드/베이직/광고형 중 어디서 감소?"

        Returns:
            {
                "why_result": WhyResult (기존 원인 체인),
                "segments": [{"metric_id": ..., "name": ..., "parent": ...}],
                "segment_causes": {segment_id: [CauseChainNode, ...]}
            }
        """
        # 1. 기존 원인 체인
        why_result = self.why(metric_id, direction)

        # 2. 이 메트릭의 세그먼트 조회
        segments = self.graph.get_segments(metric_id)
        segment_info = []
        for seg_id in segments:
            node = self.graph.get_node(seg_id) or {}
            segment_info.append({
                "metric_id": seg_id,
                "name": node.get("name", seg_id),
                "parent": metric_id,
            })

        # 3. 각 세그먼트의 원인 탐색 (depth 1만)
        segment_causes = {}
        for seg_id in segments:
            preds = self.graph.get_predecessors(seg_id)
            causes = []
            for pred_id, edge_data in preds:
                if pred_id == metric_id:
                    continue  # 부모→자식 composition 엣지 스킵
                pred_info = self.graph.get_node(pred_id) or {}
                causes.append(CauseChainNode(
                    metric_id=pred_id,
                    name=pred_info.get("name", pred_id),
                    relation=edge_data.get("relation", "unknown"),
                    depth=1,
                    correlation=edge_data.get("correlation"),
                    elasticity=edge_data.get("elasticity"),
                    status=edge_data.get("status", "hypothesis"),
                    confidence=edge_data.get("confidence", "low"),
                ))
            if causes:
                segment_causes[seg_id] = causes

        return {
            "why_result": why_result,
            "segments": segment_info,
            "segment_causes": segment_causes,
        }
