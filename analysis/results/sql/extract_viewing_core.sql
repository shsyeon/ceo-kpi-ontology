-- Domain: viewing_core
-- Description: 시청 core 주간 지표 (con_WH, con_WU, con_WS, con_WV)
-- Metrics: con_WH, con_WU, con_WS, con_WV
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/viewing_weekly.csv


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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_WU (watchlog_agg_v1, utc_time 파티션 → KST 변환)
weekly_wu AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        COUNT(DISTINCT CASE WHEN log_type_cnt['01'] > 0 THEN user_no END) AS con_WU
    FROM prod_de_neat.watchlog_agg_v1
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR))
),

-- con_WS: Long-form + Short-form 합산
weekly_ws_long AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        SUM(COALESCE(log_type_cnt['01'], 0)) AS ws_long
    FROM prod_de_neat.watchlog_agg_v1
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
    GROUP BY DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR))
),

weekly_ws_short AS (
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        SUM(COALESCE(log_type_cnt['71'], 0)) AS ws_short
    FROM prod_de_neat.watchlog_agg_v1_shorts
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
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
        WHERE utc_time >= '2025-01-05-15'
          AND utc_time < '2026-02-22-15'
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
