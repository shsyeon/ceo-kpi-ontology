"""
CEO KPI Ontology — Iteration 2
추가 변수 병합 + 확장 시차 교차상관 + 계절성 분리 + VAR 모델
"""

import pandas as pd
import numpy as np
import json
from scipy import stats
from pathlib import Path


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

# ============================================================
# 작업 1 & 2: 전체 병합 (21변수)
# ============================================================

def merge_all_data():
    """기존 6개 CSV + 신규 2개 CSV를 week_start 기준 병합"""

    # 기존 merged에서 핵심 변수만 추출 (중복 한글 컬럼 제거)
    merged_v1 = pd.read_csv(RESULTS_DIR / "merged_all_weekly.csv")

    # 핵심 18개 변수만 선택
    core_cols = [
        'week_start', 'usr_PU', 'usr_PA', 'usr_PC', 'usr_PCR', 'usr_NRS',
        'usr_DAU', 'usr_WAU', 'stickiness',
        'con_WH', 'con_WHPU', 'con_WHPS', 'con_WHPV',
        'con_WE', 'con_WG', 'con_WGPS',
        'con_UAP', 'con_UAR'
    ]
    df = merged_v1[core_cols].copy()
    df['week_start'] = pd.to_datetime(df['week_start'])

    # 신규 CSV 로드
    wuws = pd.read_csv(DATA_DIR / "viewing_wuws_weekly.csv")
    wuws['week_start'] = pd.to_datetime(wuws['week_start'])

    ru = pd.read_csv(DATA_DIR / "usr_ru_weekly.csv")
    ru['week_start'] = pd.to_datetime(ru['week_start'])

    # 병합
    df = df.merge(wuws, on='week_start', how='inner')
    df = df.merge(ru, on='week_start', how='inner')

    # 정렬
    df = df.sort_values('week_start').reset_index(drop=True)

    print(f"병합 완료: {df.shape[0]}주 x {df.shape[1]}컬럼")
    print(f"기간: {df['week_start'].min()} ~ {df['week_start'].max()}")
    print(f"변수: {list(df.columns[1:])}")

    # 저장
    df.to_csv(RESULTS_DIR / "merged_all_v2_weekly.csv", index=False)
    return df


# ============================================================
# 작업 3: 확장 시차 교차상관 (기존 16쌍 + 신규 10쌍 = 26쌍)
# ============================================================

def lag_crosscorr(x, y, max_lag=4):
    """시차 교차상관 계산 (lag -max_lag ~ +max_lag)"""
    results = {}
    n = len(x)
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

        # NaN 제거
        mask = ~(np.isnan(xi) | np.isnan(yi))
        if mask.sum() < 10:
            results[f"lag_{lag}"] = None
            continue
        r, p = stats.pearsonr(xi[mask], yi[mask])
        results[f"lag_{lag}"] = round(r, 4)

    return results


