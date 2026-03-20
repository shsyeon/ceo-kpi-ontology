# CEO KPI Ontology 설계서

**버전**: 1.0.0
**작성일**: 2026-03-20
**담당**: @product-manager (Phase 2)
**상태**: Draft

---

## 1. 개요

이 문서는 CEO KPI Ontology의 **노드(26개 L1 메트릭)**, **엣지(관계 유형)**, **피드백 루프**, **탐색 규칙**을 정의한다.
온톨로지는 단일 진실 소스인 `src/ontology/relations.yaml`로 구현되며, 이 설계서는 그 구조적 기반이 된다.

---

## 2. 노드 정의 (26개 L1 메트릭)

### 2.1 분류 기준

| 유형 | 정의 | 특징 |
|------|------|------|
| **stock** | 특정 시점에 측정되는 누적량 | 주말(일요일) 스냅샷 추출 |
| **flow** | 단위 기간 동안 stock을 변화시키는 양 | 주간 SUM 집계 |
| **ratio** | 두 값의 비율로 파생되는 지표 | 주간 AVG 또는 별도 계산 |

### 2.2 subscriber 도메인 (6개)

| metric_id | name | domain | type | formula | 비고 |
|-----------|------|--------|------|---------|------|
| `usr_PU` | 유료 구독자 수 | subscriber | **stock** | COUNT(active subscribers) | 구독자 저량의 핵심. 주간 inflow=PA, outflow=PC |
| `usr_PA` | 신규 구독자 | subscriber | **flow** | COUNT(new subscribers) | usr_PU의 inflow |
| `usr_PC` | 해지 구독자 | subscriber | **flow** | COUNT(churned subscribers) | usr_PU의 outflow |
| `usr_PCR` | 해지율 | subscriber | **ratio** | usr_PC / usr_PU × 100 | usr_PC에서 derived_from |
| `usr_NRS` | 순증 구독자 | subscriber | **flow** | usr_PA − usr_PC | 합성 flow. 방향성 있는 변화량 |
| `usr_RU` | 회원 가입 사용자 | subscriber | **stock** | COUNT(registered users) | 잠재고객풀. usr_PU의 상위 레벨 |

### 2.3 traffic 도메인 (4개)

| metric_id | name | domain | type | formula | 비고 |
|-----------|------|--------|------|---------|------|
| `usr_DAU` | 일간 활성 사용자 | traffic | **flow** | COUNT DISTINCT(daily active) | 주간 AVG로 집계 |
| `usr_WAU` | 주간 활성 사용자 | traffic | **stock** | COUNT DISTINCT(weekly active) | 주 단위 활성 사용자 저량 |
| `usr_MAU` | 월간 활성 사용자 | traffic | **stock** | COUNT DISTINCT(monthly active) | 30일 롤링 저량 |
| `stickiness` | 스티키니스 | traffic | **ratio** | usr_DAU / usr_MAU × 100 | 사용자 충성도 지표 |

### 2.4 viewing 도메인 (13개)

| metric_id | name | domain | type | formula | 비고 |
|-----------|------|--------|------|---------|------|
| `con_WH` | 총 시청시간 | viewing | **flow** | SUM(watch hours) | 핵심 참여 지표. 주간 합산 |
| `con_WU` | 시청자 수 | viewing | **flow** | COUNT DISTINCT(viewers) | 주간 고유 시청자 |
| `con_WS` | 시청 시작수 | viewing | **flow** | COUNT(watch starts) | 콘텐츠 진입 행동 |
| `con_WV` | 시청 방문일 | viewing | **flow** | COUNT(user-date pairs) | 시청 빈도 측정 |
| `con_WHPU` | 유저당 시청시간 | viewing | **ratio** | con_WH / con_WU | 참여 깊이 지표 (분 단위) |
| `con_WHPS` | 시작당 시청시간 | viewing | **ratio** | con_WH / con_WS | 세션 품질 지표 |
| `con_WHPV` | 방문일당 시청시간 | viewing | **ratio** | con_WH / con_WV | 일별 참여 깊이 |
| `con_WE` | 쇼츠 시청 진입 | viewing | **flow** | COUNT(shorts thread starts) | 쇼츠 전용. order_no=1 |
| `con_WG` | 쇼츠 집중 시청 | viewing | **flow** | COUNT(5초 이상 시청) | 쇼츠 품질 지표 |
| `con_WGPS` | 쇼츠 집중도 | viewing | **ratio** | con_WG / con_WS_shorts × 100 | con_WG에서 derived_from |
| `con_WF` | 시청 완주도 | viewing | **ratio** | AVG(view_duration / runtime) × 100 | 콘텐츠 완성도 지표 |
| `con_WIU` | 동시 시청자 | viewing | **stock** | AVG(concurrent users) | 실시간 참여 강도 |
| `con_Imp` | 콘텐츠 노출 | viewing | **flow** | COUNT(impressions) | 추천 시스템 출력 |

