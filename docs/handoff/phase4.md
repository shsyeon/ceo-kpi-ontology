# Phase 4 핸드오프 — 개선/인사이트

**작성일**: 2026-03-20
**담당**: @product-manager
**상태**: 완료 (Phase 3 Athena 실행 대기 중)

---

## 1. Phase 4 산출물 목록

| 산출물 | 경로 | 상태 |
|--------|------|------|
| relations.yaml 초안 | `schemas/relations.yaml` | 완료 (v0.1.0 draft) |
| Phase 4 핸드오프 | `docs/handoff/phase4.md` | 완료 (이 문서) |

---

## 2. relations.yaml 현황 (v0.1.0)

### 구성 요약

| 항목 | 수량 | 비고 |
|------|------|------|
| 노드 (metrics) | 26개 | 4개 도메인 전체 커버 |
| 엣지 (edges) | 31개 | 확정 13개 + 가설 18개 |
| 피드백 루프 | 6개 | Reinforcing 3 + Balancing 3 |
| Why Engine 탐색 규칙 | 5단계 우선순위 정의 | 중단 조건 5개 포함 |

### 확정 관계 (status: confirmed) — 13개

정의상 관계(inflow/outflow/derived_from)로 통계 검증 없이 즉시 Why Engine에서 사용 가능.

| 그룹 | 관계 IDs | 유형 |
|------|----------|------|
| subscriber 저량 방정식 | R-S001, R-S002 | inflow, outflow |
| PCR 산식 | R-S003, R-S004 | derived_from |
| NRS 산식 | R-S005, R-S006 | derived_from |
| DAU → WU | R-V002 | drives (정의상) |
| viewing ratio 산식 | R-V010, R-V011, R-V012, R-V013 | derived_from |
| 쇼츠 part_of | R-V014, R-V015 | part_of |
| content attribution | R-C001, R-C002 | context (정의상) |

### 가설 관계 (status: hypothesis) — 18개

Phase 3 correlation_analysis.py 실행 후 검증/수정/폐기 예정.

**Phase 3 최우선 검증 대상 (6개)**:

| 엣지 ID | 관계 | 근거 | 중요도 |
|---------|------|------|--------|
| R-V001 | DAU → con_WH | v1 r=0.918 (일별). 주간 재현 필수. elasticity=1.656 검증. | 최우선 |
| R-VS001 | con_WHPU → usr_PC | 핵심 해지 예측 경로. 직접 측정 없음. | 최우선 |
| R-VS002 | con_WHPU → usr_PCR | R-VS001 비율 버전. 함께 검증. | 최우선 |
| R-S001 | usr_PA → usr_PU | v1 r=0.573, lag 4일(일별). 주간 lag 재측정. | 높음 |
| R-T003 | stickiness → usr_PCR | 피드백 루프 R2/B1 핵심 연결 고리. | 높음 |
| R-SH001 | con_WGPS → usr_DAU | 쇼츠 루프 R3 완성 여부. 신규 데이터 필요. | 중간 |

---

## 3. 인사이트 리포트

### 3.1 핵심 발견 (v1 기반 + 도메인 지식)

**발견 1: DAU가 온톨로지 전체에서 가장 영향력 높은 레버**

v1에서 DAU → 총 시청시간 r=0.918, elasticity=1.656으로 가장 강한 인과관계를 기록했다.
온톨로지 구조에서 DAU는 R-V001(→WH), R-V002(→WU) 두 경로로 viewing 전체에 연결되며,
R1(성장 엔진)과 R2(플라이휠) 두 Reinforcing 루프의 시작점이다.
Why Engine 관점에서 "시청시간 감소 이유"를 역탐색하면 DAU가 1단계 원인으로 거의 항상 등장한다.

**발견 2: 해지 경로의 핵심 선행 지표는 con_WHPU (인당 시청시간)**

B1(이탈 압력) 루프의 핵심은 "구독자 증가 → 인당 시청시간 희석 → 이탈 증가"다.
이는 구독자 수 성장 자체가 내부적으로 인당 경험의 질을 희석시키는 구조적 위험을 내포한다.
con_WHPU는 usr_PCR보다 1-2주 선행하는 leading indicator로 작동할 가능성이 높다.
해지 알림이 도착하기 전에 con_WHPU 하락을 감지하면 선제 대응이 가능하다.

**발견 3: 온톨로지의 26개 노드 중 고립 노드 없음 — 커버리지 100% 달성**

