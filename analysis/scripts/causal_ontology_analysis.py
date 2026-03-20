"""
CEO KPI 인과 온톨로지 분석
- 6개 도메인 데이터 병합
- 시차 교차상관 (Lag Cross-Correlation)
- Granger 인과성 검정
"""

import pandas as pd
import numpy as np
import json
import os
from pathlib import Path

# === 경로 설정 ===
BASE = Path(r"C:\Users\user\Desktop\프로젝트\ceo-kpi-ontology\analysis\results\weekly")

# === 한글명 매핑표 ===
KR_MAP = {
    "usr_PU": "구독자수",
    "usr_PA": "신규구독",
    "usr_PC": "해지",
    "usr_PCR": "해지율",
    "usr_NRS": "순증",
    "usr_DAU": "일활성사용자",
    "usr_WAU": "주활성사용자",
    "stickiness": "충성도(DAU/WAU)",
    "con_WH": "총시청시간",
    "con_WHPU": "인당시청시간",
    "con_WHPS": "시작당시청시간",
    "con_WHPV": "조회당시청시간",
    "con_WE": "쇼츠진입수",
    "con_WG": "쇼츠집중수",
    "con_WGPS": "쇼츠시작당집중",
    "con_UAP": "콘텐츠구독기여",
    "con_UAR": "콘텐츠가입기여",
}

# ============================================================
# 1. CSV 저장 (3개 추가 파일)
# ============================================================
print("=" * 60)
print("STEP 1: CSV 저장")
print("=" * 60)

# viewing_derived
viewing_derived_data = """week_start,con_WHPU,con_WHPS,con_WHPV
2025-01-06,547.05,24.93,151.4
2025-01-13,549.8,24.29,151.56
2025-01-20,520.55,24.23,145.23
2025-01-27,567.46,24.95,160.87
2025-02-03,558.88,24.67,154.29
2025-02-10,554.77,24.69,153.2
2025-02-17,564.98,24.54,154.59
2025-02-24,555.7,24.47,151.84
2025-03-03,556.68,24.18,152.81
2025-03-10,583.19,23.26,149.71
2025-03-17,542.52,22.17,146.61
2025-03-24,583.55,19.7,143.69
2025-03-31,541.37,21.53,140.34
2025-04-07,581.01,20.03,143.35
2025-04-14,618.99,20.2,147.91
2025-04-21,594.83,20.04,145.01
2025-04-28,603.8,19.82,147.45
2025-05-05,639.69,20.1,156.84
2025-05-12,589.27,19.3,147.22
2025-05-19,581.85,19.22,141.82
2025-05-26,566.79,19.42,139.52
2025-06-02,584.49,19.65,144.75
2025-06-09,553.26,20.12,139.53
2025-06-16,571.58,20.88,144.0
2025-06-23,539.36,19.75,138.06
2025-06-30,566.51,19.98,141.28
2025-07-07,535.32,21.31,140.46
2025-07-14,529.14,22.89,145.7
2025-07-21,577.19,19.78,142.92
2025-07-28,579.36,19.93,145.39
2025-08-04,590.56,19.09,146.59
2025-08-11,586.06,19.34,147.27
2025-08-18,564.51,17.66,140.88
2025-08-25,559.23,18.23,139.41
2025-09-01,528.61,19.71,138.05
2025-09-08,515.15,19.51,135.34
2025-09-15,529.31,20.33,137.16
2025-09-22,505.73,20.94,134.33
2025-09-29,493.39,20.25,137.2
2025-10-06,572.64,25.26,157.21
2025-10-13,524.08,24.62,139.1
2025-10-20,557.63,24.94,144.54
2025-10-27,541.43,25.59,141.6
2025-11-03,526.49,27.08,145.03
2025-11-10,523.15,27.17,144.54
2025-11-17,515.89,27.29,143.13
2025-11-24,495.47,27.11,140.95
2025-12-01,499.63,27.23,141.62
2025-12-08,468.84,26.39,138.19
2025-12-15,459.91,26.23,137.73
2025-12-22,459.74,26.04,141.16
2025-12-29,482.44,26.25,146.74
2026-01-05,479.02,26.06,143.55
2026-01-12,479.55,25.83,142.79
2026-01-19,479.35,25.7,143.84
2026-01-26,481.12,25.09,143.49
2026-02-02,486.1,25.13,143.96
2026-02-09,466.22,24.75,139.71
2026-02-16,477.44,24.29,148.73"""

