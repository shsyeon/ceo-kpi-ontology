-- Domain: subscriber_ru
-- Description: 회원 가입 사용자 주간 지표 (usr_RU)
-- Metrics: usr_RU
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/raw/subscriber_ru_weekly.csv


-- ============================================================
-- subscriber_ru_weekly: usr_RU (주간 신규 가입 사용자)
-- 출처: ceo-kpi-agent subscriber/standard_queries.py (usr_RU)
-- 테이블: prod_de_neat.user_meta_v1__latest
-- 집계: flow = 주간 SUM (해당 주 신규 가입자 수)
-- ============================================================

SELECT
    DATE_TRUNC('week', DATE(join_time_utc + INTERVAL '9' HOUR)) AS week_start,
    COUNT(DISTINCT user_no) AS usr_RU
FROM prod_de_neat.user_meta_v1__latest
WHERE DATE(join_time_utc + INTERVAL '9' HOUR) >= DATE('2025-01-06')
  AND DATE(join_time_utc + INTERVAL '9' HOUR) <= DATE('2026-02-22')
GROUP BY DATE_TRUNC('week', DATE(join_time_utc + INTERVAL '9' HOUR))
ORDER BY week_start
