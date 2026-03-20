"""
Weekly Metrics Extraction for Ontology Analysis

26개 L1 메트릭을 주간 집계로 추출합니다.
기간: 2025-01-06 (월) ~ 2026-02-22 (일), 57주

집계 방식:
  - stock (usr_PU, usr_RU 등): 주 마지막 날(일요일) 스냅샷
  - flow (usr_PA, usr_PC 등): 주간 SUM
  - ratio (usr_PCR, stickiness 등): 분자/분모 합산 후 계산

실행 방식:
  - Mock 모드: SQL만 생성하여 파일로 저장 (기본)
  - Athena 모드: boto3로 직접 실행 (athena_client 필요)

참조:
  - ceo-kpi-agent/src/skills/subscriber/standard_queries.py
  - ceo-kpi-agent/src/skills/traffic/standard_queries.py
  - ceo-kpi-agent/src/skills/viewing/ (4개 서브모듈)
  - ceo-kpi-agent/src/skills/content/standard_queries.py
  - docs/data-extraction-plan.md (집계 명세)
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
# 기간 설정
# ---------------------------------------------------------------------------
DATE_FROM = "2025-01-06"  # 첫 번째 월요일
DATE_TO = "2026-02-22"    # 마지막 일요일
TOTAL_WEEKS = 57

# ---------------------------------------------------------------------------
# KST → UTC 변환 (watchlog_agg_v1 계열 파티션용)
# ---------------------------------------------------------------------------
# KST 2025-01-06 00:00 = UTC 2025-01-05 15:00
# KST 2026-02-23 00:00 = UTC 2026-02-22 15:00
UTC_FROM = "2025-01-05-15"
UTC_TO = "2026-02-22-15"


def _kst_date_to_utc_hour(kst_date: str) -> str:
    """KST 날짜 시작(00:00 KST)을 UTC 파티션 키로 변환.
    예: '2025-01-06' -> '2025-01-05-15'
    """
    d = date.fromisoformat(kst_date)
    prev = d - timedelta(days=1)
    return f"{prev.isoformat()}-15"


def _kst_date_to_utc_hour_end(kst_date: str) -> str:
    """KST 날짜 끝(다음날 00:00 KST)을 UTC 파티션 키로 변환.
    예: '2025-01-12' -> '2025-01-12-15'
    """
    return f"{kst_date}-15"


# ---------------------------------------------------------------------------
# 26개 메트릭 정의
# ---------------------------------------------------------------------------
METRICS_CATALOG = {
    # subscriber 도메인 (6개)
    "usr_PU":  {"domain": "subscriber", "type": "stock",  "name": "유료 구독자 수",  "unit": "명"},
    "usr_PA":  {"domain": "subscriber", "type": "flow",   "name": "신규 구독자",    "unit": "명"},
    "usr_PC":  {"domain": "subscriber", "type": "flow",   "name": "해지 구독자",    "unit": "명"},
    "usr_PCR": {"domain": "subscriber", "type": "ratio",  "name": "해지율",         "unit": "%"},
    "usr_NRS": {"domain": "subscriber", "type": "flow",   "name": "순증 구독자",    "unit": "명"},
    "usr_RU":  {"domain": "subscriber", "type": "flow",   "name": "회원 가입 사용자", "unit": "명"},
    # traffic 도메인 (4개)
    "usr_DAU":    {"domain": "traffic", "type": "flow",  "name": "일간 활성 사용자", "unit": "명"},
    "usr_WAU":    {"domain": "traffic", "type": "stock", "name": "주간 활성 사용자", "unit": "명"},
    "usr_MAU":    {"domain": "traffic", "type": "stock", "name": "월간 활성 사용자", "unit": "명"},
    "stickiness": {"domain": "traffic", "type": "ratio", "name": "스티키니스",      "unit": "%"},
    # viewing 도메인 (13개)
    "con_WH":   {"domain": "viewing", "type": "flow",  "name": "총 시청시간",      "unit": "시간"},
    "con_WU":   {"domain": "viewing", "type": "flow",  "name": "시청자 수",        "unit": "명"},
    "con_WS":   {"domain": "viewing", "type": "flow",  "name": "시청 시작수",      "unit": "회"},
    "con_WV":   {"domain": "viewing", "type": "flow",  "name": "시청 방문일",      "unit": "일"},
    "con_WHPU": {"domain": "viewing", "type": "ratio", "name": "유저당 시청시간",   "unit": "분"},
    "con_WHPS": {"domain": "viewing", "type": "ratio", "name": "시작당 시청시간",   "unit": "분"},
    "con_WHPV": {"domain": "viewing", "type": "ratio", "name": "방문일당 시청시간", "unit": "분"},
    "con_WE":   {"domain": "viewing", "type": "flow",  "name": "쇼츠 시청 진입",   "unit": "회"},
    "con_WG":   {"domain": "viewing", "type": "flow",  "name": "쇼츠 집중 시청",   "unit": "회"},
    "con_WGPS": {"domain": "viewing", "type": "ratio", "name": "쇼츠 집중도",     "unit": "%"},
    "con_WF":   {"domain": "viewing", "type": "ratio", "name": "시청 완주도",     "unit": "%"},
    "con_WIU":  {"domain": "viewing", "type": "stock", "name": "동시 시청자",     "unit": "명"},
    "con_Imp":  {"domain": "viewing", "type": "flow",  "name": "콘텐츠 노출",     "unit": "회"},
    # content 도메인 (3개)
    "con_UAP": {"domain": "content", "type": "flow", "name": "콘텐츠 구독 기여", "unit": "명"},
    "con_UAR": {"domain": "content", "type": "flow", "name": "콘텐츠 가입 기여", "unit": "명"},
    "con_UR":  {"domain": "content", "type": "flow", "name": "콘텐츠 리텐션 기여", "unit": "점수"},
}


# ---------------------------------------------------------------------------
# 도메인별 추출 SQL 정의
# ---------------------------------------------------------------------------
# 방식 B: DATE_TRUNC('week') GROUP BY로 57주 일괄 추출
# 각 쿼리는 ceo-kpi-agent의 L1 표준 쿼리 로직을 기반으로 하되,
# 주간 집계로 변환하였음.
# ---------------------------------------------------------------------------

EXTRACTION_QUERIES = {

    # ===========================================================================
    # subscriber 도메인
    # ===========================================================================
    "subscriber": {
        "description": "구독자 주간 지표 (usr_PU, usr_PA, usr_PC, usr_PCR, usr_NRS)",
        "output_file": "subscriber_weekly.csv",
        "metrics": ["usr_PU", "usr_PA", "usr_PC", "usr_PCR", "usr_NRS"],
        "sql": f"""
