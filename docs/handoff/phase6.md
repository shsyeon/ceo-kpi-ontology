# Phase 6+7 핸드오프 — ceo-kpi-agent 통합

## 산출물
- `ceo-kpi-agent/src/ontology/` — 4개 파일 복사 (graph, why_engine, impact_tracer, __init__)
- `ceo-kpi-agent/schemas/relations.yaml` — 온톨로지 관계 정의
- `ceo-kpi-agent/src/api/routes.py` — POST /kpi/why, /kpi/impact 추가 (12 routes)
- `ceo-kpi-agent/src/api/schemas.py` — 6개 Pydantic 모델 추가
- `ceo-kpi-agent/docs/api-spec.md` — 업데이트

## 테스트 결과
- 온톨로지 import OK, API 12 routes
- why('usr_PU', 'decrease') → 3원인, 4루프
- trace('usr_DAU', -10.0) → 5영향, con_WH -16.6%
