-- Query Group: content_genre
-- Description: 콘텐츠 구독기여 장르별 (UAP x 드라마/예능/오리지널)
-- Metrics: con_UAP_drama, con_UAP_variety, con_UAP_original
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_content_genre_weekly.csv


-- ============================================================
-- segment_content_genre: 콘텐츠 구독기여(UAP) 장르별 세그먼트
-- 테이블: prod_ds.watch_v1_ua_precook_newbee (UAP 베이스)
--         LEFT JOIN prod_de_neat.content_meta_v2 (장르 매핑)
-- 정의: UAP = 유료 구독자 중 view_rank=1(첫 시청) 콘텐츠 기준
--        해당 콘텐츠의 장르별로 구독기여 사용자를 세그먼트
-- NOTE: is_tving_original은 watch_mart에 존재.
--       ua_precook_newbee에서는 content_meta JOIN으로 장르 확인.
--       오리지널은 watch_mart의 is_tving_original 또는 content_meta의
--       속성을 참조해야 하므로, 별도 서브쿼리로 처리.
-- ============================================================

-- 장르별 UAP (드라마, 예능)
WITH uap_by_genre AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        CASE
            WHEN c.main_genre_name = '드라마' THEN 'drama'
            WHEN c.main_genre_name IN ('예능', '연예/오락', '버라이어티') THEN 'variety'
            ELSE 'other'
        END AS genre_group,
        a.user_no
    FROM prod_ds.watch_v1_ua_precook_newbee a
    LEFT JOIN prod_de_neat.content_meta_v2 c
        ON a.media_code = c.media_code
    WHERE a.kst_time >= '2025-01-06'
      AND a.kst_time <= '2026-02-22'
      AND a.is_paid = true
      AND a.view_rank = 1
),

weekly_uap_genre AS (
    SELECT
        week_start,
        COUNT(DISTINCT CASE WHEN genre_group = 'drama'   THEN user_no END) AS con_UAP_drama,
        COUNT(DISTINCT CASE WHEN genre_group = 'variety'  THEN user_no END) AS con_UAP_variety
    FROM uap_by_genre
    GROUP BY week_start
),

-- 오리지널 UAP: watch_mart의 is_tving_original 기반
-- ua_precook과 watch_mart를 user_no + kst_time으로 매칭
-- 간소화 접근: watch_mart에서 오리지널 시청 사용자 중 구독자 카운트
uap_original AS (
    SELECT
        DATE_TRUNC('week', CAST(a.kst_time AS DATE)) AS week_start,
        COUNT(DISTINCT a.user_no) AS con_UAP_original
    FROM prod_ds.watch_v1_ua_precook_newbee a
    INNER JOIN prod_ds.watch_mart_v1_precook_02 w
        ON a.media_code = w.media_code
       AND a.kst_time = w.kst_time
       AND a.user_no = w.user_no
    WHERE a.kst_time >= '2025-01-06'
      AND a.kst_time <= '2026-02-22'
      AND a.is_paid = true
      AND a.view_rank = 1
      AND w.is_tving_original = true
    GROUP BY DATE_TRUNC('week', CAST(a.kst_time AS DATE))
)

SELECT
    g.week_start,
    DATE_ADD('day', 6, g.week_start) AS week_end,
    g.con_UAP_drama,
    g.con_UAP_variety,
    COALESCE(o.con_UAP_original, 0) AS con_UAP_original
FROM weekly_uap_genre g
LEFT JOIN uap_original o ON g.week_start = o.week_start
ORDER BY g.week_start
