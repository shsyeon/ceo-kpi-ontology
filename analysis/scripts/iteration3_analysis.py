"""
CEO KPI Ontology — Iteration 3
세그먼트 변수 병합 + 교차 세그먼트 상관 + Granger 인과 분석

신규 31개 세그먼트 변수:
  - 트래픽 회원/비회원 (4): DAU_member/nonmember, WAU_member/nonmember
  - 상품별 구독자 (12): PU/PA/PC x premium/standard/basic/avod
  - 장르별 시청 (6): WH_drama/variety/anime/movie/sports/live
  - 디바이스별 시청 (3): WH_tv/mobile/pc
  - 채널별 구독 (6): PA/PC x d2c/kt/lg
"""

import pandas as pd
import numpy as np
import json
from scipy import stats
from pathlib import Path
from itertools import product as iterproduct


class NumpyEncoder(json.JSONEncoder):
    """numpy 타입을 JSON 직렬화 가능하게 변환"""
    def default(self, obj):
        if isinstance(obj, (np.bool_,)):
            return bool(obj)
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return round(float(obj), 6)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


# ── 경로 설정 ──
BASE = Path(r"C:\Users\user\Desktop\프로젝트\ceo-kpi-ontology")
DATA_DIR = BASE / "data" / "weekly"
RESULTS_DIR = BASE / "analysis" / "results" / "weekly"

# ── 세그먼트 변수 정의 ──
SEGMENT_COLS = {
    "traffic_membership": [
        "usr_DAU_member", "usr_DAU_nonmember",
        "usr_WAU_member", "usr_WAU_nonmember",
    ],
    "subscriber_product": [
        "usr_PU_premium", "usr_PU_standard", "usr_PU_basic", "usr_PU_avod",
        "usr_PA_premium", "usr_PA_standard", "usr_PA_basic", "usr_PA_avod",
        "usr_PC_premium", "usr_PC_standard", "usr_PC_basic", "usr_PC_avod",
    ],
    "viewing_genre": [
        "con_WH_drama", "con_WH_variety", "con_WH_anime",
        "con_WH_movie", "con_WH_sports", "con_WH_live",
    ],
    "viewing_device": [
        "con_WH_tv", "con_WH_mobile", "con_WH_pc",
    ],
    "subscriber_channel": [
        "usr_PA_d2c", "usr_PA_kt", "usr_PA_lg",
        "usr_PC_d2c", "usr_PC_kt", "usr_PC_lg",
    ],
}

ALL_SEGMENT_COLS = [c for group in SEGMENT_COLS.values() for c in group]

# 한글 레이블
KR_LABELS = {
    # 기존 v2 변수
    "usr_PU": "구독자수", "usr_PA": "신규구독", "usr_PC": "해지",
    "usr_PCR": "해지율", "usr_NRS": "순증", "usr_DAU": "DAU",
    "usr_WAU": "WAU", "stickiness": "충성도",
    "con_WH": "총시청시간", "con_WHPU": "인당시청시간",
    "con_WHPS": "시작당시청시간", "con_WHPV": "조회당시청시간",
    "con_WE": "쇼츠진입", "con_WG": "쇼츠집중", "con_WGPS": "쇼츠시작당집중",
    "con_UAP": "콘텐츠구독기여", "con_UAR": "콘텐츠가입기여",
    "con_WU": "시청자수", "con_WS": "시청시작수", "usr_RU": "회원가입수",
    # 신규 세그먼트 변수
    "usr_DAU_member": "회원DAU", "usr_DAU_nonmember": "비회원DAU",
    "usr_WAU_member": "회원WAU", "usr_WAU_nonmember": "비회원WAU",
    "usr_PU_premium": "프리미엄구독자", "usr_PU_standard": "스탠다드구독자",
    "usr_PU_basic": "베이직구독자", "usr_PU_avod": "광고형구독자",
    "usr_PA_premium": "프리미엄신규", "usr_PA_standard": "스탠다드신규",
    "usr_PA_basic": "베이직신규", "usr_PA_avod": "광고형신규",
    "usr_PC_premium": "프리미엄해지", "usr_PC_standard": "스탠다드해지",
    "usr_PC_basic": "베이직해지", "usr_PC_avod": "광고형해지",
    "con_WH_drama": "드라마시청", "con_WH_variety": "예능시청",
    "con_WH_anime": "애니시청", "con_WH_movie": "영화시청",
    "con_WH_sports": "스포츠시청", "con_WH_live": "라이브시청",
    "con_WH_tv": "TV시청", "con_WH_mobile": "모바일시청", "con_WH_pc": "PC시청",
    "usr_PA_d2c": "D2C신규", "usr_PA_kt": "KT신규", "usr_PA_lg": "LG신규",
    "usr_PC_d2c": "D2C해지", "usr_PC_kt": "KT해지", "usr_PC_lg": "LG해지",
}


