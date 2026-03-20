-- Query Group: subscriber_channel
-- Description: 구독자 가입채널별 세그먼트 (PA/PC x D2C/KT/LG)
-- Metrics: usr_PA_d2c, usr_PA_kt, usr_PA_lg, usr_PC_d2c, usr_PC_kt
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_subscriber_channel_weekly.csv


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
      AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
      AND kst_time >= '2025-01-06' AND kst_time <= '2026-02-22'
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
