# Phase 3 핸드오프 — 분석

## 산출물
- `analysis/extract_weekly_metrics.py` — 26개 메트릭 주간 추출 (8개 도메인 SQL)
- `analysis/correlation_analysis.py` — 상관/인과/탄성 분석 파이프라인

## 핵심 의사결정
- DATE_TRUNC GROUP BY 방식 (메트릭당 1회 쿼리, 총 8회)
- stock: 주말 스냅샷, flow: 주간 SUM, ratio: 분자/분모 합산 후 계산
- Granger lag 1~4주, 15개 우선순위 관계 쌍 검정
- v1 검증 기준: 20% 차이 → 채택/수정/폐기 판정

## Phase 4 전달사항
- Athena 실행 → CSV → correlation_analysis.py 순서
- statsmodels 설치 필요
- relations.yaml 자동 생성 기능 포함