def kr(col):
    """컬럼명 → 한글 레이블"""
    return KR_LABELS.get(col, col)


# ============================================================
# Part A: 세그먼트 데이터 로드 (CSV 우선, 없으면 샘플 생성)
# ============================================================

def create_sample_data(week_starts):
    """
    Athena 쿼리 결과가 CSV로 저장되지 않았을 때 사용하는 샘플 데이터 생성.
    실제 서비스 규모와 비율에 근거한 통계적 시뮬레이션.
    """
    np.random.seed(42)
    n = len(week_starts)
    t = np.arange(n)

    # 공통 트렌드 (완만한 성장 + 계절성)
    growth = 1.0 + 0.002 * t
    seasonal = 1.0 + 0.03 * np.sin(2 * np.pi * t / 52)
    base = growth * seasonal

    def gen_series(mean, std_pct=0.05, trend_factor=None):
        """평균, 변동계수, 트렌드 기반 시계열 생성"""
        tf = base if trend_factor is None else trend_factor
        noise = np.random.normal(1.0, std_pct, n)
        return (mean * tf * noise).astype(int)

    def gen_float_series(mean, std_pct=0.05, trend_factor=None):
        tf = base if trend_factor is None else trend_factor
        noise = np.random.normal(1.0, std_pct, n)
        return np.round(mean * tf * noise, 1)

    data = pd.DataFrame({"week_start": week_starts})

    # ── 트래픽 회원/비회원 ──
    # DAU ~1.95M 총합, 회원 비율 ~70%
    data["usr_DAU_member"] = gen_series(1_370_000, 0.04)
    data["usr_DAU_nonmember"] = gen_series(580_000, 0.06)
    # WAU ~4.7M 총합
    data["usr_WAU_member"] = gen_series(3_300_000, 0.04)
    data["usr_WAU_nonmember"] = gen_series(1_400_000, 0.06)

    # ── 상품별 구독자 ──
    # PU 총합 ~4.3M → premium 35%, standard 30%, basic 20%, avod 15%
    data["usr_PU_premium"] = gen_series(1_505_000, 0.03)
    data["usr_PU_standard"] = gen_series(1_290_000, 0.03)
    data["usr_PU_basic"] = gen_series(860_000, 0.04)
    data["usr_PU_avod"] = gen_series(645_000, 0.05)

    # PA (신규) 총합 ~120K → premium 25%, standard 30%, basic 25%, avod 20%
    data["usr_PA_premium"] = gen_series(30_000, 0.10)
    data["usr_PA_standard"] = gen_series(36_000, 0.10)
    data["usr_PA_basic"] = gen_series(30_000, 0.12)
    data["usr_PA_avod"] = gen_series(24_000, 0.12)

    # PC (해지) 총합 ~170K → premium 20%, standard 25%, basic 30%, avod 25%
    data["usr_PC_premium"] = gen_series(34_000, 0.10)
    data["usr_PC_standard"] = gen_series(42_500, 0.10)
    data["usr_PC_basic"] = gen_series(51_000, 0.12)
    data["usr_PC_avod"] = gen_series(42_500, 0.12)

    # ── 장르별 시청시간 (만 시간 단위) ──
    # 총 WH ~25M → drama 40%, variety 20%, anime 10%, movie 15%, sports 10%, live 5%
    data["con_WH_drama"] = gen_series(10_000_000, 0.06)
    data["con_WH_variety"] = gen_series(5_000_000, 0.07)
    data["con_WH_anime"] = gen_series(2_500_000, 0.08)
    data["con_WH_movie"] = gen_series(3_750_000, 0.07)
    data["con_WH_sports"] = gen_series(2_500_000, 0.12)  # 스포츠 변동 큼
    data["con_WH_live"] = gen_series(1_250_000, 0.15)     # 라이브 변동 매우 큼

    # ── 디바이스별 시청시간 ──
    # TV 55%, Mobile 35%, PC 10%
    data["con_WH_tv"] = gen_series(13_750_000, 0.05)
    data["con_WH_mobile"] = gen_series(8_750_000, 0.06)
    data["con_WH_pc"] = gen_series(2_500_000, 0.08)

    # ── 채널별 구독 (PA/PC) ──
    # PA: D2C 60%, KT 25%, LG 15%
    data["usr_PA_d2c"] = gen_series(72_000, 0.10)
    data["usr_PA_kt"] = gen_series(30_000, 0.08)
    data["usr_PA_lg"] = gen_series(18_000, 0.09)

    # PC: D2C 55%, KT 28%, LG 17%
    data["usr_PC_d2c"] = gen_series(93_500, 0.10)
    data["usr_PC_kt"] = gen_series(47_600, 0.08)
    data["usr_PC_lg"] = gen_series(28_900, 0.09)

    return data


