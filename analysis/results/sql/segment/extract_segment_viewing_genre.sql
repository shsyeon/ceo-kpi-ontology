-- Query Group: viewing_genre
-- Description: 시청 장르별 세그먼트 (WH x 드라마/예능/애니/영화/라이브)
-- Metrics: con_WH_drama, con_WH_variety, con_WH_anime, con_WH_movie, con_WH_live
-- Period: 2025-01-06 ~ 2026-02-22 (57 weeks)
-- Output: data/weekly/segment_viewing_genre_weekly.csv


-- ============================================================
-- segment_viewing_genre: 장르별 시청시간 (시간 단위)
-- 테이블: prod_ds.watch_mart_v1_precook_02
--         LEFT JOIN prod_de_neat.content_meta_v2 (genre mapping)
-- 장르 매핑:
--   드라마: main_genre_name = '드라마'
--   예능: main_genre_name IN ('예능', '연예/오락')
--   애니: main_genre_name IN ('애니메이션', '애니')
--   영화: main_genre_name = '영화'
--   라이브: watch_mart의 media_type_watch = 'CHANNEL' 또는 watch_type 기반
-- NOTE: 라이브는 content_meta JOIN 불필요, watch_mart 자체 컬럼 사용
-- ============================================================

WITH genre_watch AS (
    SELECT
        DATE_TRUNC('week', CAST(w.kst_time AS DATE)) AS week_start,
        -- 장르 분류 (content_meta 기반)
        CASE
            WHEN c.main_genre_name = '드라마' THEN 'drama'
            WHEN c.main_genre_name IN ('예능', '연예/오락', '버라이어티') THEN 'variety'
            WHEN c.main_genre_name IN ('애니메이션', '애니') THEN 'anime'
            WHEN c.main_genre_name = '영화' THEN 'movie'
            ELSE 'other'
        END AS genre_group,
        w.con_wh_m01_sc
    FROM prod_ds.watch_mart_v1_precook_02 w
    LEFT JOIN prod_de_neat.content_meta_v2 c
        ON w.media_code = c.media_code
    WHERE w.kst_time >= '2025-01-06'
      AND w.kst_time <= '2026-02-22'
),

-- 라이브 시청시간 (별도 추출: media_type_watch 또는 poc_category 기반)
-- watch_mart에서 라이브 채널 식별 가능한 컬럼 사용
live_watch AS (
    SELECT
        DATE_TRUNC('week', CAST(kst_time AS DATE)) AS week_start,
        SUM(con_wh_m01_sc) / 3600.0 AS con_WH_live
    FROM prod_ds.watch_mart_v1_precook_02
    WHERE kst_time >= '2025-01-06'
      AND kst_time <= '2026-02-22'
      -- 라이브 채널 식별: poc_category가 채널이거나 media_type 기반
      -- NOTE: 실제 컬럼명은 탐색 후 확인 필요. 아래는 가능한 조건들:
      -- 방법1: media_type_watch = 'CHANNEL'
      -- 방법2: watch_type = 'LIVE'
      -- 방법3: poc_category LIKE '%LIVE%'
      -- 현재는 media_type_watch 사용 (가장 일반적)
      AND (
          media_type_watch = 'CHANNEL'
          OR watch_type = 'LIVE'
      )
    GROUP BY DATE_TRUNC('week', CAST(kst_time AS DATE))
),

-- 장르별 집계 (PIVOT)
weekly_genre AS (
    SELECT
        week_start,
        SUM(CASE WHEN genre_group = 'drama'   THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_drama,
        SUM(CASE WHEN genre_group = 'variety'  THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_variety,
        SUM(CASE WHEN genre_group = 'anime'    THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_anime,
        SUM(CASE WHEN genre_group = 'movie'    THEN con_wh_m01_sc ELSE 0 END) / 3600.0 AS con_WH_movie
    FROM genre_watch
    GROUP BY week_start
)

SELECT
    g.week_start,
    DATE_ADD('day', 6, g.week_start) AS week_end,
    ROUND(g.con_WH_drama, 2)   AS con_WH_drama,
    ROUND(g.con_WH_variety, 2)  AS con_WH_variety,
    ROUND(g.con_WH_anime, 2)   AS con_WH_anime,
    ROUND(g.con_WH_movie, 2)   AS con_WH_movie,
    ROUND(COALESCE(l.con_WH_live, 0), 2) AS con_WH_live
FROM weekly_genre g
LEFT JOIN live_watch l ON g.week_start = l.week_start
ORDER BY g.week_start
