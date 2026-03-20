# Phase 5 핸드오프 — 온톨로지 엔진

## 산출물
- `src/ontology/graph.py` — OntologyGraph (NetworkX DiGraph, 26노드 30엣지)
- `src/ontology/why_engine.py` — WhyEngine (역방향 원인 추론, depth 3)
- `src/ontology/impact_tracer.py` — ImpactTracer (순방향 영향 전파, depth 2)
- `src/ontology/__init__.py` — 패키지 초기화

## 테스트 결과
- Graph: 26 nodes, 30 edges, confirmed 15, hypothesis 15
- why('usr_PU', 'decrease') → 3개 원인, 4개 피드백 루프
- trace('usr_DAU', -10.0) → 5개 영향, con_WH -16.6%

## Phase 6+7 전달사항
- ceo-kpi-agent에 통합: src/ontology/ 복사 + API 2개 추가
- POST /kpi/why, POST /kpi/impact 엔드포인트
- MainAgent가 "왜?" 질문 감지 시 WhyEngine 호출
