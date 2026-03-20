-- Query Group: traffic_member
-- Description: 트래픽 회원/비회원 세그먼트 (DAU/WAU x member/nonmember)
-- Metrics: usr_DAU_member, usr_DAU_nonmember, usr_WAU_member, usr_WAU_nonmember
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_traffic_member_weekly.csv


-- ============================================================
-- segment_traffic_member: DAU/WAU x 회원/비회원
-- 테이블: prod_ds.user_session_v2_precook_02
-- 세그먼트: is_90d_member (true=회원, false=비회원)
-- DAU = AVG(일별 COUNT DISTINCT) per week
-- WAU = COUNT DISTINCT per week
-- ============================================================

-- DAU: 일별 회원/비회원 카운트 후 주간 평균
WITH daily_member_counts AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        kst_time,
        COUNT(DISTINCT CASE WHEN is_90d_member = true  THEN user_identifier END) AS dau_member,
        COUNT(DISTINCT CASE WHEN is_90d_member = false THEN user_identifier END) AS dau_nonmember
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE)), kst_time
),

weekly_dau AS (
    SELECT
        week_start,
        ROUND(AVG(dau_member))    AS usr_DAU_member,
        ROUND(AVG(dau_nonmember)) AS usr_DAU_nonmember
    FROM daily_member_counts
    GROUP BY week_start
),

-- WAU: 주간 유니크 사용자
weekly_wau AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT CASE WHEN is_90d_member = true  THEN user_identifier END) AS usr_WAU_member,
        COUNT(DISTINCT CASE WHEN is_90d_member = false THEN user_identifier END) AS usr_WAU_nonmember
    FROM prod_ds.user_session_v2_precook_02
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
)

SELECT
    d.week_start,
    DATE_ADD('day', 6, d.week_start) AS week_end,
    d.usr_DAU_member,
    d.usr_DAU_nonmember,
    w.usr_WAU_member,
    w.usr_WAU_nonmember
FROM weekly_dau d
LEFT JOIN weekly_wau w ON d.week_start = w.week_start
ORDER BY d.week_start