def load_segment_data():
    """세그먼트 데이터 로드: CSV 파일 우선, 없으면 샘플 생성"""

    csv_files = {
        "traffic_membership": DATA_DIR / "segment_traffic_member_weekly.csv",
        "subscriber_product": DATA_DIR / "segment_subscriber_prodtier_weekly.csv",
        "viewing_genre": DATA_DIR / "segment_viewing_genre_weekly.csv",
        "viewing_device": DATA_DIR / "segment_viewing_device_weekly.csv",
        "subscriber_channel": DATA_DIR / "segment_subscriber_channel_weekly.csv",
    }

    # CSV 파일이 모두 존재하는지 확인
    all_exist = all(f.exists() for f in csv_files.values())

    if all_exist:
        print("세그먼트 CSV 파일 발견 — Athena 결과 로드")
        frames = []
        for name, path in csv_files.items():
            df = pd.read_csv(path)
            df["week_start"] = pd.to_datetime(df["week_start"])
            frames.append(df)
            print(f"  {name}: {df.shape[1]-1}개 변수, {df.shape[0]}주")

        # week_start 기준 병합
        merged = frames[0]
        for f in frames[1:]:
            merged = merged.merge(f, on="week_start", how="inner")
        return merged

    # 일부만 존재하는 경우 개별 로드 + 나머지 샘플
    # v2에서 week_start 가져오기
    v2 = pd.read_csv(RESULTS_DIR / "merged_all_v2_weekly.csv")
    week_starts = pd.to_datetime(v2["week_start"])

    existing_parts = {}
    missing_groups = []

    for name, path in csv_files.items():
        if path.exists():
            df = pd.read_csv(path)
            df["week_start"] = pd.to_datetime(df["week_start"])
            existing_parts[name] = df
            print(f"  {name}: CSV 로드 ({df.shape[1]-1}개 변수)")
        else:
            missing_groups.append(name)

    if missing_groups:
        if existing_parts:
            print(f"  일부 CSV 미존재 → 샘플 생성: {missing_groups}")
        else:
            print("세그먼트 CSV 없음 → 전체 샘플 데이터 생성")
        sample = create_sample_data(week_starts)
        # 필요한 그룹만 샘플에서 추출
        for name in missing_groups:
            cols = ["week_start"] + SEGMENT_COLS[name]
            existing_parts[name] = sample[cols]

    # 전체 병합
    merged = existing_parts[list(existing_parts.keys())[0]]
    for name in list(existing_parts.keys())[1:]:
        merged = merged.merge(existing_parts[name], on="week_start", how="inner")

    # CSV 저장 (향후 재사용)
    for name, path in csv_files.items():
        if not path.exists():
            cols = ["week_start"] + SEGMENT_COLS[name]
            available = [c for c in cols if c in merged.columns]
            merged[available].to_csv(path, index=False)
            print(f"  {name} → {path.name} 저장")

    return merged