# viewing_shorts
viewing_shorts_data = """week_start,con_WE,con_WG,con_WGPS
2025-01-06,69635,327642,27.82
2025-01-13,62508,294986,27.44
2025-01-20,61785,291139,24.8
2025-01-27,85790,348213,23.76
2025-02-03,57326,263787,24.32
2025-02-10,51851,271230,26.39
2025-02-17,40166,235230,27.65
2025-02-24,55437,332394,28.19
2025-03-03,76626,470623,29.98
2025-03-10,65434,375820,29.1
2025-03-17,68279,334392,28.1
2025-03-24,76265,340057,29.52
2025-03-31,61525,315482,30.47
2025-04-07,71537,392987,32.8
2025-04-14,64861,349596,31.62
2025-04-21,101325,657307,36.42
2025-04-28,128055,815905,35.12
2025-05-05,130598,808060,33.6
2025-05-12,104550,640838,32.18
2025-05-19,109683,696814,34.13
2025-05-26,128732,827551,34.9
2025-06-02,147654,961199,34.49
2025-06-09,127924,857593,34.68
2025-06-16,104800,680400,34.35
2025-06-23,104025,639678,33.07
2025-06-30,109703,642608,32.87
2025-07-07,119453,700130,33.01
2025-07-14,88742,575889,32.64
2025-07-21,95743,571528,31.71
2025-07-28,109801,642369,32.31
2025-08-04,121478,646907,31.91
2025-08-11,121268,656185,32.25
2025-08-18,106308,599109,31.99
2025-08-25,95657,559295,36.8
2025-09-01,96011,559461,37.84
2025-09-08,100147,576320,37.46
2025-09-15,92172,531409,37.43
2025-09-22,93883,545722,37.08
2025-09-29,117103,586841,35.05
2025-10-06,114347,584551,33.85
2025-10-13,105439,547104,34.97
2025-10-20,108126,517477,34.73
2025-10-27,101226,454508,34.5
2025-11-03,89763,429016,35.07
2025-11-10,85239,435425,34.07
2025-11-17,79901,438538,33.4
2025-11-24,81442,436656,34.25
2025-12-01,72896,379431,33.94
2025-12-08,72158,349133,33.4
2025-12-15,74855,356315,31.32
2025-12-22,66893,333035,30.57
2025-12-29,66959,309661,29.65
2026-01-05,65728,319110,30.26
2026-01-12,66392,320066,30.51
2026-01-19,69662,338875,30.91
2026-01-26,61486,318442,31.84
2026-02-02,61721,308608,31.48
2026-02-09,63508,301751,31.56
2026-02-16,106808,534447,27.83"""

# content
content_data = """week_start,con_UAP,con_UAR
2025-01-06,70687,5658
2025-01-13,68548,5921
2025-01-20,80846,6359
2025-01-27,94914,6990
2025-02-03,124979,8780
2025-02-10,113005,7959
2025-02-17,117791,7685
2025-02-24,105070,5655
2025-03-03,102295,5160
2025-03-10,73651,4749
2025-03-17,101449,3981
2025-03-24,91089,5680
2025-03-31,56606,4107
2025-04-07,77989,4948
2025-04-14,68634,4361
2025-04-21,86542,5009
2025-04-28,95092,6258
2025-05-05,85876,6704
2025-05-12,69778,5468
2025-05-19,64910,4278
2025-05-26,81515,5560
2025-06-02,117796,6169
2025-06-09,96780,5103
2025-06-16,106188,6438
2025-06-23,101336,5470
2025-06-30,107199,5230
2025-07-07,97749,5200
2025-07-14,102628,6239
2025-07-21,133717,8092
2025-07-28,116267,6551
2025-08-04,113107,6205
2025-08-11,102501,5155
2025-08-18,95542,4782
2025-08-25,87398,4802
2025-09-01,68735,4876
2025-09-08,59202,4730
2025-09-15,65703,4617
2025-09-22,66698,5644
2025-09-29,133391,6093
2025-10-06,135197,7068
2025-10-13,110716,6377
2025-10-20,125798,5303
2025-10-27,109228,4738
2025-11-03,103726,4474
2025-11-10,104738,4714
2025-11-17,93134,5659
2025-11-24,91386,11429
2025-12-01,98328,4191
2025-12-08,81242,3734
2025-12-15,73657,3811
2025-12-22,76463,5379
2025-12-29,78496,4384
2026-01-05,86242,5300
2026-01-12,95700,8970
2026-01-19,84012,7005
2026-01-26,99101,5793
2026-02-02,178599,7302
2026-02-09,104933,5930
2026-02-16,93562,5590"""