모든 26개 메트릭이 최소 1개 이상의 관계로 연결되어 있다.
Why Engine이 임의의 메트릭을 타겟으로 받았을 때 항상 탐색 경로를 반환할 수 있는 구조다.
단, 가설 관계 18개는 Phase 3 검증 전까지 신뢰도 태그와 함께 제공되어야 한다.

### 3.2 구조적 위험 신호

**위험 1: B1 루프의 자기잠식 메커니즘**

usr_PU 성장이 con_WHPU 희석을 통해 usr_PCR 상승 압력을 만든다.
성장 속도가 빠를수록 인당 경험 품질 관리가 더 중요해진다.
모니터링 대시보드에서 usr_PU 성장률 대비 con_WHPU 추이를 반드시 함께 표시해야 한다.

**위험 2: B3 루프 — 신규 획득 상한 근접 시 경고 필요**

usr_RU(등록 사용자) 풀이 소진되면 usr_PA 신규 유입이 구조적으로 둔화된다.
Impact Tracer 구현 시 usr_RU 증가율 둔화를 B3 루프 활성화 신호로 설정해야 한다.

**위험 3: 57주 표본 한계 — 가설 관계의 과신 방지**

Granger 인과검정의 권장 표본은 100주 이상이다.
Phase 3 결과에서 p < 0.05를 충족하더라도 "통계적 선행 관계"로 표현하고,
경영적 인과 해석은 도메인 전문가 검토 후 확정해야 한다.

### 3.3 Phase 3 실행 후 예상 갱신 범위

| 시나리오 | 예상 변화 | relations.yaml 영향 |
|----------|----------|---------------------|
| v1 관계 70% 이상 재현 | R-V001, R-VS001 등 주요 가설 confirmed 전환 | elasticity 실측값 기입, v0.1.0 → v1.0 |
| v1 관계 50~70% 재현 | 일부 폐기, 주간 단위 신규 관계 발견 가능성 | 일부 deprecated, 신규 엣지 추가 |
| v1 관계 50% 미만 재현 | 온톨로지 피드백 루프 구조 재검토 필요 | Phase 2 회귀 검토 (범위 변경 의사결정 필요) |

---

## 4. 개선 제안서

### 4.1 Impact-Effort 매트릭스

```
High Impact
│
│  [구현 즉시]          [중기 계획]
│  con_WHPU 모니터링     그래프 시각화(D3.js)
│  Why Engine (5-Lite)  What-if 시뮬레이터
│  Impact Tracer        이상 신호 자동 알림
│
│  [빠른 개선]           [낮은 우선순위]
│  CEO 내러티브 개선     외부 이벤트 태그
│  응답 포맷 표준화      개인화 인과 모델
│
Low Impact
│─────────────────────────────────────
        Low Effort         High Effort
```

### 4.2 개선 제안 우선순위 (MoSCoW)

#### P0: 즉시 구현 (Phase 5-Lite)

**개선 1: Why Engine — NetworkX 기반 역방향 탐색**

- 현재 상태: relations.yaml 초안 완성. 구현 없음.
- 제안: NetworkX DiGraph로 31개 엣지를 로드, max_depth=3 BFS 역탐색 구현.
- 수용 기준: 임의의 metric_id 입력 시 3단계 이내 원인 체인 반환, 응답 5초 이내.
- 구현 복잡도: 낮음 (약 200-300 LOC Python).
- 근거: 26개 노드, 31개 엣지 — NetworkX로 충분. GNN/임베딩 불필요.

**개선 2: Impact Tracer — 탄성계수 기반 파급 효과 계산**

- 현재 상태: relations.yaml에 elasticity 필드 정의 완료. v1 추정값 1.656 포함.
- 제안: 순방향 탐색 + 탄성계수 체인 곱(chain multiplication)으로 파급 효과 정량화.
- 수용 기준: "DAU -5% 시 시청시간 변화 추정" 질문에 단계별 효과 수치 제공.
- 핵심 제약: Phase 3 전까지는 v1 elasticity(1.656)를 사용, 불확실성 명시.

**개선 3: relations.yaml 갱신 프로토콜 문서화**

- 현재 상태: validation_plan 섹션 포함. 프로토콜 미문서화.
- 제안: `docs/relations_update_guide.md` 작성 — DA가 Phase 3 결과로 YAML을 수정하는 절차.
- 수용 기준: 비개발자인 DA가 10분 내로 엣지 하나를 confirmed로 갱신 가능.