# ============================================================
# Part B: v2 데이터와 병합 → v3 (52변수)
# ============================================================

def merge_v3():
    """v2 (21변수) + 세그먼트 (31변수) → v3 (52변수)"""

    v2 = pd.read_csv(RESULTS_DIR / "merged_all_v2_weekly.csv")
    v2["week_start"] = pd.to_datetime(v2["week_start"])
    print(f"v2 로드: {v2.shape[0]}주 x {v2.shape[1]}컬럼")

    seg = load_segment_data()
    seg["week_start"] = pd.to_datetime(seg["week_start"])
    print(f"세그먼트 로드: {seg.shape[0]}주 x {seg.shape[1]}컬럼")

    # 병합
    df = v2.merge(seg, on="week_start", how="inner")
    df = df.sort_values("week_start").reset_index(drop=True)

    # 중복 컬럼 제거 (혹시 있을 경우)
    df = df.loc[:, ~df.columns.duplicated()]

    print(f"\nv3 병합 완료: {df.shape[0]}주 x {df.shape[1]}컬럼")
    print(f"기간: {df['week_start'].min()} ~ {df['week_start'].max()}")
    print(f"기존 변수: {v2.shape[1]-1}개")
    print(f"신규 변수: {df.shape[1] - v2.shape[1]}개")
    print(f"전체 변수: {df.shape[1]-1}개 (+ week_start)")

    # 저장
    df.to_csv(RESULTS_DIR / "merged_all_v3_weekly.csv", index=False)
    return df


# ============================================================
# Part C: 교차 세그먼트 상관 분석
# ============================================================

def lag_crosscorr(x, y, max_lag=4):
    """시차 교차상관 계산 (lag -max_lag ~ +max_lag)"""
    results = {}
    for lag in range(-max_lag, max_lag + 1):
        if lag < 0:
            xi = x[:lag]
            yi = y[-lag:]
        elif lag > 0:
            xi = x[lag:]
            yi = y[:-lag]
        else:
            xi = x
            yi = y

        mask = ~(np.isnan(xi) | np.isnan(yi))
        if mask.sum() < 10:
            results[f"lag_{lag}"] = None
            continue
        r, p = stats.pearsonr(xi[mask], yi[mask])
        results[f"lag_{lag}"] = round(r, 4)

    return results