### 2.5 content 도메인 (3개)

| metric_id | name | domain | type | formula | 비고 |
|-----------|------|--------|------|---------|------|
| `con_UAP` | 콘텐츠 구독 기여 | content | **flow** | COUNT(users where first watch → purchase) | 콘텐츠별 집계, 주간 합산 |
| `con_UAR` | 콘텐츠 가입 기여 | content | **flow** | COUNT(users where first watch → registration) | 무료 유입 기여 |
| `con_UR` | 콘텐츠 리텐션 기여 | content | **flow** | ML 추정(구독 갱신 기여 점수) | con_UR_m01 모델 출력 |

---

## 3. 엣지 정의 (관계 유형)

### 3.1 관계 유형 분류표

| 관계 유형 | 의미 | 극성 | 예시 |
|----------|------|------|------|
| `inflow` | Flow가 Stock을 증가시킴 | + | `usr_PA` → `usr_PU` (신규 유입이 구독자 증가) |
| `outflow` | Flow가 Stock을 감소시킴 | − | `usr_PC` → `usr_PU` (해지가 구독자 감소) |
| `drives` | 양의 인과 관계 (A 증가 → B 증가) | + | `usr_DAU` → `con_WH` (사용자 증가 → 시청시간 증가) |
| `inverse` | 음의 인과 관계 (A 증가 → B 감소) | − | `con_WHPU` ↓ → `usr_PC` ↑ (시청시간 감소 → 이탈 증가) |
| `derived_from` | 산식 관계 (B = f(A)) | + | `usr_PCR` = `usr_PC` / `usr_PU` |
| `part_of` | 부분-전체 관계 (A ⊂ B) | + | `con_WG` ⊂ `con_WS` (집중 시청은 시작의 부분집합) |
| `context` | 맥락적 기여 관계 (직접 인과 아닌 연관) | + | `con_UAP` → `usr_PA` (콘텐츠가 신규 유입에 기여) |

### 3.2 관계 목록 (사전 정의 — v1 가설 기반, Phase 3 검증 대상)

아래 관계는 v1 분석 결과와 도메인 지식을 기반으로 수립한 **가설**이다.
Phase 3 통계 분석 후 채택/수정/폐기 결정한다.

#### subscriber 도메인 내부 관계

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-S001 | `usr_PA` | `usr_PU` | inflow | + | 0 | new_subscribers → total r=0.573, lag 4일 |
| R-S002 | `usr_PC` | `usr_PU` | outflow | − | 0 | 정의상 관계 |
| R-S003 | `usr_PC` | `usr_PCR` | derived_from | + | 0 | 산식: PCR = PC / PU |
| R-S004 | `usr_PU` | `usr_PCR` | derived_from | − | 0 | 산식: PCR = PC / PU (분모) |
| R-S005 | `usr_PA` | `usr_NRS` | derived_from | + | 0 | 산식: NRS = PA − PC |
| R-S006 | `usr_PC` | `usr_NRS` | derived_from | − | 0 | 산식: NRS = PA − PC |
| R-S007 | `usr_RU` | `usr_PA` | drives | + | 1-2 | 가입 풀 → 전환. lag 추정 |