-- ============================================================
-- subscriber_weekly: usr_PU, usr_PA, usr_PC, usr_PCR, usr_NRS
-- 출처: ceo-kpi-agent subscriber/standard_queries.py
-- 집계: stock(PU) = 주말(일요일) 스냅샷, flow(PA/PC) = 주간 SUM
--        ratio(PCR) = 주간 PC / 주간 PU, flow(NRS) = PA - PC
-- ============================================================

-- Step 1: 주별 일요일 날짜 매핑 (stock 스냅샷용)
WITH week_sundays AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        MAX(kst_time) AS sunday_date
    FROM prod_ds.subscriber_v2_snapshot
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- Step 2: usr_PU (주말 스냅샷, 3-table UNION)
weekly_pu AS (
    SELECT
        ws.week_start,
        COUNT(DISTINCT subscribe_identifier) AS usr_PU
    FROM week_sundays ws
    INNER JOIN (
        SELECT kst_time, COALESCE(charge_no, subscription_no) AS subscribe_identifier
        FROM prod_ds.subscriber_v2_snapshot
        WHERE user_state = '누적'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '누적'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '누적'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    ) sub ON sub.kst_time = ws.sunday_date
    GROUP BY ws.week_start
),

-- Step 3: usr_PA (주간 SUM, 3-table UNION)
weekly_pa AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT subscribe_identifier) AS usr_PA
    FROM (
        SELECT kst_time, COALESCE(charge_no, subscription_no) AS subscribe_identifier
        FROM prod_ds.subscriber_v2_snapshot
        WHERE user_state = '신규' AND user_detail_state = 'new'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '신규'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '신규'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    )
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- Step 4: usr_PC (주간 SUM, 3-table UNION)
weekly_pc AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT subscribe_identifier) AS usr_PC
    FROM (
        SELECT kst_time, COALESCE(charge_no, subscription_no) AS subscribe_identifier
        FROM prod_ds.subscriber_v2_snapshot
        WHERE user_state = '해지'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '해지'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '해지'
          AND kst_time >= '{DATE_FROM}' AND kst_time <= '{DATE_TO}'
    )
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    pu.week_start,
    DATE_ADD('day', 6, pu.week_start) AS week_end,
    pu.usr_PU,
    COALESCE(pa.usr_PA, 0) AS usr_PA,
    COALESCE(pc.usr_PC, 0) AS usr_PC,
    -- usr_PCR: 주간 파생 (PC / PU * 100)
    ROUND(COALESCE(pc.usr_PC, 0) * 100.0 / NULLIF(pu.usr_PU, 0), 4) AS usr_PCR,
    -- usr_NRS: PA - PC
    COALESCE(pa.usr_PA, 0) - COALESCE(pc.usr_PC, 0) AS usr_NRS