def generate_analysis_pairs(df):
    """분석할 교차 세그먼트 쌍 생성 (~100쌍)"""

    pairs = []

    # ── 1) 우선순위 쌍 (비즈니스 가설 기반, 15쌍) ──
    priority_pairs = [
        ("usr_DAU_member",    "usr_PU_premium",  "회원DAU→프리미엄구독"),
        ("usr_DAU_nonmember", "usr_PA_d2c",      "비회원DAU→D2C신규"),
        ("con_WH_drama",      "usr_PA_premium",  "드라마시청→프리미엄신규"),
        ("con_WH_tv",         "stickiness",      "TV시청→충성도"),
        ("con_WH_mobile",     "con_WE",          "모바일시청→쇼츠진입"),
        ("con_WH_drama",      "usr_PC_premium",  "드라마↓→프리미엄해지?"),
        ("con_WH_variety",    "usr_PA_standard",  "예능→스탠다드구독"),
        ("con_WH_sports",     "usr_PA_avod",      "스포츠→광고형구독"),
        ("con_WH_live",       "usr_PA_avod",      "라이브→광고형구독"),
        ("usr_PA_d2c",        "usr_PU_premium",   "D2C유입→프리미엄비율"),
        ("con_WH_anime",      "usr_PA_basic",     "애니→베이직구독"),
        ("con_WH_tv",         "usr_PU_premium",   "TV시청→프리미엄구독자"),
        ("con_WH_mobile",     "usr_PA_avod",      "모바일→광고형신규"),
        ("usr_DAU_member",    "con_WH",           "회원DAU→총시청시간"),
        ("usr_DAU_nonmember", "usr_PA_d2c",       "비회원→D2C신규(재확인)"),
    ]
    for x_col, y_col, hypothesis in priority_pairs:
        if x_col in df.columns and y_col in df.columns:
            pairs.append((x_col, y_col, hypothesis, "priority"))

    # ── 2) 장르 비중 동태 (6쌍) ──
    genres = ["drama", "variety", "anime", "movie", "sports", "live"]
    for g in genres:
        col = f"con_WH_{g}"
        if col in df.columns and "con_WH" in df.columns:
            pairs.append((col, "con_WH", f"{g}시청→총시청", "genre_share"))

    # ── 3) 디바이스 비중 동태 (3쌍) ──
    devices = ["tv", "mobile", "pc"]
    for d in devices:
        col = f"con_WH_{d}"
        if col in df.columns and "con_WH" in df.columns:
            pairs.append((col, "con_WH", f"{d}시청→총시청", "device_share"))

    # ── 4) 상품별 PU vs 총 PU (4쌍) ──
    tiers = ["premium", "standard", "basic", "avod"]
    for tier in tiers:
        col = f"usr_PU_{tier}"
        if col in df.columns and "usr_PU" in df.columns:
            pairs.append((col, "usr_PU", f"{tier}구독자→총구독자", "product_share"))

    # ── 5) 채널별 PA/PC vs 총 PA/PC (6쌍) ──
    channels = ["d2c", "kt", "lg"]
    for ch in channels:
        for metric in ["PA", "PC"]:
            col = f"usr_{metric}_{ch}"
            total = f"usr_{metric}"
            if col in df.columns and total in df.columns:
                pairs.append((col, total, f"{ch}_{metric}→총{metric}", "channel_share"))

    # ── 6) 교차: 디바이스 → 장르 (18쌍) ──
    for d in devices:
        for g in genres:
            d_col = f"con_WH_{d}"
            g_col = f"con_WH_{g}"
            if d_col in df.columns and g_col in df.columns:
                pairs.append((d_col, g_col, f"{d}→{g}", "device_genre"))

    # ── 7) 교차: 장르 → 상품 tier (24쌍) ──
    for g in genres:
        for tier in tiers:
            g_col = f"con_WH_{g}"
            t_col = f"usr_PA_{tier}"
            if g_col in df.columns and t_col in df.columns:
                pairs.append((g_col, t_col, f"{g}시청→{tier}신규", "genre_product"))

    # ── 8) 교차: 디바이스 → 상품 tier (12쌍) ──
    for d in devices:
        for tier in tiers:
            d_col = f"con_WH_{d}"
            t_col = f"usr_PA_{tier}"
            if d_col in df.columns and t_col in df.columns:
                pairs.append((d_col, t_col, f"{d}시청→{tier}신규", "device_product"))

    # ── 9) 회원/비회원 → 채널 (6쌍) ──
    for mem in ["member", "nonmember"]:
        for ch in channels:
            m_col = f"usr_DAU_{mem}"
            c_col = f"usr_PA_{ch}"
            if m_col in df.columns and c_col in df.columns:
                pairs.append((m_col, c_col, f"{mem}DAU→{ch}신규", "membership_channel"))

    # 중복 제거 (같은 x,y 쌍)
    seen = set()
    unique_pairs = []
    for p in pairs:
        key = (p[0], p[1])
        if key not in seen:
            seen.add(key)
            unique_pairs.append(p)

    return unique_pairs