#### P1: Phase 5-Lite 완성도 강화

**개선 4: CEO 내러티브 생성 — 프롬프트 템플릿 설계**

- Why Engine 탐색 결과(체인 + 실측값)를 LLM 프롬프트에 주입하는 구조적 템플릿.
- 핵심 설계 원칙: 온톨로지 기반 사실만 주입, 자유 추론 차단, 불확실 관계는 명시.
- 출력 형식: 원인 요약(2-3문장) + 핵심 수치 + 권장 모니터링 지표.

**개선 5: con_WHPU 이상 감지 임계값 정의**

- relations.yaml의 con_WHPU → usr_PCR 경로가 경영 의사결정에 가장 중요.
- 주간 con_WHPU 변화율 임계값(예: -5% 이상)을 이탈 위험 경보 기준으로 설정.
- Phase 3 데이터 분포에서 3시그마 기준으로 임계값 도출 권장.

#### P2: 미래 고려사항

**개선 6: 그래프 시각화 (D3.js)**

- relations.yaml → JSON 변환 → 방향 그래프 인터랙티브 뷰.
- 경영진이 시각적으로 관계 구조를 탐색 가능.
- Phase 6+7 대시보드 구현 시 포함.

**개선 7: 외부 이벤트 컨텍스트 태그**

- 프로모션, 장애, 시즌 이벤트가 관계 추정에 편향을 줄 수 있음.
- 이벤트 발생 주차를 relations.yaml 또는 별도 events.yaml로 관리.
- Why Engine이 이벤트 주차를 컨텍스트로 포함하여 설명력 향상.

---

## 5. Phase 5 판단 — 5-Lite vs 5-Full

### 결론: Phase 5-Lite 권장

| 판단 기준 | 5-Lite | 5-Full |
|----------|--------|--------|
| 구현 방식 | NetworkX 그래프 탐색 + 룰베이스 | GNN, 그래프 임베딩, MLflow |
| 데이터 요건 | 31개 엣지 (이미 정의) | 대용량 학습 데이터 필요 |
| 응답 시간 | < 1초 (인메모리 탐색) | 추론 지연 발생 가능 |
| 해석 가능성 | 엣지별 근거 명시 가능 | 블랙박스 위험 |
| 유지보수 | YAML 편집으로 관계 갱신 | 모델 재학습 필요 |
| CEO 요구 부합 | 충분 (26개 메트릭, 57주 데이터 한계) | 과도한 복잡도 |

**5-Lite로 충분한 이유**:
- 온톨로지 노드 26개, 엣지 31개 — 그래프 탐색 복잡도 O(V+E)로 극히 낮음.
- "왜?" 질문의 핵심은 사전 정의된 관계를 신뢰도와 함께 탐색하는 것이지, 새로운 관계를 학습하는 것이 아님.
- 57주(1,482 데이터포인트)로는 ML 모델 학습이 과적합 위험이 높음.
- GNN 도입 시 유지보수 부담이 크고, 해석 가능성이 CEO 요구와 맞지 않음.

**5-Full 전환 조건** (미래):
- 주간 데이터 100주 이상 축적 후 그래프 학습 재검토.
- 26개 외 추가 메트릭(매출, 광고 등) 온톨로지 확장 시.

---

## 6. Phase 6+7 준비 — ceo-kpi-agent 통합 방식

### 6.1 통합 아키텍처

```
[CEO KPI Agent - Main Agent]
        ↓ "왜?" / "영향?" 패턴 감지
[Ontology Module — src/ontology/]
  ├── graph.py         (relations.yaml 로드 → NetworkX DiGraph)
  ├── why_engine.py    (역방향 BFS 탐색, max_depth=3)
  ├── impact_tracer.py (순방향 탐색 + elasticity 체인 계산)
  └── narrative.py     (체인 결과 → LLM 프롬프트 주입 → CEO 텍스트)
        ↓ 원인 체인 + Athena 실측값 요청
[기존 L1 쿼리 스킬 — ceo-kpi-agent/skills/]
        ↓ KPI 실측값 반환
[Narrative Generator → 최종 응답]
```

### 6.2 API 스펙 추가 (ceo-kpi-agent에 추가 예정)

Phase 6+7 시작 전 `docs/api-spec.md` 업데이트 항목:

**POST /kpi/why**