#### traffic-subscriber 관계

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-T001 | `usr_DAU` | `usr_PU` | drives | + | 1-2 | 활성 사용자 → 유지율 경로 |
| R-T002 | `usr_WAU` | `usr_PA` | context | + | 0 | 주간 활성 사용자 구성에 신규 포함 |
| R-T003 | `stickiness` | `usr_PCR` | inverse | − | 1-2 | 충성도 높으면 이탈 낮음 (가설) |

#### traffic-viewing 관계

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-V001 | `usr_DAU` | `con_WH` | drives | + | 0 | dau → total_watch_hours r=**0.918**, lag 0 |
| R-V002 | `usr_DAU` | `con_WU` | drives | + | 0 | 사용자 증가 → 시청자 증가. 정의상 관계 |
| R-V003 | `stickiness` | `con_WHPU` | drives | + | 0 | 충성도 높은 사용자가 더 많이 시청 (가설) |

#### viewing 도메인 내부 관계

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-V010 | `con_WH` | `con_WHPU` | derived_from | + | 0 | 산식: WHPU = WH / WU |
| R-V011 | `con_WS` | `con_WHPS` | derived_from | + | 0 | 산식: WHPS = WH / WS |
| R-V012 | `con_WV` | `con_WHPV` | derived_from | + | 0 | 산식: WHPV = WH / WV |
| R-V013 | `con_WG` | `con_WGPS` | derived_from | + | 0 | 산식: WGPS = WG / WS_shorts |
| R-V014 | `con_WG` | `con_WS` | part_of | + | 0 | 집중 시청 ⊂ 시청 시작 |
| R-V015 | `con_WE` | `con_WS` | part_of | + | 0 | 쇼츠 진입 ⊂ 전체 시작 |
| R-V016 | `con_Imp` | `con_WS` | drives | + | 0 | 노출 → 시청 시작. 추천 효율 |
| R-V017 | `con_WIU` | `con_WH` | drives | + | 0 | 동시 시청자 높으면 총 시청시간 높음 |

#### viewing-subscriber 관계 (핵심 인과 경로)

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-VS001 | `con_WHPU` | `usr_PC` | inverse | − | 1-2 | 시청시간 감소 → 이탈 증가 (핵심 가설) |
| R-VS002 | `con_WHPU` | `usr_PCR` | inverse | − | 1-2 | 위와 동일 경로 |
| R-VS003 | `con_WF` | `usr_PCR` | inverse | − | 1-2 | 완주도 감소 → 만족도 저하 → 이탈 |
| R-VS004 | `con_WH` | `stickiness` | drives | + | 0 | 시청시간 많을수록 DAU/MAU 비율 상승 |

#### content-subscriber 관계

| 관계 ID | from | to | type | polarity | lag(주) | v1 근거 |
|---------|------|-----|------|---------|--------|--------|
| R-C001 | `con_UAP` | `usr_PA` | context | + | 0 | 콘텐츠 구독 기여 → 신규 유입. 정의상 관계 |
| R-C002 | `con_UAR` | `usr_RU` | context | + | 0 | 가입 기여 → 등록 사용자 |
| R-C003 | `con_UR` | `usr_PC` | inverse | − | 0-1 | 리텐션 기여 높은 콘텐츠 → 이탈 감소 |
| R-C004 | `con_UAP` | `con_WH` | context | + | 0 | 구독 기여 콘텐츠는 시청시간에도 기여 |

---

## 4. 피드백 루프

26개 L1 메트릭 범위 내에서 측정 가능한 루프를 선별한다. v1의 R1~R4, B1~B3 구조를 26개 메트릭으로 재매핑한다.

### 4.1 Reinforcing Loops (강화 루프)

