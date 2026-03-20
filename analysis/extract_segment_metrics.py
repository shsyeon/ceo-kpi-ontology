"""
Segment-Level Weekly Metrics Extraction for Ontology Analysis (Iteration 3)

29개 세그먼트 변수를 주간 집계로 추출합니다.
기존 21개 전체 지표에 더해, 세분화된 인과 네트워크 구축을 위한 확장 변수입니다.

6개 쿼리 그룹:
  1. Traffic Member/Nonmember (4변수): DAU_member, DAU_nonmember, WAU_member, WAU_nonmember
  2. Subscriber by prod_group (9변수): PU/PA/PC x 프리미엄/베이직/광고형
  3. Viewing by Genre (5변수): WH_drama, WH_variety, WH_anime, WH_movie, WH_live
  4. Viewing by Device (3변수): WH_tv, WH_mobile, WH_pc
  5. Content Attribution by Genre (3변수): UAP_drama, UAP_variety, UAP_original
  6. Subscriber by Channel (5변수): PA_d2c, PA_kt, PA_lg, PC_d2c, PC_kt

기간: 2025-01-06 (월) ~ 2026-02-22 (일), 57주

실행 방식:
  - Mock 모드: SQL만 생성하여 파일로 저장 (기본)
  - Athena 모드: boto3로 직접 실행 (athena_client 필요)

참조:
  - analysis/extract_weekly_metrics.py (기존 26개 메트릭 추출 패턴)
  - docs/iteration3_plan.md (세그먼트 확장 기획)
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

try:
    import pandas as pd
except ImportError:
    pd = None  # pandas 미설치 시 SQL 생성만 가능

# ---------------------------------------------------------------------------
# 기간 설정 (기존 extract_weekly_metrics.py와 동일)
# ---------------------------------------------------------------------------
DATE_FROM = "2025-01-06"  # 첫 번째 월요일
DATE_TO = "2026-02-22"    # 마지막 일요일
TOTAL_WEEKS = 57


# ---------------------------------------------------------------------------
# 세그먼트 메트릭 카탈로그 (29개)
# ---------------------------------------------------------------------------
SEGMENT_METRICS_CATALOG = {
    # --- Traffic segments (4) ---
    "usr_DAU_member":    {"domain": "traffic_segment",    "type": "flow",  "name": "DAU 회원",       "unit": "명"},
    "usr_DAU_nonmember": {"domain": "traffic_segment",    "type": "flow",  "name": "DAU 비회원",     "unit": "명"},
    "usr_WAU_member":    {"domain": "traffic_segment",    "type": "stock", "name": "WAU 회원",       "unit": "명"},
    "usr_WAU_nonmember": {"domain": "traffic_segment",    "type": "stock", "name": "WAU 비회원",     "unit": "명"},
    # --- Subscriber by prod_group (9) ---
    "usr_PU_premium":    {"domain": "subscriber_segment", "type": "stock", "name": "프리미엄 구독자", "unit": "명"},
    "usr_PU_basic":      {"domain": "subscriber_segment", "type": "stock", "name": "베이직 구독자",   "unit": "명"},
    "usr_PU_avod":       {"domain": "subscriber_segment", "type": "stock", "name": "광고형 구독자",   "unit": "명"},
    "usr_PA_premium":    {"domain": "subscriber_segment", "type": "flow",  "name": "프리미엄 신규",   "unit": "명"},
    "usr_PA_basic":      {"domain": "subscriber_segment", "type": "flow",  "name": "베이직 신규",     "unit": "명"},
    "usr_PA_avod":       {"domain": "subscriber_segment", "type": "flow",  "name": "광고형 신규",     "unit": "명"},
    "usr_PC_premium":    {"domain": "subscriber_segment", "type": "flow",  "name": "프리미엄 해지",   "unit": "명"},
    "usr_PC_basic":      {"domain": "subscriber_segment", "type": "flow",  "name": "베이직 해지",     "unit": "명"},
    "usr_PC_avod":       {"domain": "subscriber_segment", "type": "flow",  "name": "광고형 해지",     "unit": "명"},
    # --- Viewing by Genre (5) ---
    "con_WH_drama":      {"domain": "viewing_genre",      "type": "flow",  "name": "드라마 시청시간", "unit": "시간"},
    "con_WH_variety":    {"domain": "viewing_genre",      "type": "flow",  "name": "예능 시청시간",   "unit": "시간"},
    "con_WH_anime":      {"domain": "viewing_genre",      "type": "flow",  "name": "애니 시청시간",   "unit": "시간"},
    "con_WH_movie":      {"domain": "viewing_genre",      "type": "flow",  "name": "영화 시청시간",   "unit": "시간"},
    "con_WH_live":       {"domain": "viewing_genre",      "type": "flow",  "name": "라이브 시청시간", "unit": "시간"},
    # --- Viewing by Device (3) ---
    "con_WH_tv":         {"domain": "viewing_device",     "type": "flow",  "name": "TV 시청시간",    "unit": "시간"},
    "con_WH_mobile":     {"domain": "viewing_device",     "type": "flow",  "name": "모바일 시청시간", "unit": "시간"},
    "con_WH_pc":         {"domain": "viewing_device",     "type": "flow",  "name": "PC 시청시간",    "unit": "시간"},
    # --- Content Attribution by Genre (3) ---
    "con_UAP_drama":     {"domain": "content_genre",      "type": "flow",  "name": "드라마 구독기여", "unit": "명"},
    "con_UAP_variety":   {"domain": "content_genre",      "type": "flow",  "name": "예능 구독기여",   "unit": "명"},
    "con_UAP_original":  {"domain": "content_genre",      "type": "flow",  "name": "오리지널 구독기여", "unit": "명"},
    # --- Subscriber by Channel (5) ---
    "usr_PA_d2c":        {"domain": "subscriber_channel", "type": "flow",  "name": "D2C 신규",      "unit": "명"},
    "usr_PA_kt":         {"domain": "subscriber_channel", "type": "flow",  "name": "KT 신규",       "unit": "명"},
    "usr_PA_lg":         {"domain": "subscriber_channel", "type": "flow",  "name": "LG 신규",       "unit": "명"},
    "usr_PC_d2c":        {"domain": "subscriber_channel", "type": "flow",  "name": "D2C 해지",      "unit": "명"},
    "usr_PC_kt":         {"domain": "subscriber_channel", "type": "flow",  "name": "KT 해지",       "unit": "명"},
}


# ---------------------------------------------------------------------------
# 6개 세그먼트 추출 SQL
# ---------------------------------------------------------------------------
SEGMENT_QUERIES = {

    # ======================================================================
    # Query 1: Traffic Member/Nonmember (is_90d_member)
    # ======================================================================
    "traffic_member": {
        "description": "트래픽 회원/비회원 세그먼트 (DAU/WAU x member/nonmember)",
        "output_file": "segment_traffic_member_weekly.csv",
        "metrics": ["usr_DAU_member", "usr_DAU_nonmember", "usr_WAU_member", "usr_WAU_nonmember"],
        "sql": f"""
