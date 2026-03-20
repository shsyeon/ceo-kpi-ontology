# Iteration 3 기획 — 세그먼트 확장 분석

> **상태**: 기획 완료, 다음 세션에서 `/run-phase iterate`로 실행
> **목표**: 21개 전체 지표 → 50~80개 세그먼트 변수로 확장, 세분화된 인과 네트워크 구축

---

## 1. 왜 세그먼트가 필요한가

### 현재 한계

```
현재: "DAU가 떨어지면 4주 후 구독자가 줄어든다"
      → 맞는 말이지만, 누가? 왜? 어디서?를 모름

세그먼트: "모바일 비회원 DAU가 떨어지고 → D2C 베이직 신규구독이 줄었다
           → 드라마 시청시간 감소가 원인, TV 시청은 유지"
          → 구체적 처방 가능: 모바일 드라마 추천 강화
```

### 기대 효과

| 전 | 후 |
|-----|------|
| "콘텐츠가 구독을 만든다" | "**드라마 장르**가 **D2C 프리미엄** 구독을 만든다" |
| "DAU가 구독자의 선행지표" | "**모바일 회원 DAU**가 **베이직 상품** 구독자의 선행지표" |
| "해지가 늘었다" | "**KT 채널 AVOD** 해지가 늘었는데, **TV 예능 시청** 감소와 연관" |

---

## 2. 세그먼트 차원 정의

### 2-1. 트래픽 세그먼트 (is_90d_member 기반)

| 변수 | 한글명 | SQL 조건 | 테이블 |
|------|--------|---------|--------|
| usr_DAU_member | DAU 회원 | `is_90d_member = true` | user_session_v2_precook_02 |
| usr_DAU_nonmember | DAU 비회원 | `is_90d_member = false` | user_session_v2_precook_02 |
| usr_WAU_member | WAU 회원 | `is_90d_member = true` | user_session_v2_precook_02 |
| usr_WAU_nonmember | WAU 비회원 | `is_90d_member = false` | user_session_v2_precook_02 |

> 기존 쿼리에 `CASE WHEN is_90d_member THEN ...` 추가로 추출 가능

### 2-2. 구독자 세그먼트 (prod_group 기반)

| 변수 | 한글명 | SQL 조건 |
|------|--------|---------|
| usr_PU_premium | 프리미엄 구독자 | `prod_group = '프리미엄'` |
| usr_PU_basic | 베이직 구독자 | `prod_group = '베이직'` |
| usr_PU_avod | 광고형 구독자 | `prod_group = '광고형'` |
| usr_PA_premium | 프리미엄 신규 | `prod_group = '프리미엄'` |
| usr_PA_basic | 베이직 신규 | `prod_group = '베이직'` |
| usr_PA_avod | 광고형 신규 | `prod_group = '광고형'` |
| usr_PC_premium | 프리미엄 해지 | `prod_group = '프리미엄'` |
| usr_PC_basic | 베이직 해지 | `prod_group = '베이직'` |
| usr_PC_avod | 광고형 해지 | `prod_group = '광고형'` |

> 기존 subscriber 쿼리에 `GROUP BY prod_group` 추가

### 2-3. 시청 장르 세그먼트

| 변수 | 한글명 | 테이블/조건 |
|------|--------|-----------|
| con_WH_drama | 드라마 시청시간 | watch_mart + content_meta (genre) |
| con_WH_variety | 예능 시청시간 | watch_mart + content_meta (genre) |
| con_WH_anime | 애니 시청시간 | watch_mart + content_meta (genre) |
| con_WH_movie | 영화 시청시간 | watch_mart + content_meta (genre) |
| con_WH_live | 라이브 시청시간 | watch_mart (media_type = 'LIVE') |

### 2-4. 시청 디바이스 세그먼트

| 변수 | 한글명 | 조건 |
|------|--------|------|
| con_WH_tv | TV 시청시간 | device_category = 'TV' |
| con_WH_mobile | 모바일 시청시간 | device_category = 'MOBILE' |
| con_WH_pc | PC 시청시간 | device_category = 'PC' |

### 2-5. 콘텐츠 기여 세그먼트

| 변수 | 한글명 | 조건 |
|------|--------|------|
| con_UAP_drama | 드라마 구독기여 | content_meta JOIN + genre |
| con_UAP_variety | 예능 구독기여 | content_meta JOIN + genre |
| con_UAP_original | 오리지널 구독기여 | is_tving_original = true |

### 2-6. 가입채널 세그먼트

| 변수 | 한글명 | 조건 |
|------|--------|------|
| usr_PA_d2c | D2C 신규 | 채널 = 'D2C' |
| usr_PA_kt | KT 신규 | 채널 = 'KT' |
| usr_PA_lg | LG 신규 | 채널 = 'LG' |
| usr_PC_d2c | D2C 해지 | 채널 = 'D2C' |
| usr_PC_kt | KT 해지 | 채널 = 'KT' |

---

## 3. 변수 수 예상

| 차원 | 기존 | 추가 | 소계 |
|------|------|------|------|
| 트래픽 (회원/비회원) | 3 | +4 | 7 |
| 구독자 (상품별) | 6 | +9 | 15 |
| 시청 (장르별) | 9 | +5 | 14 |
| 시청 (디바이스별) | — | +3 | 3 |
| 콘텐츠 기여 (장르별) | 3 | +3 | 6 |
| 가입채널별 | — | +5 | 5 |
| **합계** | **21** | **+29** | **~50** |

