# CEO KPI Ontology 데이터 추출 계획

**버전**: 1.0.0
**작성일**: 2026-03-20
**담당**: @product-manager (Phase 2)
**상태**: Draft — Phase 3 실행 대기

---

## 1. 개요

이 문서는 Phase 3에서 @data-analyst + @data-engineer가 실행할 데이터 추출 및 통계 분석의 전체 계획을 정의한다.
목적은 `ontology-design.md`의 관계 가설을 통계적으로 검증하여 `relations.yaml`에 실측 계수를 채우는 것이다.

### 1.1 추출 목표

| 항목 | 값 |
|------|-----|
| 기간 | 2025-01-06 (월) ~ 2026-02-22 (일) |
| 단위 | ISO 주간 (월요일 ~ 일요일) |
| 총 주수 | 57주 |
| 메트릭 수 | 26개 L1 표준 쿼리 |
| 총 데이터포인트 | 57 × 26 = 1,482개 (기본) |
| 저장 위치 | `data/weekly/` — CSV 포맷 |

### 1.2 데이터 소스

ceo-kpi-agent의 검증된 L1 표준 쿼리를 직접 활용한다. 신규 쿼리 작성 없이 기존 SQL 템플릿을 주간 단위로 파라미터화한다.

| 테이블 | 사용 메트릭 |
|--------|-----------|
| `prod_ds.subscriber_v2_snapshot` | usr_PU, usr_PA, usr_PC, usr_PCR, usr_NRS |
| `prod_ds.subscriber_v2_unlinked_snapshot` | usr_PU, usr_PA, usr_PC (보정) |
| `prod_de_neat.user_meta_v1__latest` | usr_RU |
| `prod_ds.user_session_v2_precook_02` | usr_DAU, usr_WAU, usr_MAU, stickiness |
| `prod_ds.watch_mart_v1_precook_02` | con_WH |
| `prod_de_neat.watchlog_agg_v1` | con_WU, con_WS, con_WV, con_WHPU, con_WHPS, con_WHPV |
| `prod_de_neat.watchlog_agg_v1_shorts` | con_WE, con_WG, con_WGPS |
| `prod_ds.watch_v1_plain_02` | con_WF |
| `prod_ds.watch_instant_v1_precook_vod_01` | con_WIU |
| `prod_ds.watch_v1_ua_precook_newbee` | con_UAP, con_UAR |
| `prod_ds.con_ur_v1_m01` | con_UR |

---

## 2. 메트릭별 주간 집계 방식

stock/flow/ratio 분류에 따라 집계 방식을 달리 적용한다.

### 2.1 집계 방식 분류

| 집계 유형 | 적용 메트릭 | 방법 |
|----------|-----------|------|
| **주말 스냅샷** | stock 지표 | 해당 주 일요일(마지막 날) 시점값 |
| **주간 SUM** | flow 지표 | 월~일 7일 합산 |
| **주간 AVG** | 일별 측정 flow, ratio | 7일 평균 |
| **주간 파생 계산** | ratio (분자/분모 합산 후 계산) | 주간 분자 SUM / 주간 분모 SUM |

### 2.2 메트릭별 상세 집계 명세