FROM weekly_pu pu
LEFT JOIN weekly_pa pa ON pu.week_start = pa.week_start
LEFT JOIN weekly_pc pc ON pu.week_start = pc.week_start
ORDER BY pu.week_start
""",
    },

    # ===========================================================================
    # subscriber - usr_RU (별도 테이블)
    # ===========================================================================
    "subscriber_ru": {
        "description": "회원 가입 사용자 주간 지표 (usr_RU)",
        "output_file": "subscriber_ru_weekly.csv",
        "metrics": ["usr_RU"],
        "sql": f"""
-- ============================================================
-- subscriber_ru_weekly: usr_RU (주간 신규 가입 사용자)
-- 출처: ceo-kpi-agent subscriber/standard_queries.py (usr_RU)
-- 테이블: prod_de_neat.user_meta_v1__latest
-- 집계: flow = 주간 SUM (해당 주 신규 가입자 수)
-- ============================================================

SELECT
    DATE_TRUNC('week', DATE(join_time_utc + INTERVAL '9' HOUR)) AS week_start,
    COUNT(DISTINCT user_no) AS usr_RU
FROM prod_de_neat.user_meta_v1__latest
WHERE DATE(join_time_utc + INTERVAL '9' HOUR) >= DATE('{DATE_FROM}')
  AND DATE(join_time_utc + INTERVAL '9' HOUR) <= DATE('{DATE_TO}')
GROUP BY DATE_TRUNC('week', DATE(join_time_utc + INTERVAL '9' HOUR))
ORDER BY week_start
""",
    },

    # ===========================================================================
    # traffic 도메인
    # ===========================================================================
    "traffic": {
        "description": "트래픽 주간 지표 (usr_DAU, usr_WAU, usr_MAU, stickiness)",
        "output_file": "traffic_weekly.csv",
        "metrics": ["usr_DAU", "usr_WAU", "usr_MAU", "stickiness"],
        "sql": f"""
-- ============================================================
-- traffic_weekly: usr_DAU (주간 AVG), usr_WAU (주간 DISTINCT),
--                 usr_MAU (일요일 기준 rolling 30일), stickiness
-- 출처: ceo-kpi-agent traffic/standard_queries.py
-- 테이블: prod_ds.user_session_v2_precook_02
-- ============================================================

WITH daily_active AS (
    SELECT
        kst_time,
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        user_identifier
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
),

-- usr_DAU: 주간 AVG (일별 DAU의 7일 평균)
weekly_dau AS (
    SELECT
        week_start,
        AVG(daily_cnt) AS usr_DAU
    FROM (
        SELECT
            DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
            kst_time,
            COUNT(DISTINCT user_identifier) AS daily_cnt
        FROM prod_ds.user_session_v2_precook_02
        WHERE kst_time >= '{DATE_FROM}'
          AND kst_time <= '{DATE_TO}'
        GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE)), kst_time
    )
    GROUP BY week_start
),

