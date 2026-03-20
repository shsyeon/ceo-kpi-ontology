-- Domain: viewing_derived
-- Description: 시청 파생 주간 지표 (con_WHPU, con_WHPS, con_WHPV)
-- Metrics: con_WHPU, con_WHPS, con_WHPV
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/viewing_derived_weekly.csv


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
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
    UNION ALL
    SELECT
        DATE_TRUNC('week', DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR)) AS week_start,
        user_no,
        log_type_cnt['71'] AS ws,
        view_duration_playback_real AS view_duration,
        DATE(DATE_PARSE(utc_time, '%Y-%m-%d-%H') + INTERVAL '9' HOUR) AS kst_date
    FROM prod_de_neat.watchlog_agg_v1_shorts
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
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