| metric_id | name | 집계 방식 | 구체적 방법 | 주의사항 |
|-----------|------|----------|-----------|---------|
| `usr_PU` | 유료 구독자 수 | 주말 스냅샷 | kst_time = 해당 주 일요일 | 3개 테이블 UNION 필요 |
| `usr_PA` | 신규 구독자 | 주간 SUM | 월~일 신규(user_state='신규') SUM | |
| `usr_PC` | 해지 구독자 | 주간 SUM | 월~일 해지(user_state='해지') SUM | |
| `usr_PCR` | 해지율 | 주간 파생 | 주간 PC_SUM / 주간 PU_평균 × 100 | 단순 일별 AVG 피할 것 |
| `usr_NRS` | 순증 구독자 | 주간 파생 | 주간 PA_SUM − 주간 PC_SUM | |
| `usr_RU` | 회원 가입 사용자 | 주간 SUM | 해당 주 신규 가입 사용자 수 | 누적이 아닌 주간 신규 사용 |
| `usr_DAU` | 일간 활성 사용자 | 주간 AVG | 7일 DAU 평균 | 요일 효과 존재 (주의) |
| `usr_WAU` | 주간 활성 사용자 | 주 단위 직접 | DATE_TRUNC('week') 기준 COUNT DISTINCT | |
| `usr_MAU` | 월간 활성 사용자 | 주간 측정 | 해당 주 일요일 기준 rolling 30일 | 주간 변동 미미할 수 있음 |
| `stickiness` | 스티키니스 | 주간 파생 | 주간 DAU_AVG / 주간 MAU_AVG × 100 | |
| `con_WH` | 총 시청시간 | 주간 SUM | 월~일 시청시간 합산 (시간 단위) | |
| `con_WU` | 시청자 수 | 주간 고유 | COUNT DISTINCT(user_no) 주간 | |
| `con_WS` | 시청 시작수 | 주간 SUM | Long + Short 시작 합산 | |
| `con_WV` | 시청 방문일 | 주간 SUM | 주간 user-date 조합 합산 | |
| `con_WHPU` | 유저당 시청시간 | 주간 파생 | 주간 WH / 주간 WU (분 단위) | 일별 평균의 평균 피할 것 |
| `con_WHPS` | 시작당 시청시간 | 주간 파생 | 주간 WH / 주간 WS (분 단위) | |
| `con_WHPV` | 방문일당 시청시간 | 주간 파생 | 주간 WH / 주간 WV (분 단위) | |
| `con_WE` | 쇼츠 진입 | 주간 SUM | order_no=1 이벤트 합산 | |
| `con_WG` | 쇼츠 집중 시청 | 주간 SUM | 5초 이상 시청 이벤트 합산 | |
| `con_WGPS` | 쇼츠 집중도 | 주간 파생 | 주간 WG / 주간 WE × 100 (WE가 기준) | |
| `con_WF` | 시청 완주도 | 주간 AVG | AVG(view_duration / runtime) 주평균 | 콘텐츠별이 아닌 전체 평균 |
| `con_WIU` | 동시 시청자 | 주간 AVG | AVG(concurrent_users) 주평균 | 피크타임 별도 추출 권장 |
| `con_Imp` | 콘텐츠 노출 | 주간 SUM | 주간 노출 이벤트 합산 | |
| `con_UAP` | 콘텐츠 구독 기여 | 주간 SUM | 주간 구독 기여 사용자 수 합산 | 보정 가중치 포함 |
| `con_UAR` | 콘텐츠 가입 기여 | 주간 SUM | 주간 가입 기여 사용자 수 합산 | |
| `con_UR` | 콘텐츠 리텐션 기여 | 주간 SUM | 주간 리텐션 기여 점수 합산 | ML 모델 출력 — 해석 주의 |

---

## 3. 추출 SQL 전략

### 3.1 추출 방식 선택

두 가지 방식을 비교하여 선택한다.

**방식 A: ceo-kpi-agent L1 스킬 반복 호출**
```python
# 57주 × 26개 = 1,482회 호출
for week_start, week_end in generate_weeks("2025-01-06", "2026-02-22"):
    for metric_id in ALL_26_METRICS:
        result = call_l1_skill(metric_id, week_start, week_end)
        store(result, week_start, metric_id)
```
- 장점: 기존 L1 쿼리 검증된 로직 재사용, 테이블별 파티션 필터 자동 적용
- 단점: API 호출 오버헤드, Athena 연결 1,482회

**방식 B: DATE_TRUNC 주간 GROUP BY 직접 SQL**
```sql
-- 예시: usr_PU 57주 일괄 추출
SELECT
    DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
    COUNT(DISTINCT user_no) AS usr_PU
FROM prod_ds.subscriber_v2_snapshot
WHERE kst_time >= '2025-01-06'
  AND kst_time <= '2026-02-22'
  AND user_state = '누적'
GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
ORDER BY week_start
```
- 장점: 1회 쿼리로 전체 57주 추출, 비용 효율적
- 단점: 각 테이블별 별도 쿼리 작성 필요, L1 쿼리 로직 일부 재구현

**권장**: 방식 B를 기본으로 하되, 복잡한 메트릭(usr_PU의 3-table UNION, con_UAP의 가중치 보정)은 방식 A 활용.
Athena 비용: 메트릭당 1회 쿼리 = 26회 실행, 테이블당 파티션 범위 1.3년 이내로 스캔 최적화.