from io import StringIO

for name, data in [
    ("viewing_derived_weekly.csv", viewing_derived_data),
    ("viewing_shorts_weekly.csv", viewing_shorts_data),
    ("content_weekly.csv", content_data),
]:
    df = pd.read_csv(StringIO(data))
    path = BASE / name
    df.to_csv(path, index=False)
    print(f"  Saved: {path} ({len(df)} rows, cols: {list(df.columns)})")

# ============================================================
# 2. 전체 병합
# ============================================================
print("\n" + "=" * 60)
print("STEP 2: 6개 CSV 병합")
print("=" * 60)

files = [
    "subscriber_weekly.csv",
    "traffic_weekly.csv",
    "viewing_wh_weekly.csv",
    "viewing_derived_weekly.csv",
    "viewing_shorts_weekly.csv",
    "content_weekly.csv",
]

dfs = []
for f in files:
    df = pd.read_csv(BASE / f)
    df["week_start"] = pd.to_datetime(df["week_start"])
    dfs.append(df)
    print(f"  Loaded: {f} ({len(df)} rows)")

merged = dfs[0]
for df in dfs[1:]:
    merged = merged.merge(df, on="week_start", how="outer")

merged = merged.sort_values("week_start").reset_index(drop=True)

# 한글명 컬럼 추가
for col, kr in KR_MAP.items():
    if col in merged.columns:
        merged[f"{col}_{kr}"] = merged[col]

merged.to_csv(BASE / "merged_all_weekly.csv", index=False)
print(f"\n  Merged: {len(merged)} rows x {len(merged.columns)} cols")
print(f"  Columns: {[c for c in merged.columns if not any(c.endswith(v) for v in KR_MAP.values())]}")
print(f"  Week range: {merged['week_start'].min()} ~ {merged['week_start'].max()}")
print(f"  Missing values:\n{merged[[c for c in merged.columns if c in KR_MAP]].isnull().sum().to_string()}")

# ============================================================
# 3 & 4. 시차 교차상관 (Lag Cross-Correlation)
# ============================================================
print("\n" + "=" * 60)
print("STEP 3: 시차 교차상관 분석")
print("=" * 60)

# 분석할 쌍 정의 (데이터 존재하는 것만)
PAIRS = [
    ("usr_DAU", "con_WH", "일활성사용자", "총시청시간"),
    ("usr_DAU", "usr_PU", "일활성사용자", "구독자수"),
    ("con_WH", "usr_PC", "총시청시간", "해지"),
    ("con_UAP", "usr_PA", "콘텐츠구독기여", "신규구독"),
    ("con_WHPU", "usr_PCR", "인당시청시간", "해지율"),
    ("stickiness", "usr_PCR", "충성도(DAU/WAU)", "해지율"),
    ("con_WE", "con_WG", "쇼츠진입수", "쇼츠집중수"),
    ("con_UAP", "usr_PU", "콘텐츠구독기여", "구독자수"),
    ("usr_PA", "usr_PU", "신규구독", "구독자수"),
    ("usr_PC", "usr_PU", "해지", "구독자수"),
    ("con_WH", "con_WHPU", "총시청시간", "인당시청시간"),
    ("usr_WAU", "usr_DAU", "주활성사용자", "일활성사용자"),
    ("con_UAR", "con_WH", "콘텐츠가입기여", "총시청시간"),  # usr_RU 없으므로 대체
    ("usr_NRS", "usr_PU", "순증", "구독자수"),
    ("con_WG", "stickiness", "쇼츠집중수", "충성도(DAU/WAU)"),
    ("con_WHPS", "usr_PCR", "시작당시청시간", "해지율"),
]
# con_WS, con_Imp, con_WF, con_WIU 는 데이터 없으므로 제외