-- usr_WAU: 주간 DISTINCT (DATE_TRUNC week 기준)
weekly_wau AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT user_identifier) AS usr_WAU
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- usr_MAU: 일요일 기준 rolling 30일 DISTINCT
-- 주별 일요일 날짜를 구한 뒤, 해당 일요일 기준 30일 이내 활성 사용자 수
week_sundays AS (
    SELECT DISTINCT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        MAX(kst_time) AS sunday_date
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

weekly_mau AS (
    SELECT
        ws.week_start,
        COUNT(DISTINCT s.user_identifier) AS usr_MAU
    FROM week_sundays ws
    INNER JOIN prod_ds.user_session_v2_precook_02 s
        ON s.kst_time >= DATE_FORMAT(DATE_ADD('day', -30, DATE(ws.sunday_date)), '%Y-%m-%d')
       AND s.kst_time <= ws.sunday_date
    GROUP BY ws.week_start
)

SELECT
    d.week_start,
    DATE_ADD('day', 6, d.week_start) AS week_end,
    ROUND(d.usr_DAU) AS usr_DAU,
    w.usr_WAU,
    m.usr_MAU,
    -- stickiness: 주간 DAU_AVG / MAU * 100
    ROUND(d.usr_DAU * 100.0 / NULLIF(m.usr_MAU, 0), 2) AS stickiness
FROM weekly_dau d
LEFT JOIN weekly_wau w ON d.week_start = w.week_start
LEFT JOIN weekly_mau m ON d.week_start = m.week_start
ORDER BY d.week_start
""",
    },

    # ===========================================================================
    # viewing 도메인 - core (con_WH, con_WU, con_WS, con_WV)
    # ===========================================================================
    "viewing_core": {
        "description": "시청 core 주간 지표 (con_WH, con_WU, con_WS, con_WV)",
        "output_file": "viewing_weekly.csv",
        "metrics": ["con_WH", "con_WU", "con_WS", "con_WV"],
        "sql": f"""
-- ============================================================
-- viewing_weekly: con_WH, con_WU, con_WS, con_WV
-- 출처: ceo-kpi-agent viewing/viewing_core.py
-- 테이블: prod_ds.watch_mart_v1_precook_02 (WH)
--         prod_de_neat.watchlog_agg_v1 (WU, WS-long, WV)
--         prod_de_neat.watchlog_agg_v1_shorts (WS-short)
-- 집계: flow = 주간 SUM
-- 주의: watchlog 계열은 utc_time 파티션 사용
-- ============================================================

-- con_WH (watch_mart, kst_time 파티션)
WITH weekly_wh AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        SUM(con_wh_m01_sc) / 3600.0 AS con_WH
    FROM prod_ds.watch_mart_v1_precook_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_WU (watchlog_agg_v1, utc_time 파티션 → KST 변환)
weekly_wu AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        COUNT(DISTINCT CASE WHEN log_type_cnt['01'] > 0 THEN user_no END) AS con_WU
    FROM prod_de_neat.watchlog_agg_v1
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR))
),

-- con_WS: Long-form + Short-form 합산
weekly_ws_long AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        SUM(COALESCE(log_type_cnt['01'], 0)) AS ws_long
    FROM prod_de_neat.watchlog_agg_v1
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR))
),

weekly_ws_short AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        SUM(COALESCE(log_type_cnt['71'], 0)) AS ws_short
    FROM prod_de_neat.watchlog_agg_v1_shorts
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR))
),

-- con_WV: 주간 user-date 조합 수
weekly_wv AS (
    SELECT
        DATE_TRUNC('week', kst_date) AS week_start,
        COUNT(DISTINCT (user_no, kst_date)) AS con_WV
    FROM (
        SELECT
            user_no,
            DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR) AS kst_date
        FROM prod_de_neat.watchlog_agg_v1
        WHERE utc_time >= '{UTC_FROM}'
          AND utc_time < '{UTC_TO}'
          AND (COALESCE(log_type_cnt['01'], 0) > 0 OR COALESCE(log_type_cnt['71'], 0) > 0)
    )
    GROUP BY DATE_TRUNC('week', kst_date)
)

SELECT
    wh.week_start,
    DATE_ADD('day', 6, wh.week_start) AS week_end,
    ROUND(wh.con_WH, 2) AS con_WH,
    wu.con_WU,
    COALESCE(wsl.ws_long, 0) + COALESCE(wss.ws_short, 0) AS con_WS,
    wv.con_WV
FROM weekly_wh wh
LEFT JOIN weekly_wu wu ON wh.week_start = wu.week_start
LEFT JOIN weekly_ws_long wsl ON wh.week_start = wsl.week_start
LEFT JOIN weekly_ws_short wss ON wh.week_start = wss.week_start
LEFT JOIN weekly_wv wv ON wh.week_start = wv.week_start
ORDER BY wh.week_start
""",
    },

    # ===========================================================================
    # viewing 도메인 - derived (con_WHPU, con_WHPS, con_WHPV)
    # ===========================================================================
    "viewing_derived": {
        "description": "시청 파생 주간 지표 (con_WHPU, con_WHPS, con_WHPV)",
        "output_file": "viewing_derived_weekly.csv",
        "metrics": ["con_WHPU", "con_WHPS", "con_WHPV"],
        "sql": f"""