-- ============================================================
-- segment_traffic_member: DAU/WAU x 회원/비회원
-- 테이블: prod_ds.user_session_v2_precook_02
-- 세그먼트: is_90d_member (true=회원, false=비회원)
-- DAU = AVG(일별 COUNT DISTINCT) per week
-- WAU = COUNT DISTINCT per week
-- ============================================================

-- DAU: 일별 회원/비회원 카운트 후 주간 평균
WITH daily_member_counts AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        kst_time,
        COUNT(DISTINCT CASE WHEN is_90d_member = true  THEN user_identifier END) AS dau_member,
        COUNT(DISTINCT CASE WHEN is_90d_member = false THEN user_identifier END) AS dau_nonmember
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE)), kst_time
),

weekly_dau AS (
    SELECT
        week_start,
        ROUND(AVG(dau_member))    AS usr_DAU_member,
        ROUND(AVG(dau_nonmember)) AS usr_DAU_nonmember
    FROM daily_member_counts
    GROUP BY week_start
),

-- WAU: 주간 유니크 사용자
weekly_wau AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT CASE WHEN is_90d_member = true  THEN user_identifier END) AS usr_WAU_member,
        COUNT(DISTINCT CASE WHEN is_90d_member = false THEN user_identifier END) AS usr_WAU_nonmember
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    d.week_start,
    DATE_ADD('day', 6, d.week_start) AS week_end,
    d.usr_DAU_member,
    d.usr_DAU_nonmember,
    w.usr_WAU_member,
    w.usr_WAU_nonmember
FROM weekly_dau d
LEFT JOIN weekly_wau w ON d.week_start = w.week_start
ORDER BY d.week_start
""",
    },

    # ======================================================================
    # Query 2: Subscriber by prod_group (프리미엄/베이직/광고형)
    # ======================================================================
    "subscriber_prodgroup": {
        "description": "구독자 상품별 세그먼트 (PU/PA/PC x 프리미엄/베이직/광고형)",
        "output_file": "segment_subscriber_prodgroup_weekly.csv",
        "metrics": [
            "usr_PU_premium", "usr_PU_basic", "usr_PU_avod",
            "usr_PA_premium", "usr_PA_basic", "usr_PA_avod",
            "usr_PC_premium", "usr_PC_basic", "usr_PC_avod",
        ],
        "sql": f"""
-- ============================================================
-- segment_subscriber_prodgroup: PU/PA/PC x 프리미엄/베이직/광고형
-- 테이블: prod_ds.subscriber_v2_snapshot (main table only, has prod_group)
-- NOTE: unlinked tables excluded because they lack prod_group column
-- PU: 주말(일요일) 스냅샷, PA: user_state='신규' weekly SUM,
-- PC: user_state='해지' weekly SUM
-- PIVOT to wide format
-- ============================================================

-- Step 1: 주별 일요일 날짜 매핑 (PU stock 스냅샷용)
WITH week_sundays AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        MAX(kst_time) AS sunday_date
    FROM prod_ds.subscriber_v2_snapshot
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- Step 2: PU by prod_group (일요일 스냅샷)
weekly_pu AS (
    SELECT
        ws.week_start,
        COUNT(DISTINCT CASE WHEN s.prod_group = '프리미엄'
            THEN COALESCE(s.charge_no, s.subscription_no) END) AS usr_PU_premium,
        COUNT(DISTINCT CASE WHEN s.prod_group = '베이직'
            THEN COALESCE(s.charge_no, s.subscription_no) END) AS usr_PU_basic,
        COUNT(DISTINCT CASE WHEN s.prod_group = '광고형'
            THEN COALESCE(s.charge_no, s.subscription_no) END) AS usr_PU_avod
    FROM week_sundays ws
    INNER JOIN prod_ds.subscriber_v2_snapshot s
        ON s.kst_time = ws.sunday_date
    WHERE s.user_state = '누적'
      AND s.prod_group IN ('프리미엄', '베이직', '광고형')
      AND s.kst_time >= '{DATE_FROM}' AND s.kst_time <= '{DATE_TO}'
    GROUP BY ws.week_start
),

