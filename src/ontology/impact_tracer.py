"""
Impact Tracer -- 순방향 영향 전파

"DAU가 10% 떨어지면 어디에 영향?" -> 연결된 메트릭들의 예상 변화량

탄성계수(elasticity) 기반 체인 계산:
  - elasticity 있으면: estimated_change = input_change * elasticity
  - inverse 관계면: 부호 반전
  - elasticity 없으면: 정량 추정 불가, confidence="low"
"""
from dataclasses import dataclass
from typing import Optional
from .graph import OntologyGraph


@dataclass
class ImpactNode:
    metric_id: str
    name: str
    relation: str
    estimated_change_pct: Optional[float]  # 탄성계수 기반 추정
    confidence: str  # "high"/"medium"/"low"
    depth: int
    status: str = "hypothesis"


@dataclass
class ImpactResult:
    source_metric: str
    source_name: str
    source_change_pct: float
    impacted_metrics: list[ImpactNode]
    summary: str


class ImpactTracer:
    def __init__(self, graph: OntologyGraph = None):
        self.graph = graph or OntologyGraph()
        self.max_depth = 2  # 영향 전파는 2단계까지 (설계 문서 기준)

    def trace(self, metric_id: str, change_pct: float) -> ImpactResult:
        """
        순방향 영향 전파.

        Args:
            metric_id: 변화가 발생한 메트릭
            change_pct: 변화율 (예: -10.0 = 10% 감소)
        """
        visited = set()
        impacts = self._propagate(metric_id, change_pct, depth=0, visited=visited)

        node_info = self.graph.get_node(metric_id) or {}
        source_name = node_info.get("name", metric_id)

        summary = self._generate_summary(source_name, change_pct, impacts)

        return ImpactResult(
            source_metric=metric_id,
            source_name=source_name,
            source_change_pct=change_pct,
            impacted_metrics=impacts,
            summary=summary,
        )

    def _propagate(self, metric_id, change_pct, depth, visited):
        """재귀적 순방향 전파"""
        if depth >= self.max_depth or metric_id in visited:
            return []

        visited.add(metric_id)
        successors = self.graph.get_successors(metric_id)

        impacts = []
        for succ_id, edge_data in successors:
            succ_info = self.graph.get_node(succ_id) or {}
            elasticity = edge_data.get("elasticity")
            relation = edge_data.get("relation", "unknown")
            polarity = edge_data.get("polarity", "+")
            status = edge_data.get("status", "hypothesis")

            # 예상 변화량 추정
            if elasticity is not None:
                # polarity 또는 relation 기반 부호 결정
                if polarity == "-" or relation in ("inverse", "outflow"):
                    est_change = -change_pct * elasticity
                else:
                    est_change = change_pct * elasticity

                if status == "confirmed":
                    confidence = "high"
                elif edge_data.get("confidence") == "high":
                    confidence = "high"
                else:
                    confidence = "medium"
            else:
                est_change = None
                confidence = "low"

            node = ImpactNode(
                metric_id=succ_id,
                name=succ_info.get("name", succ_id),
                relation=relation,
                estimated_change_pct=round(est_change, 1) if est_change is not None else None,
                confidence=confidence,
                depth=depth + 1,
                status=status,
            )
            impacts.append(node)

            # 재귀 전파: 추정치가 있고 영향이 유의미한 경우(> 1%)만
            if est_change is not None and abs(est_change) > 1.0:
                deeper = self._propagate(succ_id, est_change, depth + 1, visited.copy())
                impacts.extend(deeper)

        return impacts

    def _generate_summary(self, source_name, change_pct, impacts):
        """CEO용 영향 요약 생성"""
        direction = "감소" if change_pct < 0 else "증가"
        if not impacts:
            return f"{source_name} {abs(change_pct):.1f}% {direction} -- 영향받는 지표 없음"

        # 유의미한 영향만 추출 (추정치 > 3%)
        high_impacts = [
            i for i in impacts
            if i.estimated_change_pct is not None and abs(i.estimated_change_pct) > 3
        ]

        if not high_impacts:
            return (
                f"{source_name} {abs(change_pct):.1f}% {direction} -> "
                f"{len(impacts)}개 지표에 영향 (정량 추정 제한적, Phase 3 검증 필요)"
            )

        parts = [f"{source_name} {abs(change_pct):.1f}% {direction} 시 영향:"]
        for imp in high_impacts[:3]:
            arrow = "▼" if imp.estimated_change_pct < 0 else "▲"
            conf_tag = "" if imp.confidence == "high" else " [추정]"
            parts.append(f"  {imp.name} {arrow}{abs(imp.estimated_change_pct):.1f}%{conf_tag}")

        return " ".join(parts)

    def trace_with_segments(self, metric_id: str, change_pct: float) -> dict:
        """
        순방향 영향 전파 + 세그먼트 분해.

        예: trace_with_segments("usr_DAU", -5.0)
        → 기존 영향 체인 + "회원/비회원 DAU 중 어디에 더 영향?" 세그먼트 분해

        Returns:
            {
                "impact_result": ImpactResult (기존 영향 체인),
                "source_segments": [{metric_id, name}],
                "target_segment_impacts": {target_metric: [{segment, estimated_change}]}
            }
        """
        impact_result = self.trace(metric_id, change_pct)

        # 소스 메트릭의 세그먼트
        source_segments = []
        for seg_id in self.graph.get_segments(metric_id):
            node = self.graph.get_node(seg_id) or {}
            source_segments.append({"metric_id": seg_id, "name": node.get("name", seg_id)})

        # 영향받는 메트릭의 세그먼트 분해
        target_segment_impacts = {}
        for imp in impact_result.impacted_metrics:
            segments = self.graph.get_segments(imp.metric_id)
            if segments:
                seg_list = []
                for seg_id in segments:
                    node = self.graph.get_node(seg_id) or {}
                    seg_list.append({
                        "metric_id": seg_id,
                        "name": node.get("name", seg_id),
                        "parent_impact": imp.estimated_change_pct,
                    })
                target_segment_impacts[imp.metric_id] = seg_list

        return {
            "impact_result": impact_result,
            "source_segments": source_segments,
            "target_segment_impacts": target_segment_impacts,
        }