---

## 4. 핵심 분석 쌍 (세그먼트 간 교차)

### "어떤 사용자가 어떤 경로로?"

| 선행 | 후행 | 질문 |
|------|------|------|
| DAU_member | PU_premium | 회원 DAU가 프리미엄 구독에 영향? |
| DAU_nonmember | PA_d2c | 비회원 방문이 D2C 신규구독에 영향? |
| WH_drama | UAP_drama | 드라마 시청이 드라마 구독기여에 선행? |
| WH_tv | stickiness | TV 시청이 충성도에 더 기여? |
| WH_mobile | WE_shorts | 모바일 시청시간과 쇼츠 진입 관계? |

### "어떤 콘텐츠가 어떤 상품을?"

| 선행 | 후행 | 질문 |
|------|------|------|
| UAP_drama | PA_premium | 드라마가 프리미엄 구독을 유도? |
| UAP_variety | PA_basic | 예능이 베이직 구독을 유도? |
| UAP_original | PA_d2c | 오리지널이 D2C 신규를 유도? |

### "어디서 이탈하나?"

| 선행 | 후행 | 질문 |
|------|------|------|
| WH_drama (감소) | PC_premium | 드라마 시청 감소 → 프리미엄 해지? |
| WH_tv (감소) | PC_kt | TV 시청 감소 → KT 해지? |
| WHPU (감소) | PC_basic | 인당시청 감소 → 베이직 해지? |

---

## 5. Athena 추출 전략

### SQL 수정 방식

기존 L1 쿼리에 `GROUP BY` 차원을 추가하는 방식으로, 쿼리 수를 최소화합니다.

```sql
-- 예: subscriber 상품별 세그먼트 (기존 쿼리 + GROUP BY prod_group)
SELECT
    DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
    prod_group,
    COUNT(DISTINCT subscribe_identifier) AS usr_PU
FROM (
    -- 기존 3-table UNION 동일
)
WHERE user_state = '누적'
GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE)), prod_group
ORDER BY week_start, prod_group
```

```sql
-- 예: traffic 회원/비회원 (기존 쿼리 + CASE WHEN)
SELECT
    DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
    COUNT(DISTINCT CASE WHEN is_90d_member THEN user_identifier END) AS DAU_member,
    COUNT(DISTINCT CASE WHEN NOT is_90d_member THEN user_identifier END) AS DAU_nonmember
FROM prod_ds.user_session_v2_precook_02
WHERE kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
```

### 예상 쿼리 수

| 도메인 | 쿼리 수 | 비고 |
|--------|---------|------|
| 트래픽 (회원/비회원) | 1 | CASE WHEN으로 한 쿼리에 |
| 구독자 (상품별) | 1 | GROUP BY prod_group |
| 구독자 (채널별) | 1 | GROUP BY channel (가능하면) |
| 시청 (장르별) | 1 | content_meta JOIN + GROUP BY genre |
| 시청 (디바이스별) | 1 | GROUP BY device_category |
| 콘텐츠기여 (장르별) | 1 | content_meta JOIN + GROUP BY genre |
| **합계** | **~6회** | 기존 8회 + 추가 6회 = 14회 |

### 예상 스캔량

| 쿼리 | 예상 | 비고 |
|------|------|------|
| subscriber + prod_group | ~15GB | 기존과 유사 |
| traffic + member | ~14GB | 기존과 유사 |
| viewing + genre | ~10GB | content_meta JOIN 추가 |
| viewing + device | ~6GB | watch_mart 기반 |
| content + genre | ~1GB | 가벼움 |
| **합계** | **~50GB** | 10GB/쿼리 제한 내 |

---

## 6. 분석 계획

### 6-1. 확장 상관 매트릭스
50개 변수 x 50개 = 1,225쌍. 하지만 의미 있는 교차 쌍만 선별 (~100쌍)

### 6-2. 세그먼트 간 Granger 인과성
- "드라마 시청시간 → 프리미엄 신규구독" (장르→상품 경로)
- "모바일 DAU → D2C 신규" (디바이스→채널 경로)
- "TV 시청시간 → 충성도" (디바이스→engagement)

### 6-3. relations.yaml v2.0 업데이트
세그먼트 노드와 엣지 추가. 기존 26개 + 세그먼트 ~29개 = ~55개 노드.

### 6-4. 온톨로지 엔진 확장
WhyEngine이 "구독자_프리미엄 왜 줄었어?" → 드라마 시청↓ + D2C 유입↓ 같은 세그먼트 수준 원인 추적 가능.

---

## 7. 실행 순서 (다음 세션)

```
/run-phase iterate
    ↓
Phase 3: Athena 세그먼트 추출 (~6회 쿼리)
    ↓
Phase 3: CSV 저장 + 병합 (50변수 x 59주)
    ↓
Phase 3: 교차 상관 + 시차 분석 + Granger (~100쌍)
    ↓
Phase 4: relations.yaml v2.0 (세그먼트 엣지 추가)
    ↓
Phase 5: 온톨로지 엔진 업데이트 (세그먼트 노드 지원)
    ↓
Phase 8: 통합 보고서 업데이트
```

---

**작성일**: 2026-03-20
**다음 세션 명령어**: `/run-phase iterate`
