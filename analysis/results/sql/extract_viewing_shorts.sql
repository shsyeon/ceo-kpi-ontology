-- Domain: viewing_shorts
-- Description: 쇼츠 주간 지표 (con_WE, con_WG, con_WGPS)
-- Metrics: con_WE, con_WG, con_WGPS
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/viewing_shorts_weekly.csv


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
WHERE utc_time >= '2025-01-05-15'
  AND utc_time < '2026-02-22-15'
GROUP BY DATE_TRUNC('week', DATE(AT_TIMEZONE(DATE_PARSE(utc_time, '%Y-%m-%d-%H'), 'Asia/Seoul')))
ORDER BY week_start
