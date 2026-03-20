-- Domain: content
-- Description: 콘텐츠 기여 주간 지표 (con_UAP, con_UAR, con_UR)
-- Metrics: con_UAP, con_UAR, con_UR
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/content_weekly.csv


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
    WHERE a.kst_time >= '2025-01-06'
      AND a.kst_time <= '2026-02-22'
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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- con_UAR: 주간 가입 기여 사용자
weekly_uar AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT a.user_no) AS con_UAR
    FROM prod_ds.watch_v1_ua_precook_newbee a
    WHERE a.kst_time >= '2025-01-06'
      AND a.kst_time <= '2026-02-22'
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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