```
요청: { metric_id: "usr_PU", direction: "backward", max_depth: 3 }
응답: {
  target: { id: "usr_PU", value: 1250000, change_pct: -1.8 },
  chain: [
    { node: "usr_PC", relation: "outflow", confidence: "definitional", change_pct: +3.2 },
    { node: "con_WHPU", relation: "inverse", confidence: "high", lag_weeks: 1, change_pct: -8.1 }
  ],
  feedback_loops: ["B1"],
  narrative: "구독자 감소는 신규 유입 문제가 아닌 기존 구독자 이탈 심화에 기인합니다..."
}
```

**POST /kpi/impact**

```
요청: { metric_id: "usr_DAU", change_pct: -5.0, direction: "forward" }
응답: {
  source: { id: "usr_DAU", change_pct: -5.0 },
  impacts: [
    { node: "con_WH", estimated_change_pct: -8.28, elasticity: 1.656, confidence: "high", lag_weeks: 0 },
    { node: "stickiness", estimated_change_pct: -3.1, confidence: "medium", lag_weeks: 0 }
  ],
  warning: "elasticity 값은 v1 추정치입니다. Phase 3 검증 후 업데이트 예정."
}
```

### 6.3 통합 시 핵심 설계 원칙

1. **온톨로지 모듈 독립성 유지**: ceo-kpi-agent에서 `import ontology` 형태로 의존. 역방향 의존 금지.
2. **가설 관계 투명성**: API 응답에 `confidence` 필드 필수 포함. "hypothesis" 관계는 경고 태그.
3. **실측값 병렬 조회**: Why Engine 탐색과 Athena L1 쿼리는 병렬 실행하여 응답 지연 최소화.
4. **환각 방지**: narrative.py는 온톨로지 체인 결과만 LLM에 주입. 관계 없는 변수 자유 추론 차단.

---

## 7. QA 체크포인트

| 항목 | 기준 | 결과 |
|------|------|------|
| 26개 노드 전체 포함 | relations.yaml nodes에 26개 metric_id 정의 | PASS |
| 고립 노드 없음 | 각 노드 최소 1개 엣지 연결 | PASS |
| 관계 극성 일관성 | inflow=+, outflow=− 규칙 적용 | PASS |
| 산식 순환 없음 | derived_from 체인에 순환 없음 | PASS |
| 피드백 루프 노드 정합성 | 루프 내 노드 모두 nodes 섹션에 존재 | PASS |
| 탐색 규칙 완성도 | priority_order 5단계, stop_conditions 5개 | PASS |
| Phase 3 검증 계획 명시 | validation_plan 섹션 포함 | PASS |
| v1 근거 추적 가능 | v1_note 필드로 출처 명시 | PASS |

---

## 8. 다음 Phase 전달사항

### Phase 3 완료 후 즉시 수행 (by @data-analyst)

1. `analysis/correlation_analysis.py` 실행 (Athena CSV 필요)
2. 출력 결과에서 6개 우선 엣지(validation_plan.priority_edges_for_phase3) 검증값 추출
3. `schemas/relations.yaml` 업데이트:
   - correlation, p_value, elasticity 실측값 기입
   - status: hypothesis → confirmed / deprecated 전환
   - metadata.version "0.1.0" → "1.0.0", status "draft" → "validated"
4. 신규 발견 관계가 있으면 R-NEW-XXX 형식으로 추가

### Phase 5 담당 (@ai-developer)

- 모드: **5-Lite** (이유: 섹션 5 참조)
- 구현 대상: `src/ontology/graph.py`, `why_engine.py`, `impact_tracer.py`, `narrative.py`
- 입력: `schemas/relations.yaml` (Phase 3 갱신 후 v1.0)
- 핵심 제약: relations.yaml 구조 변경 없이 코드로만 구현. 데이터 변경은 YAML만.
- API 스펙: `docs/api-spec.md` 참조 (POST /kpi/why, POST /kpi/impact)
- 응답 시간 목표: P95 ≤ 10초 (Why Engine 탐색 + Athena 조회 포함)

### 범위 관리 주의사항

- Phase 5-Full(GNN, MLflow)은 이번 범위 제외. 요청 발생 시 섹션 5 판단 기준으로 재논의.
- D3.js 그래프 시각화는 Phase 6+7 대시보드 구현 시 검토. Phase 5에서 선행 구현 금지.
- 외부 이벤트 태그(events.yaml) 구현은 P2. Phase 5에서 고려하되 우선순위 최하위.

---

*작성: @product-manager | Phase 4 산출물 | 다음 단계: Phase 3 Athena 실행 → Phase 5 (5-Lite)*