-- ============================================================
-- viewing_derived_weekly: con_WHPU, con_WHPS, con_WHPV
-- 출처: ceo-kpi-agent viewing/viewing_derived.py
-- 테이블: prod_de_neat.watchlog_agg_v1 + watchlog_agg_v1_shorts
-- 집계: ratio = 주간 분자 SUM / 주간 분모 SUM
-- 주의: 일별 비율의 평균이 아니라, 주간 총량으로 계산
-- ============================================================

WITH watch_union AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        user_no,
        log_type_cnt['01'] AS ws,
        view_duration_media - view_duration_ad AS view_duration,
        DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR) AS kst_date
    FROM prod_de_neat.watchlog_agg_v1
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
    UNION ALL
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        user_no,
        log_type_cnt['71'] AS ws,
        view_duration_playback_real AS view_duration,
        DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR) AS kst_date
    FROM prod_de_neat.watchlog_agg_v1_shorts
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
),

weekly_agg AS (
    SELECT
        week_start,
        SUM(view_duration) / 3600.0 AS total_watch_hours,
        COUNT(DISTINCT CASE WHEN ws > 0 THEN user_no END) AS unique_viewers,
        SUM(COALESCE(ws, 0)) AS total_starts,
        COUNT(DISTINCT CASE WHEN ws > 0
            THEN CONCAT(CAST(user_no AS VARCHAR), DATE_FORMAT(kst_date, '%Y-%m-%d'))
        END) AS visit_days
    FROM watch_union
    GROUP BY week_start
)

SELECT
    week_start,
    DATE_ADD('day', 6, week_start) AS week_end,
    -- con_WHPU: 총 시청시간(초) / 시청자 수 / 60 → 분
    ROUND(total_watch_hours * 3600.0 / NULLIF(unique_viewers, 0) / 60.0, 2) AS con_WHPU,
    -- con_WHPS: 총 시청시간(초) / 시작수 / 60 → 분
    ROUND(total_watch_hours * 3600.0 / NULLIF(total_starts, 0) / 60.0, 2) AS con_WHPS,
    -- con_WHPV: 총 시청시간(초) / 방문일수 / 60 → 분
    ROUND(total_watch_hours * 3600.0 / NULLIF(visit_days, 0) / 60.0, 2) AS con_WHPV
FROM weekly_agg
ORDER BY week_start
""",
    },

    # ===========================================================================
    # viewing 도메인 - shorts (con_WE, con_WG, con_WGPS)
    # ===========================================================================
    "viewing_shorts": {
        "description": "쇼츠 주간 지표 (con_WE, con_WG, con_WGPS)",
        "output_file": "viewing_shorts_weekly.csv",
        "metrics": ["con_WE", "con_WG", "con_WGPS"],
        "sql": f"""
-- ============================================================
-- viewing_shorts_weekly: con_WE, con_WG, con_WGPS
-- 출처: ceo-kpi-agent viewing/viewing_shorts.py
-- 테이블: prod_de_neat.watchlog_agg_v1_shorts
-- 집계: flow(WE/WG) = 주간 SUM, ratio(WGPS) = WG/WS_shorts
-- ============================================================

SELECT
    DATE_TRUNC('week', DATE(AT_TIMEZONE(DATE_PARSE(utc_time, '%Y-%m-%d-%H'), 'Asia/Seoul'))) AS week_start,
    DATE_ADD('day', 6,
        DATE_TRUNC('week', DATE(AT_TIMEZONE(DATE_PARSE(utc_time, '%Y-%m-%d-%H'), 'Asia/Seoul')))
    ) AS week_end,
    -- con_WE: order_no=1 이벤트 합산
    SUM(CASE WHEN order_no = 1 THEN 1 ELSE 0 END) AS con_WE,
    -- con_WG: 5초 이상 시청 이벤트 합산
    COUNT(CASE WHEN view_duration_playback_real >= 5 THEN 1 END) AS con_WG,
    -- con_WGPS: WG / WS_shorts * 100
    ROUND(
        100.0 * COUNT(CASE WHEN view_duration_playback_real >= 5 THEN 1 END)
        / NULLIF(SUM(COALESCE(log_type_cnt['71'], 0)), 0),
        2
    ) AS con_WGPS
FROM prod_de_neat.watchlog_agg_v1_shorts
WHERE utc_time >= '{UTC_FROM}'
  AND utc_time < '{UTC_TO}'