MAX_LAG = 4

def lag_crosscorr(x_series, y_series, max_lag=4):
    """lag -max_lag ~ +max_lag의 교차상관 계산.
    양수 lag: x를 lag만큼 뒤로 shift → x가 y를 선행.
    """
    results = {}
    x = x_series.values
    y = y_series.values

    for lag in range(-max_lag, max_lag + 1):
        if lag > 0:
            # x leads: x[:-lag] vs y[lag:]
            xi = x[:-lag]
            yi = y[lag:]
        elif lag < 0:
            # y leads: x[-lag:] vs y[:lag]
            xi = x[-lag:]
            yi = y[:lag]
        else:
            xi = x
            yi = y

        # Pearson correlation
        if len(xi) < 5:
            results[lag] = np.nan
            continue

        mask = ~(np.isnan(xi) | np.isnan(yi))
        if mask.sum() < 5:
            results[lag] = np.nan
            continue

        r = np.corrcoef(xi[mask], yi[mask])[0, 1]
        results[lag] = round(r, 4)

    return results

pair_results = []

for x_col, y_col, x_kr, y_kr in PAIRS:
    if x_col not in merged.columns or y_col not in merged.columns:
        print(f"  SKIP: {x_col} or {y_col} not in data")
        continue

    x_s = merged[x_col].astype(float)
    y_s = merged[y_col].astype(float)

    lag_profile = lag_crosscorr(x_s, y_s, MAX_LAG)

    # 최적 lag 찾기 (|r| 최대)
    valid = {k: v for k, v in lag_profile.items() if not np.isnan(v)}
    if not valid:
        print(f"  SKIP: {x_col} → {y_col}: insufficient data")
        continue

    best_lag = max(valid, key=lambda k: abs(valid[k]))
    best_r = valid[best_lag]

    if best_lag > 0:
        relation = "leading"
        interp = f"{x_kr}({x_col})이 {y_kr}({y_col})보다 {best_lag}주 선행"
    elif best_lag < 0:
        relation = "lagging"
        interp = f"{y_kr}({y_col})이 {x_kr}({x_col})보다 {abs(best_lag)}주 선행"
    else:
        relation = "concurrent"
        interp = f"{x_kr}({x_col})와 {y_kr}({y_col})은 동시에 움직임"

    result = {
        "x": x_col, "x_kr": x_kr,
        "y": y_col, "y_kr": y_kr,
        "best_lag": best_lag,
        "best_r": best_r,
        "lag_profile": {f"lag_{k}": v for k, v in sorted(lag_profile.items())},
        "temporal_relation": relation,
        "interpretation": interp,
    }
    pair_results.append(result)

    sign = "+" if best_r > 0 else ""
    print(f"  {x_col:12s} -> {y_col:12s} | best_lag={best_lag:+d} r={sign}{best_r:.4f} | {relation:10s} | {interp}")

# ============================================================
# 5. 교차상관 결과 저장
# ============================================================
print("\n" + "=" * 60)
print("STEP 5: 결과 저장")
print("=" * 60)

lag_output = {"pairs": pair_results}
lag_path = BASE / "lag_crosscorr_results.json"
with open(lag_path, "w", encoding="utf-8") as f:
    json.dump(lag_output, f, ensure_ascii=False, indent=2)
print(f"  Saved: {lag_path}")

# ============================================================
# 6. Granger 인과성 검정
# ============================================================
print("\n" + "=" * 60)
print("STEP 6: Granger 인과성 검정")
print("=" * 60)