### 3.2 파티션 필터 적용 규칙

| 테이블 | 파티션 컬럼 | 필터 예시 |
|--------|-----------|---------|
| subscriber_v2_snapshot | kst_time (DATE) | `kst_time BETWEEN '2025-01-06' AND '2026-02-22'` |
| user_session_v2_precook_02 | kst_time (DATE) | 동일 |
| watch_mart_v1_precook_02 | kst_time (DATE) | 동일 |
| watchlog_agg_v1 | utc_time (YYYY-MM-DD-HH) | KST 기준 변환 후 UTC 범위 적용 |
| watchlog_agg_v1_shorts | utc_time | 동일 |

**주의**: watchlog_agg_v1 계열은 `utc_time` 파티션 사용. KST 주간(월요일 00:00 KST ~ 일요일 23:59 KST)을 UTC로 변환하면 일요일 15:00 UTC ~ 다음주 일요일 14:59 UTC.

### 3.3 예상 쿼리 비용

| 메트릭 그룹 | 예상 스캔량 | 비고 |
|-----------|----------|------|
| subscriber 6개 | ~2GB/메트릭 | UNION 3-table, 1.3년 |
| traffic 4개 | ~1.5GB/메트릭 | user_session 파티션 효율적 |
| viewing 13개 | ~0.5-1GB/메트릭 | watchlog 파티션 dense |
| content 3개 | ~0.3GB/메트릭 | watch_mart + content_meta join |
| **합계 추정** | **~40GB** | 26회 쿼리 합산 |

10GB 제한 준수를 위해 메트릭별 1회 쿼리 실행 후 로컬 저장. **절대로 57주 × 26 = 1,482회 개별 쿼리 실행 금지** (비용 폭발).

---

## 4. 주간 데이터 파일 구조

```
data/
└── weekly/
    ├── raw/
    │   ├── subscriber_weekly.csv      # usr_PU, PA, PC, PCR, NRS, RU
    │   ├── traffic_weekly.csv         # usr_DAU, WAU, MAU, stickiness
    │   ├── viewing_weekly.csv         # con_WH, WU, WS, WV, WHPU, WHPS, WHPV
    │   ├── viewing_shorts_weekly.csv  # con_WE, WG, WGPS
    │   ├── viewing_advanced_weekly.csv # con_WF, WIU, Imp
    │   └── content_weekly.csv         # con_UAP, UAR, UR
    ├── merged/
    │   └── all_metrics_weekly.csv     # 전체 통합 (57 rows × 26+ cols)
    └── validated/
        └── all_metrics_weekly_clean.csv  # EDA 완료 후 QA 통과 버전
```

### 4.1 CSV 컬럼 명세 (merged 파일)

```
week_start,week_end,week_no,
usr_PU,usr_PA,usr_PC,usr_PCR,usr_NRS,usr_RU,
usr_DAU,usr_WAU,usr_MAU,stickiness,
con_WH,con_WU,con_WS,con_WV,con_WHPU,con_WHPS,con_WHPV,
con_WE,con_WG,con_WGPS,
con_WF,con_WIU,con_Imp,
con_UAP,con_UAR,con_UR
```

- `week_start`: ISO 주 월요일 (예: 2025-01-06)
- `week_end`: 해당 주 일요일 (예: 2025-01-12)
- `week_no`: 1~57 순번

---

## 5. 상관관계 분석 방법론

### 5.1 분석 단계

Phase 3에서 @data-analyst가 아래 순서로 실행한다.

```
Step 1: EDA (탐색적 데이터 분석)
  └ 결측값 확인 → 이상치 탐지 → 분포 검정 → 시계열 시각화

Step 2: 상관 분석
  └ Pearson (선형) + Spearman (비선형) → 26 × 26 상관행렬

Step 3: 시차 분석 (Cross-correlation)
  └ lag 1~4주 → 유의미한 선행 관계 후보 추출

Step 4: Granger 인과검정
  └ VAR 모델 / lag 1~4 → 방향성 있는 인과 관계 확인

Step 5: 탄성계수 추정
  └ OLS 회귀 (log-log) → 단위 변화 대비 반응 크기 측정

Step 6: v1 관계 검증
  └ v1 가설 vs 신규 결과 비교 → 채택/수정/폐기

Step 7: relations.yaml 업데이트
  └ 검증된 계수를 relations.yaml에 반영
```