def run_extended_crosscorr(df):
    """기존 16쌍 + 신규 10쌍 = 26쌍 시차 교차상관"""

    # 기존 16쌍
    existing_pairs = [
        ("usr_DAU", "일활성사용자", "con_WH", "총시청시간"),
        ("usr_DAU", "일활성사용자", "usr_PU", "구독자수"),
        ("con_WH", "총시청시간", "usr_PU", "구독자수"),
        ("con_WHPU", "인당시청시간", "usr_PCR", "해지율"),
        ("stickiness", "충성도", "usr_PCR", "해지율"),
        ("stickiness", "충성도", "usr_PU", "구독자수"),
        ("con_UAP", "콘텐츠구독기여", "usr_PA", "신규구독"),
        ("con_UAP", "콘텐츠구독기여", "usr_PU", "구독자수"),
        ("con_UAR", "콘텐츠가입기여", "usr_PA", "신규구독"),
        ("con_WE", "쇼츠진입수", "con_WG", "쇼츠집중수"),
        ("con_WGPS", "쇼츠시작당집중", "stickiness", "충성도"),
        ("usr_PA", "신규구독", "usr_PU", "구독자수"),
        ("usr_PC", "해지", "usr_PU", "구독자수"),
        ("usr_NRS", "순증", "usr_PU", "구독자수"),
        ("con_WHPV", "조회당시청시간", "usr_DAU", "DAU"),
        ("con_WHPS", "시작당시청시간", "con_WH", "총시청시간"),
    ]

    # 신규 10쌍
    new_pairs = [
        ("con_WU", "시청자수", "usr_PU", "구독자수"),
        ("con_WS", "시청시작수", "con_WH", "총시청시간"),
        ("usr_RU", "회원가입수", "usr_PA", "신규구독"),
        ("con_UAR", "콘텐츠가입기여", "usr_RU", "회원가입수"),
        ("con_WU", "시청자수", "con_WH", "총시청시간"),
        ("con_WS", "시청시작수", "usr_DAU", "DAU"),
        ("con_WHPV", "방문당시청시간", "stickiness", "충성도"),
        ("con_WG", "쇼츠집중수", "con_WU", "시청자수"),
        ("usr_RU", "회원가입수", "usr_DAU", "DAU"),
        ("con_UAP", "콘텐츠구독기여", "usr_PU", "구독자수"),
    ]

    all_pairs = existing_pairs + new_pairs
    results = []

    for x_col, x_kr, y_col, y_kr in all_pairs:
        x_vals = df[x_col].values.astype(float)
        y_vals = df[y_col].values.astype(float)

        lag_profile = lag_crosscorr(x_vals, y_vals)

        # 최적 시차 찾기
        valid = {k: v for k, v in lag_profile.items() if v is not None}
        if not valid:
            continue

        best_key = max(valid, key=lambda k: abs(valid[k]))
        best_lag = int(best_key.split("_")[1])
        best_r = valid[best_key]

        # 시간적 관계 해석
        if best_lag > 0:
            relation = f"{x_kr}가 {best_lag}주 선행"
        elif best_lag < 0:
            relation = f"{y_kr}가 {abs(best_lag)}주 선행"
        else:
            relation = "동시 변동"

        # Granger-like 해석
        if abs(best_r) >= 0.7:
            strength = "강한 상관"
        elif abs(best_r) >= 0.4:
            strength = "중간 상관"
        else:
            strength = "약한 상관"

        pair_result = {
            "x": x_col,
            "x_kr": x_kr,
            "y": y_col,
            "y_kr": y_kr,
            "best_lag": best_lag,
            "best_r": best_r,
            "lag_profile": lag_profile,
            "temporal_relation": relation,
            "strength": strength,
            "is_new_pair": (x_col, y_col) in [(p[0], p[2]) for p in new_pairs],
            "interpretation": f"{x_kr}({x_col})와 {y_kr}({y_col}): {strength}, {relation} (r={best_r})"
        }
        results.append(pair_result)

    # 강도순 정렬
    results.sort(key=lambda x: abs(x['best_r']), reverse=True)

    output = {
        "total_pairs": len(results),
        "existing_pairs": len(existing_pairs),
        "new_pairs": len(new_pairs),
        "max_lag_weeks": 4,
        "pairs": results
    }

    with open(RESULTS_DIR / "lag_crosscorr_v2_results.json", 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    print(f"\n시차 교차상관 완료: {len(results)}쌍")
    print("\n상위 10 (|r| 기준):")
    for p in results[:10]:
        marker = " [NEW]" if p['is_new_pair'] else ""
        print(f"  {p['x_kr']}→{p['y_kr']}: r={p['best_r']:.4f}, lag={p['best_lag']}주{marker}")

    return output


# ============================================================
# 작업 4: 계절성 분리 (이동평균 detrending)
# ============================================================

def detrend_series(series, window=4):
    """4주 이동평균으로 trend 제거"""
    trend = series.rolling(window=window, center=True).mean()
    residual = series - trend
    return trend, residual


def detrended_analysis(df):
    """Detrended 상관 + Granger 분석"""

    target_pairs = [
        ("usr_DAU", "DAU", "usr_PU", "구독자수"),
        ("stickiness", "충성도", "usr_PCR", "해지율"),
        ("con_UAP", "콘텐츠구독기여", "usr_PA", "신규구독"),
    ]

    results = []

    for x_col, x_kr, y_col, y_kr in target_pairs:
        # Detrend
        x_trend, x_resid = detrend_series(df[x_col])
        y_trend, y_resid = detrend_series(df[y_col])

        # NaN 제거 (이동평균 양끝)
        mask = ~(x_resid.isna() | y_resid.isna())
        x_clean = x_resid[mask].values
        y_clean = y_resid[mask].values

        # 원본 상관
        orig_mask = ~(df[x_col].isna() | df[y_col].isna())
        orig_r, orig_p = stats.pearsonr(df[x_col][orig_mask], df[y_col][orig_mask])

        # Detrended 상관
        detr_r, detr_p = stats.pearsonr(x_clean, y_clean)

        # Detrended 시차 교차상관
        lag_profile = lag_crosscorr(x_clean, y_clean, max_lag=4)
        valid = {k: v for k, v in lag_profile.items() if v is not None}
        best_key = max(valid, key=lambda k: abs(valid[k]))
        best_lag = int(best_key.split("_")[1])
        best_r = valid[best_key]

        # Granger 인과 (detrended, 2 lags)
        granger_result = None
        try:
            from statsmodels.tsa.stattools import grangercausalitytests
            test_data = np.column_stack([y_clean, x_clean])
            gc = grangercausalitytests(test_data, maxlag=2, verbose=False)
            granger_result = {
                f"lag_{lag}": {
                    "f_stat": round(gc[lag][0]['ssr_ftest'][0], 4),
                    "p_value": round(gc[lag][0]['ssr_ftest'][1], 4),
                    "significant": gc[lag][0]['ssr_ftest'][1] < 0.05
                }
                for lag in [1, 2]
            }
        except Exception as e:
            granger_result = {"error": str(e)}

        pair_result = {
            "x": x_col,
            "x_kr": x_kr,
            "y": y_col,
            "y_kr": y_kr,
            "original": {
                "pearson_r": round(orig_r, 4),
                "p_value": round(orig_p, 6)
            },
            "detrended": {
                "pearson_r": round(detr_r, 4),
                "p_value": round(detr_p, 6),
                "n_obs": int(mask.sum())
            },
            "detrended_lag": {
                "best_lag": best_lag,
                "best_r": best_r,
                "lag_profile": lag_profile
            },
            "granger_detrended": granger_result,
            "trend_effect": round(abs(orig_r) - abs(detr_r), 4),
            "interpretation": ""
        }

        # 해석 생성
        if abs(orig_r) > abs(detr_r) + 0.15:
            pair_result["interpretation"] = (
                f"원본 r={orig_r:.3f} → detrended r={detr_r:.3f}. "
                f"트렌드 제거 시 상관이 크게 약해짐 → 공통 추세에 의한 허위 상관 가능성."
            )
        elif abs(detr_r) >= abs(orig_r) - 0.05:
            pair_result["interpretation"] = (
                f"원본 r={orig_r:.3f} → detrended r={detr_r:.3f}. "
                f"트렌드 제거 후에도 상관 유지 → 단기 변동 수준에서 실질적 연관성 존재."
            )
        else:
            pair_result["interpretation"] = (
                f"원본 r={orig_r:.3f} → detrended r={detr_r:.3f}. "
                f"트렌드 기여분 일부 있으나, 단기 연관성도 부분적으로 확인."
            )

        results.append(pair_result)

    output = {
        "method": "4-week moving average detrending",
        "description": "원본에서 4주 이동평균(trend)을 제거한 residual 기반 분석",
        "pairs": results
    }

    with open(RESULTS_DIR / "detrended_analysis.json", 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    print("\n계절성 분리 분석 완료:")
    for p in results:
        print(f"  {p['x_kr']}→{p['y_kr']}: 원본 r={p['original']['pearson_r']:.3f} → detrended r={p['detrended']['pearson_r']:.3f}")
        if p['granger_detrended'] and 'error' not in p['granger_detrended']:
            for lag_key, gv in p['granger_detrended'].items():
                sig = "***" if gv['significant'] else ""
                print(f"    Granger({lag_key}): F={gv['f_stat']:.2f}, p={gv['p_value']:.4f} {sig}")

    return output


# ============================================================
# 작업 5: VAR 모델
# ============================================================

def run_var_model(df):
    """VAR(2) 모델 — usr_DAU, con_WH, usr_PU, usr_PCR"""
    try:
        from statsmodels.tsa.api import VAR
        from statsmodels.tsa.stattools import adfuller
    except ImportError:
        print("statsmodels not available, skipping VAR")
        return None

    var_cols = ['usr_DAU', 'con_WH', 'usr_PU', 'usr_PCR']
    var_labels = {
        'usr_DAU': 'DAU(일활성)',
        'con_WH': '총시청시간',
        'usr_PU': '구독자수',
        'usr_PCR': '해지율'
    }

    data = df[var_cols].copy().dropna()

    # ADF 정상성 검정
    adf_results = {}
    diff_needed = {}
    for col in var_cols:
        adf = adfuller(data[col], autolag='AIC')
        adf_results[col] = {
            "adf_stat": round(adf[0], 4),
            "p_value": round(adf[1], 4),
            "is_stationary": adf[1] < 0.05,
            "lags_used": adf[2]
        }
        diff_needed[col] = adf[1] >= 0.05

    print("\nADF 정상성 검정:")
    for col, res in adf_results.items():
        status = "정상" if res['is_stationary'] else "비정상 → 차분 필요"
        print(f"  {var_labels[col]}: ADF={res['adf_stat']:.3f}, p={res['p_value']:.4f} ({status})")

    # 비정상 시계열 차분
    if any(diff_needed.values()):
        data_diff = data.diff().dropna()
        use_diff = True
        print("  → 1차 차분 적용")

        # 차분 후 ADF 재검정
        adf_diff = {}
        for col in var_cols:
            adf = adfuller(data_diff[col], autolag='AIC')
            adf_diff[col] = {
                "adf_stat": round(adf[0], 4),
                "p_value": round(adf[1], 4),
                "is_stationary": adf[1] < 0.05
            }
    else:
        data_diff = data
        use_diff = False
        adf_diff = adf_results

    # VAR 모델 적합
    model = VAR(data_diff)

    # 최적 차수 선택
    lag_order_results = {}
    try:
        selection = model.select_order(maxlags=4)
        for ic in ['aic', 'bic', 'hqic']:
            lag_order_results[ic] = int(getattr(selection, ic))
        selected_lag = lag_order_results.get('bic', 2)
        print(f"\n최적 시차: AIC={lag_order_results.get('aic')}, BIC={lag_order_results.get('bic')}, HQIC={lag_order_results.get('hqic')}")
    except:
        selected_lag = 2
        lag_order_results = {"fallback": 2}

    # VAR(selected_lag) 피팅
    var_result = model.fit(selected_lag)

    print(f"\nVAR({selected_lag}) 모델 요약:")

    # 각 방정식의 유의한 계수 추출
    equations = {}
    for eq_name in var_cols:
        params = var_result.params[eq_name]
        pvalues = var_result.pvalues[eq_name]

        sig_params = {}
        all_params = {}
        for param_name in params.index:
            all_params[param_name] = {
                "coef": round(float(params[param_name]), 6),
                "p_value": round(float(pvalues[param_name]), 4)
            }
            if pvalues[param_name] < 0.05:
                sig_params[param_name] = all_params[param_name]

        equations[eq_name] = {
            "label": var_labels[eq_name],
            "significant_predictors": sig_params,
            "all_params": all_params
        }

        if sig_params:
            print(f"\n  {var_labels[eq_name]} 방정식 — 유의한 예측변수:")
            for pname, pval in sig_params.items():
                print(f"    {pname}: coef={pval['coef']:.4f}, p={pval['p_value']:.4f}")

    # Granger 인과 (VAR 기반)
    granger_var = {}
    for caused in var_cols:
        for causing in var_cols:
            if caused == causing:
                continue
            try:
                test = var_result.test_causality(caused, [causing], kind='f')
                granger_var[f"{causing}→{caused}"] = {
                    "causing": causing,
                    "causing_kr": var_labels[causing],
                    "caused": caused,
                    "caused_kr": var_labels[caused],
                    "f_stat": round(float(test.test_statistic), 4),
                    "p_value": round(float(test.pvalue), 4),
                    "significant": float(test.pvalue) < 0.05
                }
            except Exception as e:
                granger_var[f"{causing}→{caused}"] = {"error": str(e)}

    print("\nVAR Granger 인과:")
    for key, val in granger_var.items():
        if 'error' not in val:
            sig = "***" if val['significant'] else ""
            print(f"  {val['causing_kr']}→{val['caused_kr']}: F={val['f_stat']:.2f}, p={val['p_value']:.4f} {sig}")

    # 2주 예측
    forecast = var_result.forecast(data_diff.values[-selected_lag:], steps=2)
    forecast_df = pd.DataFrame(forecast, columns=var_cols)

    forecast_output = {}
    for i, col in enumerate(var_cols):
        forecast_output[col] = {
            "label": var_labels[col],
            "forecast_1w": round(float(forecast_df.iloc[0][col]), 2),
            "forecast_2w": round(float(forecast_df.iloc[1][col]), 2),
            "note": "차분값 예측 (원본 복원 필요)" if use_diff else "원본 수준 예측"
        }

    # 원본 수준으로 복원 (차분 사용 시)
    if use_diff:
        last_orig = data.iloc[-1]
        for col in var_cols:
            level_1w = float(last_orig[col]) + float(forecast_df.iloc[0][col])
            level_2w = level_1w + float(forecast_df.iloc[1][col])
            forecast_output[col]["level_1w"] = round(level_1w, 2)
            forecast_output[col]["level_2w"] = round(level_2w, 2)

        print("\n2주 예측 (원본 수준 복원):")
        for col in var_cols:
            last_val = float(last_orig[col])
            print(f"  {var_labels[col]}: 현재 {last_val:,.1f} → 1주후 {forecast_output[col]['level_1w']:,.1f} → 2주후 {forecast_output[col]['level_2w']:,.1f}")

    # IRF (충격반응함수) — 4주
    irf = var_result.irf(4)
    irf_output = {}
    for i, shock in enumerate(var_cols):
        for j, response in enumerate(var_cols):
            key = f"{shock}→{response}"
            irf_vals = [round(float(irf.irfs[t][j, i]), 6) for t in range(5)]
            irf_output[key] = {
                "shock": shock,
                "shock_kr": var_labels[shock],
                "response": response,
                "response_kr": var_labels[response],
                "periods_0_to_4": irf_vals
            }

    output = {
        "model": f"VAR({selected_lag})",
        "variables": var_cols,
        "variable_labels": var_labels,
        "differenced": use_diff,
        "n_obs": len(data_diff),
        "adf_original": adf_results,
        "adf_differenced": adf_diff if use_diff else None,
        "lag_selection": lag_order_results,
        "equations": equations,
        "granger_causality_var": granger_var,
        "forecast_2w": forecast_output,
        "impulse_response": irf_output
    }

    with open(RESULTS_DIR / "var_model_results.json", 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2, cls=NumpyEncoder)

    return output


# ============================================================
# 실행
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("CEO KPI Ontology — Iteration 2")
    print("=" * 60)

    # 작업 1 & 2: 병합
    print("\n[작업 1&2] 데이터 병합")
    print("-" * 40)
    df = merge_all_data()

    # 작업 3: 확장 시차 교차상관
    print("\n\n[작업 3] 확장 시차 교차상관 (26쌍)")
    print("-" * 40)
    crosscorr_results = run_extended_crosscorr(df)

    # 작업 4: 계절성 분리
    print("\n\n[작업 4] 계절성 분리 (Detrended 분석)")
    print("-" * 40)
    detrended_results = detrended_analysis(df)

    # 작업 5: VAR 모델
    print("\n\n[작업 5] VAR 모델")
    print("-" * 40)
    var_results = run_var_model(df)

    print("\n\n" + "=" * 60)
    print("모든 결과 저장 완료:")
    print(f"  - {RESULTS_DIR / 'merged_all_v2_weekly.csv'}")
    print(f"  - {RESULTS_DIR / 'lag_crosscorr_v2_results.json'}")
    print(f"  - {RESULTS_DIR / 'detrended_analysis.json'}")
    print(f"  - {RESULTS_DIR / 'var_model_results.json'}")
    print("=" * 60)