GROUP BY DATE_TRUNC('week', DATE(AT_TIMEZONE(DATE_PARSE(utc_time, '%Y-%m-%d-%H'), 'Asia/Seoul')))
ORDER BY week_start
""",
    },

    # ===========================================================================
    # viewing 도메인 - advanced (con_WF, con_WIU, con_Imp)
    # ===========================================================================
    "viewing_advanced": {
        "description": "시청 고급 주간 지표 (con_WF, con_WIU, con_Imp)",
        "output_file": "viewing_advanced_weekly.csv",
        "metrics": ["con_WF", "con_WIU", "con_Imp"],
        "sql": f"""
-- ============================================================
-- viewing_advanced_weekly: con_WF, con_WIU, con_Imp
-- 출처: ceo-kpi-agent viewing/viewing_advanced.py
-- 테이블: prod_ds.watch_v1_plain_02 (WF)
--         prod_ds.watch_instant_v1_precook_vod_01 (WIU)
--         prod_de_neat.fba_clean_v1_impression (Imp)
-- ============================================================

-- con_WF: 주간 AVG(view_duration_media)  -- 전체 평균 완주도
WITH weekly_wf AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        AVG(view_duration_media) AS con_WF
    FROM prod_ds.watch_v1_plain_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_WIU: 주간 AVG(concurrent_users)
weekly_wiu AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        AVG(concurrent_users) AS con_WIU
    FROM prod_ds.watch_instant_v1_precook_vod_01
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_Imp: 주간 SUM(impressions) — line_banner + main_banner
weekly_imp AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(
            DATE_FORMAT(DATE_ADD('hour', 9, DATE_PARSE(utc_time, '%Y-%m-%d-%H')), '%Y-%m-%d'),
            '%Y-%m-%d'
        ))) AS week_start,
        COUNT(user_profile_no) AS con_Imp
    FROM prod_de_neat.fba_clean_v1_impression
    WHERE utc_time >= '{UTC_FROM}'
      AND utc_time < '{UTC_TO}'
      AND band_type IN ('BANNER_LINE', 'BN2940')
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(
        DATE_FORMAT(DATE_ADD('hour', 9, DATE_PARSE(utc_time, '%Y-%m-%d-%H')), '%Y-%m-%d'),
        '%Y-%m-%d'
    )))
)

SELECT
    wf.week_start,
    DATE_ADD('day', 6, wf.week_start) AS week_end,
    ROUND(wf.con_WF, 2) AS con_WF,
    ROUND(wiu.con_WIU) AS con_WIU,
    imp.con_Imp
FROM weekly_wf wf
LEFT JOIN weekly_wiu wiu ON wf.week_start = wiu.week_start
LEFT JOIN weekly_imp imp ON wf.week_start = imp.week_start
ORDER BY wf.week_start
""",
    },

    # ===========================================================================
    # content 도메인 (con_UAP, con_UAR, con_UR)
    # ===========================================================================
    "content": {
        "description": "콘텐츠 기여 주간 지표 (con_UAP, con_UAR, con_UR)",
        "output_file": "content_weekly.csv",
        "metrics": ["con_UAP", "con_UAR", "con_UR"],
        "sql": f"""
-- ============================================================
-- content_weekly: con_UAP, con_UAR, con_UR
-- 출처: ceo-kpi-agent content/standard_queries.py
-- 집계: flow = 주간 SUM (콘텐츠 레벨 → 전체 합산)
-- ============================================================

-- con_UAP: 주간 구독 기여 사용자 (가중치 보정 포함)
WITH weekly_uap AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT a.user_no) AS con_UAP_raw
    FROM prod_ds.watch_v1_ua_precook_newbee a
    WHERE a.kst_time >= '{DATE_FROM}'
      AND a.kst_time <= '{DATE_TO}'
      AND a.is_paid = true
      AND a.view_rank = 1
    GROUP BY DATE_TRUNC('week', CAST(a.kst_time AS DATE))
),

-- no_watch_weight 보정 계수
weekly_weight AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        AVG(CAST(pur_total AS DOUBLE) / NULLIF(pur_total_watch_1d, 0)) AS no_watch_weight
    FROM prod_ds.watch_v1_ua_sub_no_watch_weight_02
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_UAR: 주간 가입 기여 사용자
weekly_uar AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT a.user_no) AS con_UAR
    FROM prod_ds.watch_v1_ua_precook_newbee a
    WHERE a.kst_time >= '{DATE_FROM}'
      AND a.kst_time <= '{DATE_TO}'
      AND NOT a.is_paid
      AND a.is_join_today
      AND a.view_rank = 1
    GROUP BY DATE_TRUNC('week', CAST(a.kst_time AS DATE))
),

