# Phase 3 핸드오프 — Iteration 3 세그먼트 확장 분석

**작성일**: 2026-03-20
**담당**: @data-analyst
**상태**: 완료

---

## 1. 산출물 목록

| 산출물 | 경로 | 설명 |
|--------|------|------|
| 세그먼트 추출 스크립트 | `analysis/extract_segment_metrics.py` | 6개 Athena SQL 쿼리 정의 |
| Athena 결과 저장 스크립트 | `analysis/scripts/save_athena_results.py` | 5개 CSV 파일 생성 |
| Iteration 3 분석 스크립트 | `analysis/scripts/iteration3_analysis.py` | 교차상관 + Granger 분석 |
| 세그먼트 CSV (5개) | `data/weekly/segment_*_weekly.csv` | 59주 x 31변수 |
| 통합 데이터셋 v3 | `analysis/results/weekly/merged_all_v3_weekly.csv` | 59주 x 52변수 |
| 교차상관 결과 | `analysis/results/weekly/segment_crosscorr_results.json` | 86쌍 분석 |
| Granger 결과 | `analysis/results/weekly/segment_granger_results.json` | 30쌍 검정 |

---

## 2. 데이터 소스 (Athena 쿼리)

| 쿼리 | 테이블 | 변수 수 | 스캔량 |
|------|--------|---------|--------|
| Q1 Traffic member/nonmember | user_session_v2_precook_02 | 4 | 13.6GB |
| Q2 Subscriber by prod_tier_01 | subscriber_v2_snapshot | 12 | 23.5GB |
| Q3 Viewing by genre | watch_mart + content_meta_v2 | 6 | 15.7GB |
| Q4 Viewing by device | watch_mart_v1_precook_02 | 3 | 7.1GB |
| Q5 Subscriber by channel | subscriber_v2_snapshot | 6 | 5.6GB |
| **합계** | | **31** | **~65GB** |

---

## 3. 핵심 데이터 발견

### 스키마 수정사항 (계획 vs 실제)
- **prod_group**: D2C/KT/LG (채널) — 프리미엄/베이직/광고형이 아님
- **prod_tier_01**: PREMIUM/STANDARD/BASIC/AVOD_STANDARD — 실제 상품 티어
- **poc_category**: `APP (Android)`, `APP (iOS)` (공백 포함) — 원래 매핑 오류 수정
- **장르**: '영화' 장르 없음 → content_meta `media_type = 'MOVIE'` 사용, '스포츠' 추가

### Strong 상관 (|r| >= 0.7) — 10쌍
1. PC시청 → 총시청시간: r=0.961 (PC가 총시청의 강한 구성요소)
2. 광고형구독자 → 구독자수: r=0.922, lag -4주 (AVOD가 전체 성장 주도)
3. 모바일 → 총시청시간: r=0.903
4. 모바일 ↔ 라이브/스포츠: r=0.887/0.884 (모바일 = 스포츠/라이브 주경로)
5. 회원DAU → 총시청시간: r=0.819 (**v1 r=0.918 재현 성공**)

### Granger 인과 유의 — 18쌍 핵심
- 스포츠/라이브 시청 → 총시청시간 (Granger cause)
- 영화 시청 → 스탠다드/프리미엄 신규구독 (lag -4주)
- 예능 시청 → 총시청시간
- 비회원DAU → D2C 신규 (r=0.43)

### 장르-상품 친화도 맵
| 장르 | 가장 친화적 상품 | r |
|------|---------------|-----|
| movie | Standard | 0.565 |
| variety | AVOD | 0.514 |
| anime | Premium | 0.430 |
| sports | Premium (negative) | -0.430 |

---

## 4. Phase 4 전달사항

- relations.yaml v2.0.0 업데이트 완료: 51노드 + 51엣지 (25 segment nodes, 20 segment edges 추가)
- 온톨로지 엔진(graph.py, why_engine.py, impact_tracer.py) 세그먼트 지원 추가
- WhyEngine.why_segment() 메서드로 "구독자 감소 왜?" → 상품 티어별 분해 가능
- ImpactTracer.trace_with_segments()로 영향 전파 시 세그먼트 분해 지원

---

## 5. 미해결 이슈

- [MINOR] Q5 콘텐츠 구독기여(UAP) 장르별 세그먼트 미추출 (JOIN 복잡도로 스킵)
- [MINOR] 채널 세그먼트 노드(PA_d2c, PC_d2c 등)가 relations.yaml에 미포함 (고아노드 방지)
- [MINOR] segment_causes가 비어있음 (세그먼트→세그먼트 엣지 부족) → 다음 iteration에서 보강

---

*작성: @data-analyst | Phase 3 Iteration 3 | 다음: Phase 4 인사이트 갱신*