try:
    from statsmodels.tsa.stattools import grangercausalitytests, adfuller

    GRANGER_MAX_LAG = 4
    ALPHA = 0.05

    granger_results = []

    for x_col, y_col, x_kr, y_kr in PAIRS:
        if x_col not in merged.columns or y_col not in merged.columns:
            continue

        x_s = merged[x_col].dropna().astype(float)
        y_s = merged[y_col].dropna().astype(float)

        # 공통 인덱스
        common_idx = x_s.index.intersection(y_s.index)
        if len(common_idx) < 15:
            continue

        x_vals = x_s.loc[common_idx].values
        y_vals = y_s.loc[common_idx].values

        # ADF 정상성 검정 → 비정상이면 1차 차분
        def make_stationary(vals, name):
            adf_p = adfuller(vals, maxlag=4, autolag='AIC')[1]
            if adf_p < 0.05:
                return vals, False, adf_p
            else:
                diffed = np.diff(vals)
                adf_p2 = adfuller(diffed, maxlag=4, autolag='AIC')[1]
                return diffed, True, adf_p2

        x_stat, x_diffed, x_adf_p = make_stationary(x_vals, x_col)
        y_stat, y_diffed, y_adf_p = make_stationary(y_vals, y_col)

        # 둘 다 같은 길이로 맞춤
        min_len = min(len(x_stat), len(y_stat))
        x_stat = x_stat[-min_len:]
        y_stat = y_stat[-min_len:]

        if min_len < 15:
            continue

        # Granger test: "x Granger-causes y" → data = [y, x]
        data_xy = np.column_stack([y_stat, x_stat])

        try:
            gc_result = grangercausalitytests(data_xy, maxlag=GRANGER_MAX_LAG, verbose=False)

            lag_pvalues = {}
            significant_lags = []
            for lag in range(1, GRANGER_MAX_LAG + 1):
                # F-test p-value
                p_val = gc_result[lag][0]['ssr_ftest'][1]
                lag_pvalues[f"lag_{lag}"] = round(p_val, 4)
                if p_val < ALPHA:
                    significant_lags.append(lag)

            min_p_lag = min(lag_pvalues, key=lambda k: lag_pvalues[k])
            min_p = lag_pvalues[min_p_lag]

            granger_entry = {
                "x": x_col, "x_kr": x_kr,
                "y": y_col, "y_kr": y_kr,
                "direction": f"{x_col} -> {y_col}",
                "direction_kr": f"{x_kr} -> {y_kr}",
                "x_differenced": x_diffed,
                "y_differenced": y_diffed,
                "lag_pvalues": lag_pvalues,
                "significant_lags": significant_lags,
                "is_granger_causal": len(significant_lags) > 0,
                "best_lag": int(min_p_lag.replace("lag_", "")),
                "best_pvalue": min_p,
                "interpretation": "",
            }

            if significant_lags:
                granger_entry["interpretation"] = (
                    f"{x_kr}({x_col})이 {y_kr}({y_col})을 Granger-cause함 "
                    f"(lag {significant_lags}, min p={min_p:.4f})"
                )
                print(f"  [CAUSAL] {x_col:12s} -> {y_col:12s} | sig lags={significant_lags} min_p={min_p:.4f}")
            else:
                granger_entry["interpretation"] = (
                    f"{x_kr}({x_col})이 {y_kr}({y_col})을 Granger-cause하지 않음 "
                    f"(min p={min_p:.4f})"
                )
                print(f"  [  --  ] {x_col:12s} -> {y_col:12s} | no sig, min_p={min_p:.4f}")

            granger_results.append(granger_entry)

            # 역방향도 검정: "y Granger-causes x"
            data_yx = np.column_stack([x_stat, y_stat])
            gc_result_rev = grangercausalitytests(data_yx, maxlag=GRANGER_MAX_LAG, verbose=False)

            lag_pvalues_rev = {}
            significant_lags_rev = []
            for lag in range(1, GRANGER_MAX_LAG + 1):
                p_val = gc_result_rev[lag][0]['ssr_ftest'][1]
                lag_pvalues_rev[f"lag_{lag}"] = round(p_val, 4)
                if p_val < ALPHA:
                    significant_lags_rev.append(lag)

            min_p_lag_rev = min(lag_pvalues_rev, key=lambda k: lag_pvalues_rev[k])
            min_p_rev = lag_pvalues_rev[min_p_lag_rev]

            granger_entry_rev = {
                "x": y_col, "x_kr": y_kr,
                "y": x_col, "y_kr": x_kr,
                "direction": f"{y_col} -> {x_col}",
                "direction_kr": f"{y_kr} -> {x_kr}",
                "x_differenced": y_diffed,
                "y_differenced": x_diffed,
                "lag_pvalues": lag_pvalues_rev,
                "significant_lags": significant_lags_rev,
                "is_granger_causal": len(significant_lags_rev) > 0,
                "best_lag": int(min_p_lag_rev.replace("lag_", "")),
                "best_pvalue": min_p_rev,
                "interpretation": "",
            }

            if significant_lags_rev:
                granger_entry_rev["interpretation"] = (
                    f"{y_kr}({y_col})이 {x_kr}({x_col})을 Granger-cause함 "
                    f"(lag {significant_lags_rev}, min p={min_p_rev:.4f})"
                )
                print(f"  [CAUSAL] {y_col:12s} -> {x_col:12s} | sig lags={significant_lags_rev} min_p={min_p_rev:.4f} (reverse)")
            else:
                granger_entry_rev["interpretation"] = (
                    f"{y_kr}({y_col})이 {x_kr}({x_col})을 Granger-cause하지 않음 "
                    f"(min p={min_p_rev:.4f})"
                )
                print(f"  [  --  ] {y_col:12s} -> {x_col:12s} | no sig, min_p={min_p_rev:.4f} (reverse)")

            granger_results.append(granger_entry_rev)

        except Exception as e:
            print(f"  ERROR: {x_col} -> {y_col}: {e}")
            continue

    # Granger 결과 저장
    granger_path = BASE / "granger_causality_results.json"
    with open(granger_path, "w", encoding="utf-8") as f:
        json.dump({"tests": granger_results, "alpha": ALPHA, "max_lag": GRANGER_MAX_LAG}, f, ensure_ascii=False, indent=2)
    print(f"\n  Saved: {granger_path}")