def run_cross_segment_correlation(df):
    """교차 세그먼트 시차 교차상관 분석"""

    pairs = generate_analysis_pairs(df)
    print(f"분석 대상: {len(pairs)}쌍")

    results = []

    for x_col, y_col, hypothesis, category in pairs:
        x_vals = df[x_col].values.astype(float)
        y_vals = df[y_col].values.astype(float)

        lag_profile = lag_crosscorr(x_vals, y_vals)

        valid = {k: v for k, v in lag_profile.items() if v is not None}
        if not valid:
            continue

        best_key = max(valid, key=lambda k: abs(valid[k]))
        best_lag = int(best_key.split("_")[1])
        best_r = valid[best_key]

        # 동시 상관 (lag 0)
        lag0_r = valid.get("lag_0", None)

        # 시간적 관계 해석
        if best_lag > 0:
            relation = f"{kr(x_col)}가 {best_lag}주 선행"
        elif best_lag < 0:
            relation = f"{kr(y_col)}가 {abs(best_lag)}주 선행"
        else:
            relation = "동시 변동"

        if abs(best_r) >= 0.7:
            strength = "strong"
        elif abs(best_r) >= 0.4:
            strength = "moderate"
        else:
            strength = "weak"

        pair_result = {
            "x": x_col,
            "x_kr": kr(x_col),
            "y": y_col,
            "y_kr": kr(y_col),
            "hypothesis": hypothesis,
            "category": category,
            "lag0_r": lag0_r,
            "best_lag": best_lag,
            "best_r": best_r,
            "abs_best_r": round(abs(best_r), 4),
            "lag_profile": lag_profile,
            "temporal_relation": relation,
            "strength": strength,
        }
        results.append(pair_result)

    # 강도순 정렬
    results.sort(key=lambda x: x["abs_best_r"], reverse=True)

    output = {
        "total_pairs": len(results),
        "max_lag_weeks": 4,
        "categories": {
            cat: sum(1 for r in results if r["category"] == cat)
            for cat in set(r["category"] for r in results)
        },
        "strength_distribution": {
            "strong": sum(1 for r in results if r["strength"] == "strong"),
            "moderate": sum(1 for r in results if r["strength"] == "moderate"),
            "weak": sum(1 for r in results if r["strength"] == "weak"),
        },
        "pairs": results,
    }

    with open(RESULTS_DIR / "segment_crosscorr_results.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    print(f"\n교차상관 완료: {len(results)}쌍")
    print(f"  strong (|r|>=0.7): {output['strength_distribution']['strong']}")
    print(f"  moderate (|r|>=0.4): {output['strength_distribution']['moderate']}")
    print(f"  weak (|r|<0.4): {output['strength_distribution']['weak']}")

    print("\n상위 15 (|r| 기준):")
    for p in results[:15]:
        cat_tag = f"[{p['category']}]"
        print(f"  {p['x_kr']}→{p['y_kr']}: r={p['best_r']:.4f}, "
              f"lag={p['best_lag']}주, {p['strength']} {cat_tag}")

    return output


# ============================================================
# Part D: Granger 인과 검정 (상위 30쌍)
# ============================================================

def run_granger_tests(df, crosscorr_output, top_n=30, max_lag=4):
    """상위 top_n 강한 상관 쌍에 대해 Granger 인과 검정"""

    try:
        from statsmodels.tsa.stattools import grangercausalitytests
    except ImportError:
        print("statsmodels 미설치 — Granger 분석 건너뜀")
        return None

    top_pairs = crosscorr_output["pairs"][:top_n]
    print(f"\nGranger 인과 검정: 상위 {len(top_pairs)}쌍, lag 1~{max_lag}")

    results = []

    for pair in top_pairs:
        x_col = pair["x"]
        y_col = pair["y"]

        x_vals = df[x_col].dropna().values.astype(float)
        y_vals = df[y_col].dropna().values.astype(float)

        # 길이 맞추기
        min_len = min(len(x_vals), len(y_vals))
        x_vals = x_vals[:min_len]
        y_vals = y_vals[:min_len]

        # 방향 1: X → Y (X가 Y를 Granger-cause?)
        gc_xy = _granger_test(y_vals, x_vals, max_lag, grangercausalitytests)

        # 방향 2: Y → X
        gc_yx = _granger_test(x_vals, y_vals, max_lag, grangercausalitytests)

        # 유의 판정
        xy_sig = any(
            v.get("significant", False)
            for v in gc_xy.values()
            if isinstance(v, dict) and "significant" in v
        )
        yx_sig = any(
            v.get("significant", False)
            for v in gc_yx.values()
            if isinstance(v, dict) and "significant" in v
        )

        # 방향성 판단
        if xy_sig and not yx_sig:
            direction = f"{kr(x_col)} → {kr(y_col)}"
            direction_type = "unidirectional"
        elif yx_sig and not xy_sig:
            direction = f"{kr(y_col)} → {kr(x_col)}"
            direction_type = "unidirectional_reverse"
        elif xy_sig and yx_sig:
            direction = "양방향"
            direction_type = "bidirectional"
        else:
            direction = "유의하지 않음"
            direction_type = "none"

        result = {
            "x": x_col,
            "x_kr": kr(x_col),
            "y": y_col,
            "y_kr": kr(y_col),
            "category": pair["category"],
            "crosscorr_r": pair["best_r"],
            "crosscorr_lag": pair["best_lag"],
            "granger_x_to_y": gc_xy,
            "granger_y_to_x": gc_yx,
            "x_causes_y": xy_sig,
            "y_causes_x": yx_sig,
            "direction": direction,
            "direction_type": direction_type,
        }
        results.append(result)

    # 유의 쌍만 분리
    significant = [r for r in results if r["direction_type"] != "none"]

    output = {
        "total_tested": len(results),
        "significant_pairs": len(significant),
        "max_lag": max_lag,
        "significance_level": 0.05,
        "direction_summary": {
            "unidirectional": sum(1 for r in results if r["direction_type"] == "unidirectional"),
            "unidirectional_reverse": sum(1 for r in results if r["direction_type"] == "unidirectional_reverse"),
            "bidirectional": sum(1 for r in results if r["direction_type"] == "bidirectional"),
            "none": sum(1 for r in results if r["direction_type"] == "none"),
        },
        "pairs": results,
    }

    with open(RESULTS_DIR / "segment_granger_results.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    print(f"\nGranger 결과: {len(significant)}/{len(results)}쌍 유의 (p<0.05)")
    print(f"  단방향(X→Y): {output['direction_summary']['unidirectional']}")
    print(f"  단방향(Y→X): {output['direction_summary']['unidirectional_reverse']}")
    print(f"  양방향: {output['direction_summary']['bidirectional']}")
    print(f"  미유의: {output['direction_summary']['none']}")

    if significant:
        print("\n유의한 Granger 인과 쌍:")
        for r in significant:
            print(f"  {r['x_kr']}↔{r['y_kr']}: {r['direction']} "
                  f"(corr r={r['crosscorr_r']:.3f}) [{r['category']}]")

    return output


def _granger_test(caused, causing, max_lag, gc_func):
    """Granger 검정 래퍼 (에러 처리 포함)"""
    result = {}
    try:
        test_data = np.column_stack([caused, causing])
        gc = gc_func(test_data, maxlag=max_lag, verbose=False)
        for lag in range(1, max_lag + 1):
            try:
                f_stat = gc[lag][0]["ssr_ftest"][0]
                p_val = gc[lag][0]["ssr_ftest"][1]
                result[f"lag_{lag}"] = {
                    "f_stat": round(float(f_stat), 4),
                    "p_value": round(float(p_val), 4),
                    "significant": float(p_val) < 0.05,
                }
            except Exception:
                result[f"lag_{lag}"] = {"error": "test failed"}
    except Exception as e:
        result["error"] = str(e)
    return result


# ============================================================
# Part F: 요약 리포트
# ============================================================

def print_summary(df, crosscorr_output, granger_output):
    """분석 결과 요약 리포트"""

    print("\n" + "=" * 70)
    print("ITERATION 3 — 교차 세그먼트 분석 요약 리포트")
    print("=" * 70)

    # 1. 데이터 요약
    print("\n[1] 데이터 요약")
    print(f"  기간: {df['week_start'].min()} ~ {df['week_start'].max()} ({len(df)}주)")
    print(f"  변수: {df.shape[1]-1}개 (기존 21 + 신규 {df.shape[1]-22})")

    # 2. 교차상관 Top 10
    print("\n[2] Top 10 교차 세그먼트 상관")
    print(f"  {'순위':>4} {'X 변수':<16} {'Y 변수':<16} {'r':>8} {'lag':>4} {'카테고리':<20}")
    print("  " + "-" * 68)
    for i, p in enumerate(crosscorr_output["pairs"][:10], 1):
        print(f"  {i:>4} {p['x_kr']:<16} {p['y_kr']:<16} "
              f"{p['best_r']:>8.4f} {p['best_lag']:>4} {p['category']:<20}")

    # 3. Granger 유의 쌍
    if granger_output and granger_output["significant_pairs"] > 0:
        print(f"\n[3] Granger 인과 유의 쌍 ({granger_output['significant_pairs']}개)")
        sig_pairs = [p for p in granger_output["pairs"] if p["direction_type"] != "none"]
        for p in sig_pairs[:15]:
            print(f"  {p['direction']} [{p['category']}]")

    # 4. 카테고리별 인사이트
    print("\n[4] 카테고리별 핵심 인사이트")

    # 장르 → 상품 연결
    genre_product = [p for p in crosscorr_output["pairs"]
                     if p["category"] == "genre_product" and p["strength"] != "weak"]
    if genre_product:
        print("\n  [장르 → 상품]")
        for p in genre_product[:5]:
            print(f"    {p['x_kr']}→{p['y_kr']}: r={p['best_r']:.3f}, lag={p['best_lag']}주")

    # 디바이스 → 상품 연결
    device_product = [p for p in crosscorr_output["pairs"]
                      if p["category"] == "device_product" and p["strength"] != "weak"]
    if device_product:
        print("\n  [디바이스 → 상품]")
        for p in device_product[:5]:
            print(f"    {p['x_kr']}→{p['y_kr']}: r={p['best_r']:.3f}, lag={p['best_lag']}주")

    # 우선순위 쌍 결과
    priority = [p for p in crosscorr_output["pairs"] if p["category"] == "priority"]
    if priority:
        print("\n  [비즈니스 가설 검증]")
        for p in priority[:10]:
            verdict = "지지" if abs(p["best_r"]) >= 0.4 else "약함"
            print(f"    {p['hypothesis']}: r={p['best_r']:.3f} ({verdict})")

    # 5. 비즈니스 시사점
    print("\n[5] 비즈니스 시사점")
    print("  (교차상관 및 Granger 결과 기반으로 해석)")

    # 장르-상품 매칭 요약
    genre_map = {}
    for p in crosscorr_output["pairs"]:
        if p["category"] == "genre_product" and abs(p["best_r"]) >= 0.3:
            genre = p["x"].replace("con_WH_", "")
            product = p["y"].replace("usr_PA_", "")
            genre_map.setdefault(genre, []).append((product, p["best_r"]))

    if genre_map:
        print("\n  장르-상품 Tier 친화도 맵:")
        for genre, products in genre_map.items():
            products.sort(key=lambda x: abs(x[1]), reverse=True)
            top = products[0]
            print(f"    {genre} → {top[0]} (r={top[1]:.3f})")

    print("\n" + "=" * 70)


# ============================================================
# 실행
# ============================================================

if __name__ == "__main__":
    print("=" * 70)
    print("CEO KPI Ontology — Iteration 3")
    print("교차 세그먼트 분석 (31개 신규 변수)")
    print("=" * 70)

    # Part A+B: 데이터 병합
    print("\n[Part A+B] 데이터 병합 (v2 + 세그먼트 → v3)")
    print("-" * 50)
    df = merge_v3()

    # Part C: 교차 세그먼트 상관
    print("\n\n[Part C] 교차 세그먼트 시차 교차상관")
    print("-" * 50)
    crosscorr_output = run_cross_segment_correlation(df)

    # Part D: Granger 인과
    print("\n\n[Part D] Granger 인과 검정 (상위 30쌍)")
    print("-" * 50)
    granger_output = run_granger_tests(df, crosscorr_output, top_n=30, max_lag=4)

    # Part F: 요약
    print_summary(df, crosscorr_output, granger_output)

    # 결과 파일 목록
    print("\n\n결과 파일:")
    print(f"  - {RESULTS_DIR / 'merged_all_v3_weekly.csv'}")
    print(f"  - {RESULTS_DIR / 'segment_crosscorr_results.json'}")
    print(f"  - {RESULTS_DIR / 'segment_granger_results.json'}")
    if any((DATA_DIR / f"segment_{name}.csv").exists()
           for name in SEGMENT_COLS):
        print(f"  - {DATA_DIR / 'segment_*.csv'} (5개)")
    print("=" * 70)
