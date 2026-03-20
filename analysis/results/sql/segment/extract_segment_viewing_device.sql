-- Query Group: viewing_device
-- Description: 시청 디바이스별 세그먼트 (WH x TV/모바일/PC)
-- Metrics: con_WH_tv, con_WH_mobile, con_WH_pc
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_viewing_device_weekly.csv


-- ============================================================
-- segment_viewing_device: 디바이스별 시청시간 (시간 단위)
-- 테이블: prod_ds.watch_mart_v1_precook_02
-- 디바이스 매핑 (poc_category 기반):
--   TV: 'Smart TV' 또는 LIKE '%TV%'
--   Mobile: 'MO WEB', 'APP(iOS)', 'APP(Android)'
--   PC: 'PC WEB', 'Tablet'
-- ============================================================

SELECT
    DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
    DATE_ADD('day', 6, DATE_TRUNC('week', CAST(kst_time AS DATE))) AS week_end,

    -- TV: Smart TV 및 TV 관련 카테고리
    ROUND(SUM(CASE
        WHEN poc_category = 'Smart TV' OR poc_category LIKE '%TV%'
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_tv,

    -- Mobile: 모바일 웹 + iOS/Android 앱
    ROUND(SUM(CASE
        WHEN poc_category IN ('MO WEB', 'APP(iOS)', 'APP(Android)')
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_mobile,

    -- PC: PC 웹 + 태블릿
    ROUND(SUM(CASE
        WHEN poc_category IN ('PC WEB', 'Tablet')
        THEN con_wh_m01_sc ELSE 0
    END) / 3600.0, 2) AS con_WH_pc

FROM prod_ds.watch_mart_v1_precook_02
WHERE kst_time >= '2025-01-06'
  AND kst_time <= '2026-02-22'
GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
ORDER BY week_start
