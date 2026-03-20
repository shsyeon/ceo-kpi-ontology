# Phase 1 핸드오프 — 기획

## 산출물
- `docs/prd.md` — PRD (배경, 시나리오, MoSCoW, KPI, 데이터 전략, 아키텍처)

## 핵심 의사결정
- v1 데이터 불신뢰 → ceo-kpi-agent 26개 L1 스킬로 새 데이터 추출
- 주간 집계, 2025-01 ~ 2026-02 (57주)
- relations.yaml을 단일 진실 소스로 설계
- ML 예측 모델은 Won't Have (5-Lite 유지)

## 다음 Phase 2 주의사항
- 26개 메트릭의 주간 집계 SQL 가능성 검증
- 57주 데이터로 Granger 검정력 추정
- v1 탄성계수 재검증 방법론 확인