-- Step 3: PA by prod_group (주간 SUM)
weekly_pa AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT CASE WHEN prod_group = '프리미엄'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PA_premium,
        COUNT(DISTINCT CASE WHEN prod_group = '베이직'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PA_basic,
        COUNT(DISTINCT CASE WHEN prod_group = '광고형'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PA_avod
    FROM prod_ds.subscriber_v2_snapshot
    WHERE user_state = '신규'
      AND user_detail_state = 'new'
      AND prod_group IN ('프리미엄', '베이직', '광고형')
      AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- Step 4: PC by prod_group (주간 SUM)
weekly_pc AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT CASE WHEN prod_group = '프리미엄'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PC_premium,
        COUNT(DISTINCT CASE WHEN prod_group = '베이직'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PC_basic,
        COUNT(DISTINCT CASE WHEN prod_group = '광고형'
            THEN COALESCE(charge_no, subscription_no) END) AS usr_PC_avod
    FROM prod_ds.subscriber_v2_snapshot
    WHERE user_state = '해지'
      AND prod_group IN ('프리미엄', '베이직', '광고형')
      AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    pu.week_start,
    DATE_ADD('day', 6, pu.week_start) AS week_end,
    -- PU (stock)
    pu.usr_PU_premium,
    pu.usr_PU_basic,
    pu.usr_PU_avod,
    -- PA (flow)
    COALESCE(pa.usr_PA_premium, 0) AS usr_PA_premium,
    COALESCE(pa.usr_PA_basic, 0)   AS usr_PA_basic,
    COALESCE(pa.usr_PA_avod, 0)    AS usr_PA_avod,
    -- PC (flow)
    COALESCE(pc.usr_PC_premium, 0) AS usr_PC_premium,
    COALESCE(pc.usr_PC_basic, 0)   AS usr_PC_basic,
    COALESCE(pc.usr_PC_avod, 0)    AS usr_PC_avod
FROM weekly_pu pu
LEFT JOIN weekly_pa pa ON pu.week_start = pa.week_start
LEFT JOIN weekly_pc pc ON pu.week_start = pc.week_start
ORDER BY pu.week_start
""",
    },

    # ======================================================================
    # Query 3: Viewing by Genre (content_meta JOIN)
    # ======================================================================
    "viewing_genre": {
        "description": "시청 장르별 세그먼트 (WH x 드라마/예능/애니/영화/라이브)",
        "output_file": "segment_viewing_genre_weekly.csv",
        "metrics": ["con_WH_drama", "con_WH_variety", "con_WH_anime", "con_WH_movie", "con_WH_live"],
        "sql": f"""
-- ============================================================
-- segment_viewing_genre: 장르별 시청시간 (시간 단위)
-- 테이블: prod_ds.watch_mart_v1_precook_02
--         LEFT JOIN prod_de_neat.content_meta_v2 (genre mapping)
-- 장르 매핑:
--   드라마: main_genre_name = '드라마'
--   예능: main_genre_name IN ('예능', '연예/오락')
--   애니: main_genre_name IN ('애니메이션', '애니')
--   영화: main_genre_name = '영화'
--   라이브: watch_mart의 media_type_watch = 'CHANNEL' 또는 watch_type 기반
-- NOTE: 라이브는 content_meta JOIN 불필요, watch_mart 자체 컬럼 사용
-- ============================================================

WITH genre_watch AS (
    SELECT
        DATE_TRUNC('week', CAST(w.kst_time AS DATE)) AS week_start,
        -- 장르 분류 (content_meta 기반)
        CASE
            WHEN c.main_genre_name = '드라마' THEN 'drama'
            WHEN c.main_genre_name IN ('예능', '연예/오락', '버라이어티') THEN 'variety'
            WHEN c.main_genre_name IN ('애니메이션', '애니') THEN 'anime'
            WHEN c.main_genre_name = '영화' THEN 'movie'
            ELSE 'other'
        END AS genre_group,
        w.con_wh_m01_sc
    FROM prod_ds.watch_mart_v1_precook_02 w
    LEFT JOIN prod_de_neat.content_meta_v2 c
        ON w.media_code = c.media_code
    WHERE w.kst_time >= '{DATE_FROM}'
      AND w.kst_time <= '{DATE_TO}'
),

-- 라이브 시청시간 (별도 추출: media_type_watch 또는 poc_category 기반)
-- watch_mart에서 라이브 채널 식별 가능한 컬럼 사용
live_watch AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        SUM(con_wh_m01_sc) / 3600.0 AS con_WH_live
    FROM prod_ds.watch_mart_v1_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
      -- 라이브 채널 식별: poc_category가 채널이거나 media_type 기반
      -- NOTE: 실제 컬럼명은 탐색 후 확인 필요. 아래는 가능한 조건들:
      -- 방법1: media_type_watch = 'CHANNEL'
      -- 방법2: watch_type = 'LIVE'
      -- 방법3: poc_category LIKE '%LIVE%'
      -- 현재는 media_type_watch 사용 (가장 일반적)
      AND (
          media_type_watch = 'CHANNEL'
          OR watch_type = 'LIVE'
      )
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- 장르별 집계 (PIVOT)
weekly_genre AS (
    SELECT
        week_start,
        SUM(CASE WHEN genre_group = 'drama'   THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_drama,
        SUM(CASE WHEN genre_group = 'variety'  THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_variety,
        SUM(CASE WHEN genre_group = 'anime'    THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_anime,
        SUM(CASE WHEN genre_group = 'movie'    THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_movie
    FROM genre_watch
    GROUP BY week_start
)

SELECT
    g.week_start,
    DATE_ADD('day', 6, g.week_start) AS week_end,
    ROUND(g.con_WH_drama, 2)   AS con_WH_drama,
    ROUND(g.con_WH_variety, 2)  AS con_WH_variety,
    ROUND(g.con_WH_anime, 2)   AS con_WH_anime,
    ROUND(g.con_WH_movie, 2)   AS con_WH_movie,
    ROUND(COALESCE(l.con_WH_live, 0), 2) AS con_WH_live
FROM weekly_genre g
LEFT JOIN live_watch l ON g.week_start = l.week_start
ORDER BY g.week_start
""",
    },

    # ======================================================================
    # Query 4: Viewing by Device (poc_category)
    # ======================================================================
    "viewing_device": {
        "description": "시청 디바이스별 세그먼트 (WH x TV/모바일/PC)",
        "output_file": "segment_viewing_device_weekly.csv",
        "metrics": ["con_WH_tv", "con_WH_mobile", "con_WH_pc"],
        "sql": f"""
-- ============================================================
-- segment_viewing_device: 디바이스별 시청시간 (시간 단위)
-- 테이블: prod_ds.watch_mart_v1_precook_02
-- 디바이스 매핑 (poc_category 기반):
--   TV: 'Smart TV' 또는 LIKE '%TV%'
--   Mobile: 'MO WEB', 'APP(iOS)', 'APP(Android)'
--   PC: 'PC WEB', 'Tablet'
-- ============================================================

SELECT
    DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
    DATE_ADD('day', 6, DATE_TRUNC('week', CAST(kst_time AS DATE))) AS week_end,

    -- TV: Smart TV 및 TV 관련 카테고리
    ROUND(SUM(CASE
        WHEN poc_category = 'Smart TV' OR poc_category LIKE '%TV%'
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_tv,

    -- Mobile: 모바일 웹 + iOS/Android 앱
    ROUND(SUM(CASE
        WHEN poc_category IN ('MO WEB', 'APP(iOS)', 'APP(Android)')
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_mobile,

    -- PC: PC 웹 + 태블릿
    ROUND(SUM(CASE
        WHEN poc_category IN ('PC WEB', 'Tablet')
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_pc

FROM prod_ds.watch_mart_v1_precook_02
WHERE kst_time >= '{DATE_FROM}'
  AND kst_time <= '{DATE_TO}'
GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
ORDER BY week_start
""",
    },

    # ======================================================================
    # Query 5: Content Attribution by Genre
    # ======================================================================
    "content_genre": {
        "description": "콘텐츠 구독기여 장르별 (UAP x 드라마/예능/오리지널)",
        "output_file": "segment_content_genre_weekly.csv",
        "metrics": ["con_UAP_drama", "con_UAP_variety", "con_UAP_original"],
        "sql": f"""
-- ============================================================
-- segment_content_genre: 콘텐츠 구독기여(UAP) 장르별 세그먼트
-- 테이블: prod_ds.watch_v1_ua_precook_newbee (UAP 베이스)
--         LEFT JOIN prod_de_neat.content_meta_v2 (장르 매핑)
-- 정의: UAP = 유료 구독자 중 view_rank=1(첫 시청) 콘텐츠 기준
--        해당 콘텐츠의 장르별로 구독기여 사용자를 세그먼트
-- NOTE: is_tving_original은 watch_mart에 존재.
--       ua_precook_newbee에서는 content_meta JOIN으로 장르 확인.
--       오리지널은 watch_mart의 is_tving_original 또는 content_meta의
--       속성을 참조해야 하므로, 별도 서브쿼리로 처리.
-- ============================================================

-- 장르별 UAP (드라마, 예능)
WITH uap_by_genre AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        CASE
            WHEN c.main_genre_name = '드라마' THEN 'drama'
            WHEN c.main_genre_name IN ('예능', '연예/오락', '버라이어티') THEN 'variety'
            ELSE 'other'
        END AS genre_group,
        a.user_no
    FROM prod_ds.watch_v1_ua_precook_newbee a
    LEFT JOIN prod_de_neat.content_meta_v2 c
        ON a.media_code = c.media_code
    WHERE a.kst_time >= '{DATE_FROM}'
      AND a.kst_time <= '{DATE_TO}'
      AND a.is_paid = true
      AND a.view_rank = 1
),

weekly_uap_genre AS (
    SELECT
        week_start,
        COUNT(DISTINCT CASE WHEN genre_group = 'drama'   THEN user_no END) AS con_UAP_drama,
        COUNT(DISTINCT CASE WHEN genre_group = 'variety'  THEN user_no END) AS con_UAP_variety
    FROM uap_by_genre
    GROUP BY week_start
),

-- 오리지널 UAP: watch_mart의 is_tving_original 기반
-- ua_precook과 watch_mart를 user_no + kst_time으로 매칭
-- 간소화 접근: watch_mart에서 오리지널 시청 사용자 중 구독자 카운트
uap_original AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT a.user_no) AS con_UAP_original
    FROM prod_ds.watch_v1_ua_precook_newbee a
    INNER JOIN prod_ds.watch_mart_v1_precook_02 w
        ON a.media_code = w.media_code
       AND a.kst_time = w.kst_time
       AND a.user_no = w.user_no
    WHERE a.kst_time >= '{DATE_FROM}'
      AND a.kst_time <= '{DATE_TO}'
      AND a.is_paid = true
      AND a.view_rank = 1
      AND w.is_tving_original = true
    GROUP BY DATE_TRUNC('week', CAST(a.kst_time AS DATE))
)

SELECT
    g.week_start,
    DATE_ADD('day', 6, g.week_start) AS week_end,
    g.con_UAP_drama,
    g.con_UAP_variety,
    COALESCE(o.con_UAP_original, 0) AS con_UAP_original
FROM weekly_uap_genre g
LEFT JOIN uap_original o ON g.week_start = o.week_start
ORDER BY g.week_start
""",
    },

    # ======================================================================
    # Query 6: Subscriber by Channel (D2C / KT / LG)
    # ======================================================================
    "subscriber_channel": {
        "description": "구독자 가입채널별 세그먼트 (PA/PC x D2C/KT/LG)",
        "output_file": "segment_subscriber_channel_weekly.csv",
        "metrics": ["usr_PA_d2c", "usr_PA_kt", "usr_PA_lg", "usr_PC_d2c", "usr_PC_kt"],
        "sql": f"""
-- ============================================================
-- segment_subscriber_channel: PA/PC x D2C/KT/LG
-- 테이블: prod_ds.subscriber_v2_snapshot (is_partnership, partnership_type)
-- 채널 매핑:
--   D2C: is_partnership = false (자사 직접 가입)
--   KT:  is_partnership = true AND partnership_type LIKE '%KT%'
--   LG:  is_partnership = true AND partnership_type LIKE '%LG%'
-- NOTE: partnership_type 값은 실제 데이터 탐색으로 확인 필요.
--       가능한 값: 'KT', 'kt', 'LGU+', 'LG' 등.
--       LIKE 패턴으로 유연하게 매칭.
--       unlinked tables는 채널 구분 컬럼이 불확실하여 main table만 사용.
-- ============================================================

-- PA (신규가입) by channel
WITH weekly_pa AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,

        -- D2C: 비제휴 (자사 직접 가입)
        COUNT(DISTINCT CASE
            WHEN is_partnership = false
            THEN COALESCE(charge_no, subscription_no)
        END) AS usr_PA_d2c,

        -- KT 제휴
        COUNT(DISTINCT CASE
            WHEN is_partnership = true AND (
                partnership_type LIKE '%KT%' OR partnership_type LIKE '%kt%'
            )
            THEN COALESCE(charge_no, subscription_no)
        END) AS usr_PA_kt,

        -- LG 제휴
        COUNT(DISTINCT CASE
            WHEN is_partnership = true AND (
                partnership_type LIKE '%LG%' OR partnership_type LIKE '%lg%'
            )
            THEN COALESCE(charge_no, subscription_no)
        END) AS usr_PA_lg

    FROM prod_ds.subscriber_v2_snapshot
    WHERE user_state = '신규'
      AND user_detail_state = 'new'
      AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- PC (해지) by channel
weekly_pc AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,

        -- D2C 해지
        COUNT(DISTINCT CASE
            WHEN is_partnership = false
            THEN COALESCE(charge_no, subscription_no)
        END) AS usr_PC_d2c,

        -- KT 해지
        COUNT(DISTINCT CASE
            WHEN is_partnership = true AND (
                partnership_type LIKE '%KT%' OR partnership_type LIKE '%kt%'
            )
            THEN COALESCE(charge_no, subscription_no)
        END) AS usr_PC_kt

    FROM prod_ds.subscriber_v2_snapshot
    WHERE user_state = '해지'
      AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    pa.week_start,
    DATE_ADD('day', 6, pa.week_start) AS week_end,
    pa.usr_PA_d2c,
    pa.usr_PA_kt,
    pa.usr_PA_lg,
    COALESCE(pc.usr_PC_d2c, 0) AS usr_PC_d2c,
    COALESCE(pc.usr_PC_kt, 0)  AS usr_PC_kt
FROM weekly_pa pa
LEFT JOIN weekly_pc pc ON pa.week_start = pc.week_start
ORDER BY pa.week_start
""",
    },
}


# ---------------------------------------------------------------------------
# 주간 날짜 생성 유틸리티 (기존 스크립트와 동일)
# ---------------------------------------------------------------------------
def generate_weeks(start: str = DATE_FROM, end: str = DATE_TO) -> list[dict]:
    """ISO 주간 목록 생성 (월~일).

    Returns:
        [{"week_no": 1, "week_start": "2025-01-06", "week_end": "2025-01-12"}, ...]
    """
    start_date = date.fromisoformat(start)
    end_date = date.fromisoformat(end)
    weeks = []
    current = start_date
    week_no = 1
    while current <= end_date:
        week_end = current + timedelta(days=6)
        if week_end > end_date:
            week_end = end_date
        weeks.append({
            "week_no": week_no,
            "week_start": current.isoformat(),
            "week_end": week_end.isoformat(),
        })
        current += timedelta(weeks=1)
        week_no += 1
    return weeks


# ---------------------------------------------------------------------------
# SQL 저장 (Mock 모드)
# ---------------------------------------------------------------------------
def save_queries(output_dir: str = "analysis/results/sql/segment") -> dict[str, str]:
    """모든 세그먼트 추출 SQL을 파일로 저장합니다.

    Returns:
        {query_key: sql_file_path}
    """
    os.makedirs(output_dir, exist_ok=True)
    saved = {}
    for key, config in SEGMENT_QUERIES.items():
        filename = f"extract_segment_{key}.sql"
        filepath = os.path.join(output_dir, filename)
        header = f"-- Query Group: {key}\n"
        header += f"-- Description: {config['description']}\n"
        header += f"-- Metrics: {', '.join(config['metrics'])}\n"
        header += f"-- Period: {DATE_FROM} ~ {DATE_TO} ({TOTAL_WEEKS} weeks)\n"
        header += f"-- Output: data/weekly/{config['output_file']}\n\n"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(header + config["sql"])
        saved[key] = filepath
    return saved


# ---------------------------------------------------------------------------
# Athena 실행
# ---------------------------------------------------------------------------
def extract_domain(domain_key: str, athena_client=None):
    """단일 도메인 SQL을 실행하여 결과를 반환합니다.

    Args:
        domain_key: SEGMENT_QUERIES의 키
        athena_client: boto3 Athena client (None이면 Mock 모드)

    Returns:
        query_id (str) or None (Mock 모드 시)
    """
    if domain_key not in SEGMENT_QUERIES:
        raise ValueError(
            f"Unknown domain: {domain_key}. "
            f"Available: {list(SEGMENT_QUERIES.keys())}"
        )

    config = SEGMENT_QUERIES[domain_key]
    sql = config["sql"]

    if athena_client is None:
        print(f"[MOCK] {domain_key}: SQL generated ({len(sql)} chars). "
              f"Metrics: {config['metrics']}")
        return None

    # 실제 Athena 실행 (boto3)
    if pd is None:
        raise ImportError("pandas is required for Athena execution mode")

    response = athena_client.start_query_execution(
        QueryString=sql,
        QueryExecutionContext={"Database": "prod_ds"},
        WorkGroup="ds",
    )
    query_id = response["QueryExecutionId"]
    print(f"[ATHENA] {domain_key}: Started query {query_id}")
    return query_id


def extract_all(athena_client=None, output_dir: str = "analysis/results") -> dict:
    """전체 세그먼트 메트릭 추출 실행.

    Mock 모드(athena_client=None): SQL을 파일로 저장만 함.
    Athena 모드: 실행 후 결과를 CSV로 저장.

    Returns:
        dict with status per domain
    """
    results = {}

    if athena_client is None:
        # Mock 모드: SQL 파일만 저장
        sql_dir = os.path.join(output_dir, "sql", "segment")
        saved = save_queries(sql_dir)
        for key, path in saved.items():
            config = SEGMENT_QUERIES[key]
            results[key] = {
                "status": "mock_saved",
                "sql_file": path,
                "metrics": config["metrics"],
                "output_file": config["output_file"],
            }
        total_metrics = sum(len(c["metrics"]) for c in SEGMENT_QUERIES.values())
        print(f"\n[MOCK] {len(saved)} SQL files saved to {sql_dir}/")
        print(f"[MOCK] Total segment metrics covered: {total_metrics}")
        return results

    # 실제 Athena 실행
    for key, config in SEGMENT_QUERIES.items():
        query_id = extract_domain(key, athena_client)
        results[key] = {
            "status": "submitted",
            "query_id": query_id,
            "metrics": config["metrics"],
        }

    return results


# ---------------------------------------------------------------------------
# CSV 파싱: Athena 결과 CSV를 DataFrame으로 변환
# ---------------------------------------------------------------------------
def parse_athena_csv(filepath: str) -> "pd.DataFrame":
    """Athena에서 다운로드한 CSV를 파싱합니다.

    Athena CSV는 첫 행이 헤더이고, 날짜 컬럼은 문자열로 내려옵니다.
    week_start 컬럼을 datetime으로 변환합니다.

    Args:
        filepath: CSV 파일 경로

    Returns:
        pd.DataFrame
    """
    if pd is None:
        raise ImportError("pandas is required")

    df = pd.read_csv(filepath)

    # week_start를 datetime으로 변환
    if "week_start" in df.columns:
        df["week_start"] = pd.to_datetime(df["week_start"])

    # week_end 컬럼 제거 (병합 시 불필요)
    if "week_end" in df.columns:
        df = df.drop(columns=["week_end"])

    return df


# ---------------------------------------------------------------------------
# 세그먼트 결과 병합
# ---------------------------------------------------------------------------
def merge_segment_results(
    raw_dir: str = "data/weekly",
    output_path: str = "data/weekly/segment_all_weekly.csv",
) -> "pd.DataFrame":
    """6개 세그먼트 CSV를 단일 DataFrame으로 병합합니다.

    Returns:
        pd.DataFrame (57 rows x 29+ segment columns)
    """
    if pd is None:
        raise ImportError("pandas is required for merge")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # 주간 베이스 프레임 생성
    weeks = generate_weeks()
    base_df = pd.DataFrame(weeks)
    base_df["week_start"] = pd.to_datetime(base_df["week_start"])

    # 도메인별 CSV 로드 및 병합
    segment_files = {
        key: config["output_file"]
        for key, config in SEGMENT_QUERIES.items()
    }

    merged = base_df.copy()
    loaded_count = 0
    for domain, filename in segment_files.items():
        filepath = os.path.join(raw_dir, filename)
        if not os.path.exists(filepath):
            print(f"[WARN] Missing: {filepath}")
            continue
        domain_df = parse_athena_csv(filepath)
        # week_start 외 모든 컬럼 병합
        merge_cols = [c for c in domain_df.columns if c != "week_end"]
        merged = merged.merge(domain_df[merge_cols], on="week_start", how="left")
        loaded_count += 1
        print(f"[LOAD] {domain}: {filepath} ({len(domain_df)} rows, "
              f"{len(domain_df.columns) - 1} metrics)")

    # 정렬 및 저장
    merged = merged.sort_values("week_start").reset_index(drop=True)
    merged.to_csv(output_path, index=False)
    print(f"\n[MERGED] Saved: {output_path}")
    print(f"         {len(merged)} rows x {len(merged.columns)} cols")
    print(f"         {loaded_count}/{len(segment_files)} segment files loaded")
    return merged


# ---------------------------------------------------------------------------
# 기존 merged_all_v2 데이터와 통합 (21개 + 29개 = 50개 변수)
# ---------------------------------------------------------------------------
def merge_with_existing(
    existing_path: str = "analysis/results/weekly/merged_all_v2_weekly.csv",
    segment_path: str = "data/weekly/segment_all_weekly.csv",
    output_path: str = "data/weekly/merged_all_v3_weekly.csv",
) -> "pd.DataFrame":
    """기존 21개 메트릭 데이터와 세그먼트 29개 데이터를 통합합니다.

    Args:
        existing_path: 기존 merged_all_v2_weekly.csv 경로
        segment_path: 세그먼트 병합 결과 경로
        output_path: 최종 통합 결과 경로

    Returns:
        pd.DataFrame (57 rows x ~50 columns)
    """
    if pd is None:
        raise ImportError("pandas is required")

    if not os.path.exists(existing_path):
        raise FileNotFoundError(f"Existing data not found: {existing_path}")
    if not os.path.exists(segment_path):
        raise FileNotFoundError(f"Segment data not found: {segment_path}")

    # 기존 데이터 로드
    existing_df = pd.read_csv(existing_path)
    existing_df["week_start"] = pd.to_datetime(existing_df["week_start"])

    # 세그먼트 데이터 로드
    segment_df = pd.read_csv(segment_path)
    segment_df["week_start"] = pd.to_datetime(segment_df["week_start"])

    # week_no, week_end 같은 보조 컬럼 제거 (세그먼트 쪽)
    drop_cols = [c for c in segment_df.columns
                 if c in ("week_no", "week_end") and c not in existing_df.columns]
    segment_df = segment_df.drop(columns=drop_cols, errors="ignore")

    # 병합 (week_start 기준)
    merged = existing_df.merge(segment_df, on="week_start", how="left")

    # 중복 컬럼 정리 (week_no, week_end가 양쪽에 있을 수 있음)
    for col in merged.columns:
        if col.endswith("_x") or col.endswith("_y"):
            base_col = col.rsplit("_", 1)[0]
            if f"{base_col}_x" in merged.columns and f"{base_col}_y" in merged.columns:
                merged[base_col] = merged[f"{base_col}_x"].fillna(merged[f"{base_col}_y"])
                merged = merged.drop(columns=[f"{base_col}_x", f"{base_col}_y"])

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    merged = merged.sort_values("week_start").reset_index(drop=True)
    merged.to_csv(output_path, index=False)

    existing_cols = set(existing_df.columns)
    new_cols = [c for c in merged.columns if c not in existing_cols]

    print(f"\n[FINAL MERGE]")
    print(f"  Existing: {len(existing_df.columns)} cols ({len(existing_df)} rows)")
    print(f"  Segment:  {len(segment_df.columns)} cols")
    print(f"  Combined: {len(merged.columns)} cols ({len(merged)} rows)")
    print(f"  New variables: {len(new_cols)}")
    print(f"  Saved: {output_path}")
    return merged


# ---------------------------------------------------------------------------
# 데이터 검증 유틸리티
# ---------------------------------------------------------------------------
def validate_segment_data(df: "pd.DataFrame") -> dict:
    """세그먼트 데이터 품질을 검증합니다.

    Returns:
        검증 결과 딕셔너리
    """
    if pd is None:
        raise ImportError("pandas is required")

    results = {
        "total_rows": len(df),
        "total_cols": len(df.columns),
        "expected_rows": TOTAL_WEEKS,
        "missing_weeks": TOTAL_WEEKS - len(df),
        "null_counts": {},
        "consistency_checks": [],
    }

    # 결측값 확인
    for col in df.columns:
        null_count = df[col].isnull().sum()
        if null_count > 0:
            results["null_counts"][col] = int(null_count)

    # 일관성 검증: PU_합 <= PU_전체 (근사, main table only이므로 차이 있을 수 있음)
    if all(c in df.columns for c in ["usr_PU_premium", "usr_PU_basic", "usr_PU_avod", "usr_PU"]):
        df_check = df.copy()
        df_check["pu_segment_sum"] = (
            df_check["usr_PU_premium"].fillna(0) +
            df_check["usr_PU_basic"].fillna(0) +
            df_check["usr_PU_avod"].fillna(0)
        )
        # 세그먼트 합이 전체보다 작아야 함 (unlinked 제외이므로)
        mismatch = df_check[df_check["pu_segment_sum"] > df_check["usr_PU"] * 1.05]
        if len(mismatch) > 0:
            results["consistency_checks"].append({
                "check": "PU segment sum > PU total (5% tolerance)",
                "status": "WARN",
                "weeks_affected": len(mismatch),
            })
        else:
            results["consistency_checks"].append({
                "check": "PU segment sum <= PU total",
                "status": "PASS",
            })

    # DAU 세그먼트 합 ~ DAU 전체
    if all(c in df.columns for c in ["usr_DAU_member", "usr_DAU_nonmember", "usr_DAU"]):
        df_check = df.copy()
        df_check["dau_segment_sum"] = (
            df_check["usr_DAU_member"].fillna(0) +
            df_check["usr_DAU_nonmember"].fillna(0)
        )
        ratio = (df_check["dau_segment_sum"] / df_check["usr_DAU"].replace(0, float("nan")))
        avg_ratio = ratio.mean()
        results["consistency_checks"].append({
            "check": "DAU segment sum / DAU total ratio",
            "status": "PASS" if 0.95 <= avg_ratio <= 1.05 else "WARN",
            "avg_ratio": round(float(avg_ratio), 4) if not pd.isna(avg_ratio) else None,
        })

    # 시청시간 장르합 vs 전체 (장르에 other가 있으므로 합 < 전체)
    genre_cols = ["con_WH_drama", "con_WH_variety", "con_WH_anime", "con_WH_movie", "con_WH_live"]
    if all(c in df.columns for c in genre_cols) and "con_WH" in df.columns:
        df_check = df.copy()
        df_check["wh_genre_sum"] = sum(df_check[c].fillna(0) for c in genre_cols)
        ratio = (df_check["wh_genre_sum"] / df_check["con_WH"].replace(0, float("nan")))
        avg_ratio = ratio.mean()
        results["consistency_checks"].append({
            "check": "WH genre sum / WH total ratio (expect < 1.0, other genres excluded)",
            "status": "PASS" if avg_ratio <= 1.05 else "WARN",
            "avg_ratio": round(float(avg_ratio), 4) if not pd.isna(avg_ratio) else None,
        })

    # 디바이스합 ~ 전체
    device_cols = ["con_WH_tv", "con_WH_mobile", "con_WH_pc"]
    if all(c in df.columns for c in device_cols) and "con_WH" in df.columns:
        df_check = df.copy()
        df_check["wh_device_sum"] = sum(df_check[c].fillna(0) for c in device_cols)
        ratio = (df_check["wh_device_sum"] / df_check["con_WH"].replace(0, float("nan")))
        avg_ratio = ratio.mean()
        results["consistency_checks"].append({
            "check": "WH device sum / WH total ratio (expect ~1.0)",
            "status": "PASS" if 0.90 <= avg_ratio <= 1.10 else "WARN",
            "avg_ratio": round(float(avg_ratio), 4) if not pd.isna(avg_ratio) else None,
        })

    return results


# ---------------------------------------------------------------------------
# 엔트리포인트
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Segment-Level Weekly Metrics Extraction (Iteration 3)"
    )
    parser.add_argument(
        "--mode", choices=["mock", "athena", "merge", "merge-all", "validate"],
        default="mock",
        help=(
            "실행 모드:\n"
            "  mock      - SQL 파일 생성만 (기본)\n"
            "  athena    - Athena 실행\n"
            "  merge     - 세그먼트 CSV 병합\n"
            "  merge-all - 기존 v2 데이터와 통합 (v3)\n"
            "  validate  - 데이터 품질 검증"
        ),
    )
    parser.add_argument(
        "--output-dir", default="analysis/results",
        help="결과 저장 디렉토리",
    )
    parser.add_argument(
        "--raw-dir", default="data/weekly",
        help="Athena CSV 원본 디렉토리",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("CEO KPI Ontology - Segment Metrics Extraction (Iteration 3)")
    print(f"Period: {DATE_FROM} ~ {DATE_TO} ({TOTAL_WEEKS} weeks)")
    print(f"Segment Metrics: {len(SEGMENT_METRICS_CATALOG)}개")
    print(f"Queries: {len(SEGMENT_QUERIES)}개")
    print(f"Mode: {args.mode}")
    print("=" * 60)

    if args.mode == "mock":
        # SQL 파일 생성
        results = extract_all(athena_client=None, output_dir=args.output_dir)
        print("\n--- Mock Extraction Summary ---")
        for key, info in results.items():
            print(f"  {key}: {info['metrics']}")
            print(f"    -> {info['sql_file']}")

    elif args.mode == "athena":
        print("\n[ERROR] Athena mode requires boto3 client.")
        print("        Use --mode mock for SQL generation.")
        print("        To execute, import this module and call:")
        print("          extract_all(athena_client=client)")

    elif args.mode == "merge":
        # 세그먼트 CSV 병합
        merged = merge_segment_results(
            raw_dir=args.raw_dir,
            output_path=os.path.join(args.raw_dir, "segment_all_weekly.csv"),
        )

    elif args.mode == "merge-all":
        # 기존 v2 + 세그먼트 = v3 통합
        merged = merge_with_existing(
            existing_path="analysis/results/weekly/merged_all_v2_weekly.csv",
            segment_path=os.path.join(args.raw_dir, "segment_all_weekly.csv"),
            output_path=os.path.join(args.raw_dir, "merged_all_v3_weekly.csv"),
        )

    elif args.mode == "validate":
        # 데이터 검증
        v3_path = os.path.join(args.raw_dir, "merged_all_v3_weekly.csv")
        if not os.path.exists(v3_path):
            print(f"[ERROR] File not found: {v3_path}")
            print("        Run --mode merge-all first.")
        else:
            df = pd.read_csv(v3_path)
            df["week_start"] = pd.to_datetime(df["week_start"])
            results = validate_segment_data(df)
            print("\n--- Data Validation Results ---")
            print(f"  Rows: {results['total_rows']} (expected {results['expected_rows']})")
            print(f"  Cols: {results['total_cols']}")
            if results["null_counts"]:
                print(f"  Null columns: {len(results['null_counts'])}")
                for col, cnt in results["null_counts"].items():
                    print(f"    {col}: {cnt} nulls")
            for check in results["consistency_checks"]:
                status_icon = "OK" if check["status"] == "PASS" else "!!"
                print(f"  [{status_icon}] {check['check']}")
                if "avg_ratio" in check and check["avg_ratio"] is not None:
                    print(f"       avg_ratio = {check['avg_ratio']}")

    # 주간 목록 확인 (모든 모드)
    weeks = generate_weeks()
    print(f"\nWeeks: {len(weeks)}")
    print(f"  First: {weeks[0]['week_start']} ~ {weeks[0]['week_end']}")
    print(f"  Last:  {weeks[-1]['week_start']} ~ {weeks[-1]['week_end']}")