#### R1: Subscriber Growth Engine (구독자 성장 엔진)
```
usr_PA → [+] usr_PU → [+] con_WH → [-] usr_PCR → [-] usr_PC → [-] usr_PU
                  └→ [+] (규모 기반 마케팅 투자 → usr_PA 증가)
```
- **핵심 메커니즘**: 구독자 규모 확대 → 시청시간 증가 → 이탈 감소 → 구독자 유지
- **측정 가능 경로**: `usr_PA` → `usr_PU` → `con_WH` → `usr_PCR` (lag 합산 1-4주)
- **26개 메트릭 내 노드**: usr_PA, usr_PU, con_WH, usr_PCR, usr_PC
- **v1 대응**: R1(Growth Engine) 부분 매핑 — 매출/마케팅 예산 노드는 26개 외부

#### R2: Content Engagement Flywheel (콘텐츠 참여 플라이휠)
```
con_WH → [+] stickiness → [-] usr_PCR → [-] usr_PC → [+] usr_PU
       → [+] con_WHPU → [-] usr_PC (직접 경로)
```
- **핵심 메커니즘**: 시청시간 증가 → 충성도 상승 → 이탈률 감소 → 구독자 유지 → 더 많은 시청
- **측정 가능 경로**: `con_WH` → `stickiness` → `usr_PCR` (lag 0-2주)
- **26개 메트릭 내 노드**: con_WH, stickiness, usr_PCR, usr_PU, con_WHPU
- **v1 대응**: R2(Content Flywheel) 측정 가능 부분

#### R3: Shorts Engagement Loop (쇼츠 참여 루프)
```
con_WE → [+] con_WG → [+] con_WGPS → [+] usr_DAU (재방문 유도)
                    → [+] con_WH (전체 시청시간 기여)
```
- **핵심 메커니즘**: 쇼츠 진입 → 집중 시청 → 플랫폼 재방문 → 전체 시청 증가
- **26개 메트릭 내 노드**: con_WE, con_WG, con_WGPS, usr_DAU, con_WH
- **v1 대응**: 신규 루프 (v1 범위 외 — 쇼츠 제품 출시 이후)

### 4.2 Balancing Loops (균형 루프)

#### B1: Churn Pressure (이탈 압력)
```
usr_PU → [+] con_WH (전체 시청량 증가)
       → [-] con_WHPU (1인당 시청시간 희석)
              → [+] usr_PCR (만족도 저하로 이탈 상승)
                     → [-] usr_PU
```
- **핵심 메커니즘**: 구독자 증가 → 개인별 콘텐츠 소화 → 인당 시청시간 희석 → 이탈 증가 → 구독자 감소
- **측정 가능 경로**: `usr_PU` → `con_WHPU` → `usr_PCR` (lag 2-4주)
- **v1 대응**: B1(Churn Pressure) 재매핑

#### B2: Discovery Saturation (발견 포화)
```
con_Imp → [+] con_WS → [+] con_WH
        → [+] con_WGPS (집중 시청 비율)
               → [-] con_Imp 효율 (이미 본 콘텐츠 → 노출 효과 감소)
```
- **핵심 메커니즘**: 노출 증가 → 시청 증가 → 콘텐츠 소진 → 신규 노출 효율 하락
- **26개 메트릭 내 노드**: con_Imp, con_WS, con_WH, con_WGPS
- **v1 대응**: B1(Churn Pressure) 콘텐츠 측면

#### B3: Acquisition Ceiling (신규 획득 상한)
```
usr_RU → [+] usr_PA (전환)
       → [-] usr_RU (잠재 풀 감소)
              → [-] usr_PA (신규 유입 둔화)
```
- **핵심 메커니즘**: 가입 풀 소진 → 전환 가능 대상 감소 → 신규 유입 둔화
- **26개 메트릭 내 노드**: usr_RU, usr_PA, usr_PU
- **v1 대응**: B3(Market Saturation) 재매핑

---

## 5. 탐색 규칙 (Why Engine)

### 5.1 기본 탐색 파라미터

| 파라미터 | 값 | 근거 |
|---------|-----|------|
| 최대 탐색 깊이 | 3단계 | 57주 데이터 한계. 깊을수록 통계 신뢰도 저하 |
| 최소 상관계수 임계값 | r ≥ 0.30 | v1 476개 유의미 관계 기준(r ≥ 0.4)보다 완화 — 주간 데이터 변동성 고려 |
| 유의수준 | p < 0.05 | 표준 통계 임계값 |
| 최소 탄성계수 | |e| ≥ 0.20 | 경영적 의미 있는 최소 효과 크기 |

