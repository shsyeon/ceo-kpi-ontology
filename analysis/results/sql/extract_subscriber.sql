-- Domain: subscriber
-- Description: 구독자 주간 지표 (usr_PU, usr_PA, usr_PC, usr_PCR, usr_NRS)
-- Metrics: usr_PU, usr_PA, usr_PC, usr_PCR, usr_NRS
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/subscriber_weekly.csv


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
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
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
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '누적'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '누적'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '신규'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '신규'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, charge_no AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot
        WHERE user_state = '해지'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
        UNION ALL
        SELECT kst_time, subscription_no_extern AS subscribe_identifier
        FROM prod_ds.subscriber_v2_unlinked_snapshot_02
        WHERE user_state = '해지'
          AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