-- con_UR: 주간 리텐션 기여 점수 합산
weekly_ur AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        SUM(con_ur_m01) AS con_UR
    FROM prod_ds.con_ur_v1_m01
    WHERE kst_time >= '{DATE_FROM}'
      AND kst_time <= '{DATE_TO}'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    uap.week_start,
    DATE_ADD('day', 6, uap.week_start) AS week_end,
    -- con_UAP: 보정 가중치 적용
    CAST(ROUND(uap.con_UAP_raw * COALESCE(w.no_watch_weight, 1.0)) AS BIGINT) AS con_UAP,
    uar.con_UAR,
    ROUND(ur.con_UR, 2) AS con_UR
FROM weekly_uap uap
LEFT JOIN weekly_weight w ON uap.week_start = w.week_start
LEFT JOIN weekly_uar uar ON uap.week_start = uar.week_start
LEFT JOIN weekly_ur ur ON uap.week_start = ur.week_start
ORDER BY uap.week_start
""",
    },
}


# ---------------------------------------------------------------------------
# 주간 날짜 생성 유틸리티
# ---------------------------------------------------------------------------
def generate_weeks(start: str, end: str) -> list[dict]:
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
def save_queries(output_dir: str = "analysis/results/sql") -> dict[str, str]:
    """모든 추출 SQL을 파일로 저장합니다.

    Returns:
        {domain_key: sql_file_path}
    """
    os.makedirs(output_dir, exist_ok=True)
    saved = {}
    for key, config in EXTRACTION_QUERIES.items():
        filename = f"extract_{key}.sql"
        filepath = os.path.join(output_dir, filename)
        header = f"-- Domain: {key}\n-- Description: {config['description']}\n"
        header += f"-- Metrics: {', '.join(config['metrics'])}\n"
        header += f"-- Period: {DATE_FROM} ~ {DATE_TO} ({TOTAL_WEEKS} weeks)\n"
        header += f"-- Output: data/weekly/raw/{config['output_file']}\n\n"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(header + config["sql"])
        saved[key] = filepath
    return saved


# ---------------------------------------------------------------------------
# Athena 실행 (실제 모드)
# ---------------------------------------------------------------------------
def extract_domain(domain_key: str, athena_client=None):
    """단일 도메인 SQL을 실행하여 결과를 반환합니다.

    Args:
        domain_key: EXTRACTION_QUERIES의 키
        athena_client: boto3 Athena client (None이면 Mock 모드)

    Returns:
        pd.DataFrame or None (Mock 모드 시)
    """
    if domain_key not in EXTRACTION_QUERIES:
        raise ValueError(f"Unknown domain: {domain_key}. Available: {list(EXTRACTION_QUERIES.keys())}")

    config = EXTRACTION_QUERIES[domain_key]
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


def extract_all(athena_client=None, output_dir: str = "analysis/results"):
    """전체 메트릭 추출 실행.

    Mock 모드(athena_client=None): SQL을 파일로 저장만 함.
    Athena 모드: 실행 후 결과를 CSV로 저장.

    Returns:
        dict with status per domain
    """
    results = {}

    if athena_client is None:
        # Mock 모드: SQL 파일만 저장
        sql_dir = os.path.join(output_dir, "sql")
        saved = save_queries(sql_dir)
        for key, path in saved.items():
            config = EXTRACTION_QUERIES[key]
            results[key] = {
                "status": "mock_saved",
                "sql_file": path,
                "metrics": config["metrics"],
                "output_file": config["output_file"],
            }
        print(f"\n[MOCK] {len(saved)} SQL files saved to {sql_dir}/")
        print(f"[MOCK] Total metrics covered: "
              f"{sum(len(c['metrics']) for c in EXTRACTION_QUERIES.values())}")
        return results

    # 실제 Athena 실행
    for key, config in EXTRACTION_QUERIES.items():
        query_id = extract_domain(key, athena_client)
        results[key] = {
            "status": "submitted",
            "query_id": query_id,
            "metrics": config["metrics"],
        }

    return results


# ---------------------------------------------------------------------------
# 결과 병합 (Athena 실행 후)
# ---------------------------------------------------------------------------
def merge_results(raw_dir: str = "data/weekly/raw",
                  output_path: str = "data/weekly/merged/all_metrics_weekly.csv"):
    """도메인별 CSV를 단일 DataFrame으로 병합합니다.

    Returns:
        pd.DataFrame (57 rows x 26+ columns)
    """
    if pd is None:
        raise ImportError("pandas is required for merge")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # 주간 베이스 프레임 생성
    weeks = generate_weeks(DATE_FROM, DATE_TO)
    base_df = pd.DataFrame(weeks)
    base_df["week_start"] = pd.to_datetime(base_df["week_start"])

    # 도메인별 CSV 로드 및 병합
    domain_files = {
        "subscriber": "subscriber_weekly.csv",
        "subscriber_ru": "subscriber_ru_weekly.csv",
        "traffic": "traffic_weekly.csv",
        "viewing_core": "viewing_weekly.csv",
        "viewing_derived": "viewing_derived_weekly.csv",
        "viewing_shorts": "viewing_shorts_weekly.csv",
        "viewing_advanced": "viewing_advanced_weekly.csv",
        "content": "content_weekly.csv",
    }

    merged = base_df.copy()
    for domain, filename in domain_files.items():
        filepath = os.path.join(raw_dir, filename)
        if not os.path.exists(filepath):
            print(f"[WARN] Missing: {filepath}")
            continue
        domain_df = pd.read_csv(filepath)
        domain_df["week_start"] = pd.to_datetime(domain_df["week_start"])
        # week_end, week_start 외 모든 컬럼 병합
        merge_cols = [c for c in domain_df.columns if c not in ("week_end",)]
        merged = merged.merge(domain_df[merge_cols], on="week_start", how="left")

    # 정렬 및 저장
    merged = merged.sort_values("week_start").reset_index(drop=True)
    merged.to_csv(output_path, index=False)
    print(f"[MERGED] Saved: {output_path} ({len(merged)} rows x {len(merged.columns)} cols)")
    return merged


def save_results(df, output_dir: str = "analysis/results"):
    """분석 결과를 CSV + JSON으로 저장합니다."""
    if pd is None or df is None:
        print("[SKIP] No DataFrame to save")
        return

    os.makedirs(output_dir, exist_ok=True)

    csv_path = os.path.join(output_dir, "all_metrics_weekly.csv")
    df.to_csv(csv_path, index=False)

    json_path = os.path.join(output_dir, "all_metrics_weekly.json")
    df.to_json(json_path, orient="records", date_format="iso", indent=2, force_ascii=False)

    # 메타데이터
    meta = {
        "extraction_date": date.today().isoformat(),
        "period": {"from": DATE_FROM, "to": DATE_TO, "weeks": TOTAL_WEEKS},
        "metrics_count": len(METRICS_CATALOG),
        "metrics": list(METRICS_CATALOG.keys()),
        "rows": len(df),
        "columns": list(df.columns),
        "domains": list(EXTRACTION_QUERIES.keys()),
    }
    meta_path = os.path.join(output_dir, "extraction_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"[SAVE] CSV: {csv_path}")
    print(f"[SAVE] JSON: {json_path}")
    print(f"[SAVE] Meta: {meta_path}")


# ---------------------------------------------------------------------------
# 엔트리포인트
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Weekly Metrics Extraction")
    parser.add_argument("--mode", choices=["mock", "athena"], default="mock",
                        help="실행 모드: mock(SQL 저장만) / athena(실제 실행)")
    parser.add_argument("--output-dir", default="analysis/results",
                        help="결과 저장 디렉토리")
    args = parser.parse_args()

    print("=" * 60)
    print("CEO KPI Ontology - Weekly Metrics Extraction")
    print(f"Period: {DATE_FROM} ~ {DATE_TO} ({TOTAL_WEEKS} weeks)")
    print(f"Metrics: {len(METRICS_CATALOG)}개")
    print(f"Mode: {args.mode}")
    print("=" * 60)

    # 주간 목록 확인
    weeks = generate_weeks(DATE_FROM, DATE_TO)
    print(f"\nWeeks generated: {len(weeks)}")
    print(f"  First: {weeks[0]['week_start']} ~ {weeks[0]['week_end']}")
    print(f"  Last:  {weeks[-1]['week_start']} ~ {weeks[-1]['week_end']}")

    if args.mode == "mock":
        results = extract_all(athena_client=None, output_dir=args.output_dir)
        print("\n--- Mock Extraction Summary ---")
        for key, info in results.items():
            print(f"  {key}: {info['metrics']} -> {info['sql_file']}")
    else:
        print("\n[ERROR] Athena mode requires boto3 client. Use --mode mock for SQL generation.")
        print("        To execute, import this module and call extract_all(athena_client=client)")