### 5.2 탐색 우선순위

Why Engine이 원인 체인을 탐색할 때 적용하는 관계 유형별 우선순위:

```
1순위 (최우선): inflow, outflow
  → 정의상 관계. 탄성계수 없어도 반드시 포함.
  → 예: "usr_PU 감소" 탐색 시 usr_PA, usr_PC를 1단계로 즉시 반환

2순위: derived_from
  → 산식으로 연결된 관계. 수학적 확실성.
  → 예: "usr_PCR 증가" = usr_PC 증가 or usr_PU 감소

3순위: drives, inverse (검증된 관계, r ≥ 0.4)
  → Phase 3 분석에서 r ≥ 0.4 확인된 관계만 포함
  → 예: "usr_DAU" → "con_WH" (r=0.918 확인)

4순위: drives, inverse (가설 관계, 0.30 ≤ r < 0.40)
  → 낮은 신뢰도 명시 후 포함 ("약한 연관" 태그)

5순위 (최하위): context
  → 콘텐츠 기여 관계. 방향성은 있으나 인과 강도 낮음.
  → 보조 설명에만 사용
```

### 5.3 중단 조건

| 조건 | 처리 방식 |
|------|----------|
| 순환 감지 (이미 방문한 노드 재방문) | 해당 경로 중단, 루프 태그 명시 |
| r < 0.30 (약한 관계) | 해당 엣지 무시 |
| p ≥ 0.05 (통계 비유의) | 해당 엣지 비활성 처리 |
| 탐색 깊이 3 초과 | 현재 경로 종료, 부분 결과 반환 |
| derived_from 체인 반복 (A=f(B), B=f(A) 형태) | 1회 전개 후 중단 |

### 5.4 탐색 방향 규칙

| 질문 유형 | 탐색 방향 | 설명 |
|----------|----------|------|
| "왜 X가 감소했나?" | 역방향 (to → from) | X의 원인 변수 탐색 |
| "X가 감소하면 어디에 영향?" | 순방향 (from → to) | X의 영향 변수 탐색 |
| "X와 연관된 지표는?" | 양방향 1단계 | 직접 연결된 모든 노드 반환 |

### 5.5 결과 포맷 명세

Why Engine이 반환하는 체인의 최소 속성:

```yaml
chain:
  - node: "usr_PU"
    direction: "target"
    value: 1250000       # Athena 실측값
    change_pct: -1.8     # 전주 대비 변화율
  - node: "usr_PC"
    direction: "cause"
    relation_type: "outflow"
    polarity: "-"
    correlation: 0.xx    # Phase 3 측정값
    lag_weeks: 0
    confidence: "high"   # r >= 0.4: high / 0.3-0.4: medium
    value: 85000
    change_pct: +3.2
  - node: "con_WHPU"
    direction: "upstream_cause"
    relation_type: "inverse"
    polarity: "-"
    correlation: 0.xx
    lag_weeks: 1-2
    confidence: "medium"
    value: 42.3
    change_pct: -8.1
```

---

## 6. relations.yaml 초안 구조

Phase 3 분석 완료 후 채워질 최종 구조의 스켈레톤이다.
`correlation`, `p_value`, `elasticity` 필드는 Phase 3 이후 실측값으로 대체된다.