### 5.2 Pearson / Spearman 상관 분석

**목적**: 26개 메트릭 간 선형/비선형 관계 강도 측정

| 파라미터 | 값 | 근거 |
|---------|-----|------|
| 유의 임계값 | r ≥ 0.40, p < 0.05 | v1 기준 유지 (476개 관계와 비교 가능하도록) |
| 비선형 검정 | Spearman 병행 | 주간 데이터는 선형성 가정 약할 수 있음 |
| 표본 수 | n = 57 | 최소 권장 n=30 충족. r ≥ 0.26 시 p < 0.05 |

**출력**: `analysis/results/02_correlation_matrix.csv` (26×26), 유의미한 쌍 목록

**주의사항**:
- 57주는 계절성 1회만 포함 (연간 주기). 계절성 제거 또는 명시 필요.
- 코로나 특수, 프로모션 이벤트 등 외부 충격이 있는 주는 별도 플래그.

### 5.3 시차 분석 (Lagged Cross-correlation)

**목적**: "A가 먼저 변화하고 B가 나중에 반응하는" 시차 인과 후보 발굴

**범위**: lag 0, 1, 2, 3, 4주 (57주 데이터로 lag=4 검정 가능, 유효 n=53)

**분석 대상 쌍** (ontology-design.md 관계 중 lag > 0인 것):

| 원인 | 결과 | 예상 lag | v1 참조 |
|------|------|---------|--------|
| usr_PA | usr_PU | 0주 (즉시 반영) | r=0.573, lag 4일 |
| usr_DAU | usr_PU | 1-2주 | 가설 |
| stickiness | usr_PCR | 1-2주 | 가설 |
| con_WHPU | usr_PC | 1-2주 | 핵심 가설 |
| con_WHPU | usr_PCR | 1-2주 | 핵심 가설 |
| con_WF | usr_PCR | 1-2주 | 가설 |
| con_UR | usr_PC | 0-1주 | 가설 |
| usr_RU | usr_PA | 1-2주 | 가설 |

**출력**: `analysis/results/02_lagged_correlations.csv`

### 5.4 Granger 인과검정

**목적**: 통계적 선행성(Granger causality) 확인. "A의 과거값이 B 예측에 유의미하게 기여하는가"

**조건**: 57주 데이터로 lag=4 검정 시 자유도 제약 있음. VAR(4) 모델 = 4×26 파라미터 → 표본 대비 파라미터 과다.

**권장 접근**:
1. 전체 26×26 Granger 검정 대신 **ontology-design.md의 우선 관계 30개**만 검정
2. lag 1~2 위주 (lag 3~4는 검정력 부족 명시)
3. VAR(1) 또는 VAR(2) 모델 사용

**해석 주의**:
- Granger 인과 = "통계적 선행성"이지 "진정한 인과관계"가 아님
- 결과는 항상 "X의 과거값이 Y 예측에 통계적으로 기여한다" 형태로 기술
- PRD 6.4조 준수: "통계적 연관"으로 표현, 경영적 해석은 별도 레이어

**출력**: `analysis/results/02_granger_causality.csv` (검정 통계량, p값, 유효 lag)

### 5.5 탄성계수 추정

**목적**: "A가 1% 변화할 때 B는 몇 % 변화하나"를 정량화하여 Impact Tracer에 공급

**방법**: OLS 회귀 (log-log 변환)

```python
# log-log 회귀: ln(Y) = α + β × ln(X) + ε
# β = 탄성계수 (X 1% 증가 → Y β% 증가)
import numpy as np
from scipy import stats

log_X = np.log(X)
log_Y = np.log(Y)
slope, intercept, r_value, p_value, std_err = stats.linregress(log_X, log_Y)
elasticity = slope  # β
```

**우선 추정 대상** (경영적 중요도 높은 관계):

