-- Domain: viewing_advanced
-- Description: 시청 고급 주간 지표 (con_WF, con_WIU, con_Imp)
-- Metrics: con_WF, con_WIU, con_Imp
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/viewing_advanced_weekly.csv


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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_WIU: 주간 AVG(concurrent_users)
weekly_wiu AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        AVG(concurrent_users) AS con_WIU
    FROM prod_ds.watch_instant_v1_precook_vod_01
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
    WHERE utc_time >= '2025-01-05-15'
      AND utc_time < '2026-02-22-15'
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