except ImportError:
    print("  statsmodels not available, skipping Granger test.")

# ============================================================
# 종합 요약
# ============================================================
print("\n" + "=" * 60)
print("종합 요약: 시차 교차상관 결과")
print("=" * 60)

# 선행/후행/동시 분류
leading = [p for p in pair_results if p["temporal_relation"] == "leading"]
lagging = [p for p in pair_results if p["temporal_relation"] == "lagging"]
concurrent = [p for p in pair_results if p["temporal_relation"] == "concurrent"]

print(f"\n총 {len(pair_results)}개 쌍 분석 완료")
print(f"  선행(leading): {len(leading)}개")
print(f"  후행(lagging): {len(lagging)}개")
print(f"  동시(concurrent): {len(concurrent)}개")

print("\n--- 선행 지표 (X가 Y보다 선행) ---")
for p in sorted(leading, key=lambda x: abs(x["best_r"]), reverse=True):
    print(f"  {p['x_kr']:12s} -> {p['y_kr']:12s} | lag={p['best_lag']:+d}주 r={p['best_r']:+.4f}")

print("\n--- 후행 지표 (Y가 X보다 선행) ---")
for p in sorted(lagging, key=lambda x: abs(x["best_r"]), reverse=True):
    print(f"  {p['y_kr']:12s} -> {p['x_kr']:12s} | lag={p['best_lag']:+d}주 r={p['best_r']:+.4f}")

print("\n--- 동시 지표 ---")
for p in sorted(concurrent, key=lambda x: abs(x["best_r"]), reverse=True):
    print(f"  {p['x_kr']:12s} <-> {p['y_kr']:12s} | r={p['best_r']:+.4f}")

# 강한 상관 (|r| > 0.7) 요약
print("\n--- 강한 상관 (|r| > 0.7) ---")
strong = [p for p in pair_results if abs(p["best_r"]) > 0.7]
for p in sorted(strong, key=lambda x: abs(x["best_r"]), reverse=True):
    print(f"  {p['x_kr']:12s} -> {p['y_kr']:12s} | lag={p['best_lag']:+d}주 r={p['best_r']:+.4f} | {p['temporal_relation']}")

# Granger 유의한 쌍 요약
if 'granger_results' in dir():
    sig_granger = [g for g in granger_results if g["is_granger_causal"]]
    print(f"\n--- Granger 인과성 유의 (p<0.05) ---")
    print(f"총 {len(sig_granger)}개 유의한 인과 관계 발견")
    for g in sig_granger:
        print(f"  {g['direction_kr']:30s} | lags={g['significant_lags']} p={g['best_pvalue']:.4f}")

print("\n" + "=" * 60)
print("분석 완료!")
print("=" * 60)