| 관계 | 예상 탄성계수 | v1 참조값 | 재검증 목적 |
|------|------------|---------|-----------|
| usr_DAU → con_WH | ~1.66 | 1.656 (일별) | 주간 단위에서 변화 여부 |
| con_WHPU → usr_PCR | 음수 추정 | 없음 (신규) | 핵심 이탈 예측 계수 |
| con_WH → stickiness | ~0.5-1.0 | 없음 | 참여→충성도 |
| usr_PA → usr_PU | ~0.1-0.3 | 없음 | 유입 기여도 |
| stickiness → usr_PCR | 음수 추정 | 없음 | 충성도→이탈 |

**주의사항**:
- 주간 데이터는 stock 변수(usr_PU)가 느리게 변하므로 일별 대비 상관 약화 가능
- 이상치(프로모션 주간, 콘텐츠 출시 주간) 영향 확인 후 로버스트 회귀 병행
- R² < 0.50인 경우 탄성계수 사용 금지, "추정 불가" 처리

**출력**: `analysis/results/03_elasticity_estimates.csv` (관계 ID, 탄성계수, R², p값, 신뢰구간)

---

## 6. v1 관계 검증 프로토콜

### 6.1 v1 가설 채택/수정/폐기 기준

| 결과 | 기준 | 처리 방법 |
|------|------|----------|
| **채택** | 신규 데이터에서 p < 0.05 재현 + 방향성 일치 | relations.yaml 상태 "active", 신규 계수 반영 |
| **수정** | 방향성 일치 + 계수 차이 > 20% | 신규 계수로 업데이트, 이전 계수 주석 보존 |
| **폐기** | p ≥ 0.05 (3회 이상 lag에서 모두 비유의) | status: "deprecated", 비활성 |
| **신규 발견** | v1 미분석 + 신규 p < 0.05 | relations.yaml 신규 추가, source: "weekly_analysis_2025" |

### 6.2 v1 핵심 가설 검증 우선순위

| 순위 | v1 가설 | metric_id 매핑 | 검증 방법 |
|------|---------|--------------|---------|
| 1 | DAU → 시청시간 r=0.918 | usr_DAU → con_WH | Pearson + Granger |
| 2 | DAU 탄성계수 1.66 | usr_DAU → con_WH | log-log OLS |
| 3 | 신규가입 → 구독자 r=0.573, lag=4일 | usr_PA → usr_PU | Cross-correlation |
| 4 | subs_premium ↔ subs_d2c r=0.990 | 채널-티어 (26개 외) | 범위 외 |
| 5 | WOOWA ↔ Basic r=-0.983 | 채널-티어 (26개 외) | 범위 외 |

**참고**: v1의 채널별(KT, D2C, SKT 등) 분석은 26개 L1 메트릭에 채널 분해가 포함되어 있지 않아 이번 Phase 3 범위 밖. 필요 시 @data-analyst가 Phase 3에서 추가 판단.

---

## 7. EDA 체크리스트

Phase 3 @data-analyst가 반드시 확인해야 할 항목.

### 7.1 데이터 품질

| 항목 | 기준 | 조치 |
|------|------|------|
| 결측값 | < 5% | 선형 보간 (주간 데이터 연속성 가정) |
| 결측값 | 5-15% | 해당 메트릭 분석 제한, 결과에 명시 |
| 결측값 | > 15% | 해당 메트릭 분석 제외 |
| 이상치 | IQR × 3 초과 | 원인 파악 (프로모션/장애 여부) 후 처리 결정 |
| 음수값 | 0 이하 | 데이터 오류로 처리 (usr_NRS 제외 — 순감 가능) |

### 7.2 시계열 특성

| 항목 | 확인 방법 | 비고 |
|------|---------|------|
| 추세(Trend) | 선형 회귀 기울기 확인 | 강한 추세는 상관관계 왜곡 |
| 계절성(Seasonality) | FFT 또는 시각 검사 | 연간 1회 주기 가능 (57주 = 1.1년) |
| 단위근(Unit Root) | ADF 검정 | p < 0.05이면 정상 시계열 확인 |
| 자기상관 | ACF/PACF 플롯 | AR 특성이 Granger에 영향 |

**권장**: ADF 검정 결과 비정상(non-stationary)이면 1차 차분 후 분석. 원본과 차분 양쪽 결과 모두 기록.

### 7.3 분포 특성

