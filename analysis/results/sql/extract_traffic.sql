-- Domain: traffic
-- Description: 트래픽 주간 지표 (usr_DAU, usr_WAU, usr_MAU, stickiness)
-- Metrics: usr_DAU, usr_WAU, usr_MAU, stickiness
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/traffic_weekly.csv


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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
        WHERE kst_time >= '2025-01-06'
          AND kst_time <= '2026-02-22'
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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- usr_MAU: 일요일 기준 rolling 30일 DISTINCT
-- 주별 일요일 날짜를 구한 뒤, 해당 일요일 기준 30일 이내 활성 사용자 수
week_sundays AS (
    SELECT DISTINCT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        MAX(kst_time) AS sunday_date
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
