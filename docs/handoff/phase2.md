# Phase 2 핸드오프 — 기획/설계

**완료일**: 2026-03-20
**리드**: @product-manager
**다음 담당**: @data-analyst (Phase 3 리드), @data-engineer (추출 지원)

---

## 산출물

| 파일 | 내용 |
|------|------|
| `docs/ontology-design.md` | 26개 노드 정의, 관계 유형, 피드백 루프, 탐색 규칙 |
| `docs/data-extraction-plan.md` | 주간 집계 방식, SQL 전략, 상관관계 분석 방법론, 분석 일정 |

---

## 핵심 의사결정

### 1. 노드 유형 분류 확정 (stock / flow / ratio)
- stock (4개): usr_PU, usr_RU, usr_WAU, usr_MAU, con_WIU — 시점값
- flow (15개): usr_PA, usr_PC, usr_NRS, usr_DAU, con_WH, con_WU, con_WS, con_WV, con_WE, con_WG, con_UAP, con_UAR, con_UR — 기간 합산
- ratio (7개): usr_PCR, stickiness, con_WHPU, con_WHPS, con_WHPV, con_WGPS, con_WF — 파생 비율
- usr_DAU는 일별 측정이지만 주간 AVG로 변환 → flow 분류

### 2. 관계 유형 7가지 확정
inflow, outflow, drives, inverse, derived_from, part_of, context.
특히 con_UAP → usr_PA는 직접 인과가 아닌 귀인(attribution) 관계이므로 context 유형 신설.

### 3. 피드백 루프: 3 Reinforcing + 3 Balancing
v1의 R4(Viral Growth), B2(Cost Pressure)는 매출/NPS 노드 의존 → 26개 메트릭 범위 외로 제외.
신규 루프 R3(Shorts Engagement Loop) 추가 — 쇼츠 제품 출시 이후 신규 경로.

### 4. 추출 방식: SQL DATE_TRUNC 일괄 추출 우선
57주 × 26개 = 1,482회 개별 쿼리 금지. 메트릭당 1회 DATE_TRUNC 쿼리로 57주 전체 추출.
예외: 3-table UNION(subscriber), 가중치 보정(con_UAP)은 L1 로직 재사용.

### 5. Granger 검정: lag 1-2 중심, 30개 관계 한정
57주 표본으로 전체 26×26 Granger 검정 시 자유도 부족. ontology-design.md의 우선 관계 30개만 검정.

---

## Phase 3 전달 컨텍스트

### 즉시 실행 항목

1. **주간 집계 SQL 작성**: `data-extraction-plan.md` 섹션 3의 방식 B 기준. 26개 메트릭 × 1회 쿼리.
2. **파티션 주의**: watchlog_agg_v1 계열은 UTC 파티션. KST 주간 → UTC 변환 적용 필수.
3. **저장 경로**: `data/weekly/raw/` — 도메인별 CSV 저장.
4. **EDA 우선 순서**: 결측값 → 이상치 → 단위근(ADF) → 추세/계절성.

### v1 가설 검증 우선순위

1위: usr_DAU → con_WH 탄성계수 (v1: 1.656 일별 → 주간 재측정)
2위: usr_PA → usr_PU 시차 관계 (v1: r=0.573, lag 4일 → 주간 lag=0-1)
3위: con_WHPU → usr_PCR 음의 관계 (v1에 없던 핵심 신규 가설)

### 블로킹 이슈 (Phase 3에서 판단 필요)

| 이슈 | 내용 | 판단 기준 |
|------|------|---------|
| 쇼츠 데이터 가용 기간 | con_WE, con_WG가 2025-01-06부터 데이터 있는지 불확실 | 첫 주 쿼리 후 확인 |
| usr_DAU 요일 편향 | 주간 AVG DAU에 주말/주중 비율 차이가 있을 경우 | 요일별 분포 시각화 |
| v1 재현율 < 50% | Phase 2 가설 30개 중 15개 미만 재현 시 | 관계 체계 재설계 (PM 판단) |

### 분석 스크립트 기대 위치

```
analysis/
├── 01_extract_weekly.py      # Phase 3 Step 1: 데이터 추출
├── 02_eda.py                 # Phase 3 Step 2: EDA
├── 03_correlation.py         # Phase 3 Step 3-4: 상관 + 시차 + Granger
├── 04_elasticity.py          # Phase 3 Step 5: 탄성계수
└── 05_validate_v1.py         # Phase 3 Step 6-7: v1 검증 + relations.yaml 업데이트
```

---

## QA 체크포인트

| 항목 | 결과 |
|------|------|
| 26개 노드 전체 정의 | PASS |
| 각 노드 최소 1개 관계 정의 | PASS |
| derived_from 순환 없음 | PASS |
| 피드백 루프 노드 26개 내 포함 여부 | PASS |
| 탐색 우선순위 5단계 명확 | PASS |
| 추출 전략 Athena 10GB 한도 준수 | PASS (예상 40GB는 26회 분산 — 회당 최대 2GB) |
| v1 가설과 신규 설계 연결성 | PASS |
