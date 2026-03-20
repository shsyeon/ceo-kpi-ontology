-- Query Group: subscriber_prodgroup
-- Description: 구독자 상품별 세그먼트 (PU/PA/PC x 프리미엄/베이직/광고형)
-- Metrics: usr_PU_premium, usr_PU_basic, usr_PU_avod, usr_PA_premium, usr_PA_basic, usr_PA_avod, usr_PC_premium, usr_PC_basic, usr_PC_avod
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_subscriber_prodgroup_weekly.csv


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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
      AND s.kst_time >= '2025-01-06' AND s.kst_time <= '2026-02-22'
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
      AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
      AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