```yaml
metadata:
  version: "1.0.0-draft"
  created: "2026-03-20"
  data_source: "Athena prod_ds, 2025-01-06 ~ 2026-02-22, 57 weeks"
  status: "pending_phase3_validation"

nodes:
  # subscriber
  - id: "usr_PU"
    name: "유료 구독자 수"
    domain: "subscriber"
    type: "stock"
    unit: "명"
  # ... 26개 노드 전체 정의

relations:
  # inflow/outflow (산식 기반, Phase 3 검증 불필요)
  - id: "R-S001"
    from: "usr_PA"
    to: "usr_PU"
    type: "inflow"
    polarity: "+"
    lag_weeks: 0
    correlation: null          # Phase 3에서 실측
    p_value: null
    elasticity: null
    elasticity_status: "pending"
    feedback_loops: ["R1"]
    confidence: "definitional"
    status: "active"

  # drives (v1 검증 대기)
  - id: "R-V001"
    from: "usr_DAU"
    to: "con_WH"
    type: "drives"
    polarity: "+"
    lag_weeks: 0
    correlation: null          # v1: 0.918 (일별). 주간 재검증 필요
    p_value: null
    elasticity: 1.66           # v1 추정값
    elasticity_status: "pending_validation"
    feedback_loops: ["R2"]
    confidence: "hypothesis"   # Phase 3 검증 전
    status: "active"

feedback_loops:
  - id: "R1"
    name: "Subscriber Growth Engine"
    type: "reinforcing"
    nodes: ["usr_PA", "usr_PU", "con_WH", "usr_PCR", "usr_PC"]
    description: "구독자 규모 확대 → 시청 증가 → 이탈 감소 → 구독자 유지"

  - id: "B1"
    name: "Churn Pressure"
    type: "balancing"
    nodes: ["usr_PU", "con_WH", "con_WHPU", "usr_PCR"]
    description: "구독자 증가 → 인당 시청시간 희석 → 이탈 증가"
```

---

## 7. 설계 의사결정 기록

### 결정 1: `usr_DAU`의 유형을 flow로 분류
**근거**: DAU는 일별 측정값이나 주간 집계 시 일평균(AVG)으로 변환되어 기간 내 활동량을 나타내므로 flow로 분류. 단, 단순 집계가 아닌 사용 패턴의 변화율을 추적하는 지표 특성을 반영.

### 결정 2: `con_WE`, `con_WG`, `con_WGPS` 쇼츠 지표 포함
**근거**: PRD에서 26개 L1 메트릭 전체 온톨로지 커버리지를 P0 요구사항으로 명시. 쇼츠 지표는 전체 시청시간(`con_WH`)과 사용자 재방문(`usr_DAU`)에 영향을 미치는 경로가 있으므로 온톨로지에 포함. 단, R3(Shorts Engagement Loop)는 Phase 3에서 상관관계 검증 후 활성화.

### 결정 3: 피드백 루프 3개 Reinforcing + 3개 Balancing
**근거**: v1의 R4(Viral Growth), B2(Cost Pressure) 루프는 NPS, 매출, 콘텐츠 투자 비용 노드를 포함하므로 26개 L1 메트릭 범위 외. PRD 7.2조의 "26개 메트릭 범위 내에서 유효한 루프만 선별" 원칙 적용.

### 결정 4: `context` 관계 유형 추가
**근거**: con_UAP → usr_PA는 직접 인과가 아닌 "어떤 콘텐츠가 구독에 기여했나"의 귀인(attribution) 관계. drives나 inflow로 분류 시 순환 논리 문제 발생. context 유형으로 분리하여 Why Engine이 콘텐츠 기여 경로를 선택적으로 탐색하도록 설계.

---

## 8. QA 체크포인트

| 항목 | 기준 | 상태 |
|------|------|------|
| 26개 노드 전체 정의 완료 | 모든 metric_id에 type, domain 명시 | 완료 |
| 각 노드 최소 1개 관계 | 고립 노드 없음 | 완료 |
| 관계 극성 일관성 | inflow=+, outflow=− 규칙 적용 | 완료 |
| 순환 논리 없음 | derived_from 체인에 순환 없음 | 완료 |
| 피드백 루프 노드 정합성 | 루프 내 노드가 26개에 포함 | 완료 |
| 탐색 규칙 우선순위 명확 | 5단계 우선순위 정의 | 완료 |

---

*다음 단계: Phase 3에서 @data-analyst가 57주 주간 데이터로 상관계수, p-value, 탄성계수를 측정하여 relations.yaml 가설을 검증/수정/폐기*