| 메트릭 그룹 | 예상 분포 | 처리 |
|-----------|---------|------|
| 절대 규모 지표 (WH, PU 등) | 추세가 강한 우편향 | log 변환 후 분석 |
| 비율 지표 (PCR, stickiness 등) | 상대적으로 정상 | 원본 사용 |
| 쇼츠 지표 (WE, WG) | 신규 서비스라면 급성장 트렌드 | 차분 또는 변화율 사용 |

---

## 8. 분석 산출물 목록

Phase 3 완료 시 생성될 파일 목록.

| 파일 | 생성 단계 | 내용 |
|------|---------|------|
| `data/weekly/raw/*.csv` | Step 1 | 도메인별 주간 원본 데이터 |
| `data/weekly/merged/all_metrics_weekly.csv` | Step 1 | 통합 원본 |
| `data/weekly/validated/all_metrics_weekly_clean.csv` | Step 2 (EDA) | QA 통과 클린 데이터 |
| `analysis/results/01_eda_report.md` | Step 2 | 결측, 분포, 이상치 요약 |
| `analysis/results/02_correlation_matrix.csv` | Step 3 | 26×26 상관행렬 |
| `analysis/results/02_significant_pairs.csv` | Step 3 | r ≥ 0.40, p < 0.05 쌍 목록 |
| `analysis/results/02_lagged_correlations.csv` | Step 4 | 시차별 상관 분석 결과 |
| `analysis/results/02_granger_causality.csv` | Step 5 | Granger 검정 결과 |
| `analysis/results/03_elasticity_estimates.csv` | Step 6 | 탄성계수 추정값 |
| `analysis/results/04_v1_validation_report.md` | Step 7 | v1 가설 검증 결과 |
| `src/ontology/relations.yaml` | Step 8 | 검증된 계수 반영 완료 |

---

## 9. 리스크 및 대응 전략

| 리스크 | 가능성 | 영향도 | 대응 |
|--------|--------|--------|------|
| ADF 검정에서 비정상 시계열 다수 발견 | 높음 | 중 | 차분 후 분석. 결과 해석 시 "변화율 기반" 명시 |
| 57주로 Granger 검정력 부족 | 높음 | 중 | lag=1-2만 신뢰, lag=3-4는 "참고용"으로 처리. PRD 6.4조 준수 |
| v1 가설 재현율 50% 미만 | 중 | 높음 | PRD 9.1 R1 리스크 대응 — Phase 2에서 관계 체계 재설계 트리거 |
| con_WIU, con_WF 등 집계 파티션 스캔 초과 | 낮음 | 낮음 | LIMIT 추가 후 샘플 추출 → 전수 추출로 단계적 확장 |
| con_UAP의 no_watch_weight 보정 미적용 | 낮음 | 중 | L1 쿼리 내 가중치 로직 그대로 활용 (재구현 금지) |
| 쇼츠 지표(WE, WG) 서비스 출시 전 데이터 없음 | 중 | 낮음 | 쇼츠 서비스 출시 주차 확인 후 유효 기간 한정 분석 |

---

## 10. 분석 일정 (Phase 3)

| 단계 | 작업 | 담당 | 소요 시간 |
|------|------|------|---------|
| W1 | 주간 집계 SQL 작성 및 검증 | @data-engineer | 3일 |
| W1 | Athena 추출 실행 (26개 메트릭) | @data-analyst + @data-engineer | 2일 |
| W1 | EDA — 결측/이상치/분포 확인 | @data-analyst | 2일 |
| W2 | 상관 분석 (Pearson + Spearman) | @data-analyst | 2일 |
| W2 | 시차 분석 + Granger 검정 | @data-analyst | 2일 |
| W2 | 탄성계수 추정 + v1 검증 | @data-analyst | 2일 |
| W2 | relations.yaml 업데이트 | @data-analyst | 1일 |
| W2 | Phase 3 QA + 핸드오프 문서 | @qa-engineer | 1일 |

---

*다음 단계: Phase 3 (@data-analyst 리드) — `docs/handoff/phase2.md` 기반으로 데이터 추출 시작*
*검증 완료 시 `src/ontology/relations.yaml`에 실측 계수 반영 → Phase 4 온톨로지 확정*
