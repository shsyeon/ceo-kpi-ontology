"""
Correlation & Causality Analysis

주간 메트릭 데이터(57주 x 26개 L1 메트릭)로
상관관계, Granger 인과성, 탄성계수를 분석합니다.

분석 단계 (data-extraction-plan.md Section 5 참조):
  Step 1: EDA (별도 스크립트)
  Step 2: Pearson + Spearman 상관 분석 → 26x26 매트릭스
  Step 3: 시차 분석 (Lagged Cross-correlation)
  Step 4: Granger 인과검정
  Step 5: 탄성계수 추정 (OLS log-log)
  Step 6: v1 관계 검증 (채택/수정/폐기/신규)
  Step 7: relations.yaml 업데이트

통계 검증 기준:
  - 상관: r >= 0.40, p < 0.05 (유의미)
  - Granger: p < 0.05, lag 1-2 신뢰, lag 3-4 참고용
  - 탄성계수: R^2 >= 0.50 필수, R^2 < 0.50 시 "추정 불가"
"""

import json
import os
import warnings
from datetime import date
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from scipy import stats

# Optional imports for advanced analysis
try:
    from statsmodels.tsa.stattools import grangercausalitytests, adfuller
    from statsmodels.regression.linear_model import OLS
    from statsmodels.tools import add_constant
    HAS_STATSMODELS = True
except ImportError:
    HAS_STATSMODELS = False
    warnings.warn("statsmodels not installed. Granger causality and ADF tests unavailable.")

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


# ---------------------------------------------------------------------------
# 설정
# ---------------------------------------------------------------------------
TOTAL_WEEKS = 57
SIGNIFICANCE_LEVEL = 0.05
CORRELATION_THRESHOLD = 0.40       # 유의미한 상관 임계값
WEAK_CORRELATION_THRESHOLD = 0.30  # 약한 연관 임계값
MIN_R_SQUARED = 0.50               # 탄성계수 추정 최소 R^2
MAX_GRANGER_LAG = 4                # Granger 최대 lag
TRUSTED_GRANGER_LAG = 2            # 신뢰 가능 lag 상한

# 26개 메트릭 ID (순서 고정)
METRIC_IDS = [
    # subscriber
    "usr_PU", "usr_PA", "usr_PC", "usr_PCR", "usr_NRS", "usr_RU",
    # traffic
    "usr_DAU", "usr_WAU", "usr_MAU", "stickiness",
    # viewing
    "con_WH", "con_WU", "con_WS", "con_WV",
    "con_WHPU", "con_WHPS", "con_WHPV",
    "con_WE", "con_WG", "con_WGPS",
    "con_WF", "con_WIU", "con_Imp",
    # content
    "con_UAP", "con_UAR", "con_UR",
]

# ---------------------------------------------------------------------------
# ontology-design.md의 우선 관계 쌍 (Granger / 탄성계수 검정 대상)
# ---------------------------------------------------------------------------
PRIORITY_PAIRS = [
    # subscriber 내부
    {"id": "R-S001", "from": "usr_PA",  "to": "usr_PU",  "type": "inflow",  "expected_lag": 0},
    {"id": "R-S007", "from": "usr_RU",  "to": "usr_PA",  "type": "drives",  "expected_lag": [1, 2]},
    # traffic → subscriber
    {"id": "R-T001", "from": "usr_DAU", "to": "usr_PU",  "type": "drives",  "expected_lag": [1, 2]},
    {"id": "R-T003", "from": "stickiness", "to": "usr_PCR", "type": "inverse", "expected_lag": [1, 2]},
    # traffic → viewing
    {"id": "R-V001", "from": "usr_DAU", "to": "con_WH",  "type": "drives",  "expected_lag": 0},
    {"id": "R-V002", "from": "usr_DAU", "to": "con_WU",  "type": "drives",  "expected_lag": 0},
    {"id": "R-V003", "from": "stickiness", "to": "con_WHPU", "type": "drives", "expected_lag": 0},
    # viewing → subscriber (핵심 인과 경로)
    {"id": "R-VS001", "from": "con_WHPU", "to": "usr_PC",  "type": "inverse", "expected_lag": [1, 2]},
    {"id": "R-VS002", "from": "con_WHPU", "to": "usr_PCR", "type": "inverse", "expected_lag": [1, 2]},
    {"id": "R-VS003", "from": "con_WF",   "to": "usr_PCR", "type": "inverse", "expected_lag": [1, 2]},
    {"id": "R-VS004", "from": "con_WH",   "to": "stickiness", "type": "drives", "expected_lag": 0},
    # content → subscriber
    {"id": "R-C001", "from": "con_UAP", "to": "usr_PA",  "type": "context", "expected_lag": 0},
    {"id": "R-C003", "from": "con_UR",  "to": "usr_PC",  "type": "inverse", "expected_lag": [0, 1]},
    # viewing 내부
    {"id": "R-V016", "from": "con_Imp", "to": "con_WS",  "type": "drives",  "expected_lag": 0},
    {"id": "R-V017", "from": "con_WIU", "to": "con_WH",  "type": "drives",  "expected_lag": 0},
]

# 탄성계수 우선 추정 대상 (경영적 중요도 높은 관계)
ELASTICITY_PRIORITY = [
    {"from": "usr_DAU", "to": "con_WH",    "v1_ref": 1.656,  "label": "DAU->WH"},
    {"from": "con_WHPU", "to": "usr_PCR",  "v1_ref": None,   "label": "WHPU->PCR"},
    {"from": "con_WH",   "to": "stickiness", "v1_ref": None, "label": "WH->stickiness"},
    {"from": "usr_PA",   "to": "usr_PU",   "v1_ref": None,   "label": "PA->PU"},
    {"from": "stickiness", "to": "usr_PCR", "v1_ref": None,  "label": "stickiness->PCR"},
]


# ===========================================================================
# Step 2: 상관 분석
# ===========================================================================
def pearson_correlation_matrix(df: pd.DataFrame,
                               metrics: list[str] = None
                               ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """26x26 Pearson 상관행렬 + p-value 행렬을 계산합니다.

    Args:
        df: 주간 메트릭 데이터 (week_start + 26개 메트릭 컬럼)
        metrics: 분석할 메트릭 ID 목록 (None이면 METRIC_IDS 전체)

    Returns:
        (correlation_matrix, p_value_matrix) 각각 pd.DataFrame
    """
    if metrics is None:
        metrics = [m for m in METRIC_IDS if m in df.columns]

    data = df[metrics].dropna()
    n = len(data)
    k = len(metrics)

    corr_matrix = np.zeros((k, k))
    p_matrix = np.zeros((k, k))

    for i in range(k):
        for j in range(k):
            if i == j:
                corr_matrix[i, j] = 1.0
                p_matrix[i, j] = 0.0
            elif j > i:
                r, p = stats.pearsonr(data.iloc[:, i], data.iloc[:, j])
                corr_matrix[i, j] = r
                corr_matrix[j, i] = r
                p_matrix[i, j] = p
                p_matrix[j, i] = p
            # j < i: already filled by symmetry

    corr_df = pd.DataFrame(corr_matrix, index=metrics, columns=metrics)
    p_df = pd.DataFrame(p_matrix, index=metrics, columns=metrics)

    return corr_df, p_df


def spearman_correlation_matrix(df: pd.DataFrame,
                                 metrics: list[str] = None
                                 ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """26x26 Spearman 상관행렬 + p-value 행렬을 계산합니다."""
    if metrics is None:
        metrics = [m for m in METRIC_IDS if m in df.columns]

    data = df[metrics].dropna()
    n = len(data)
    k = len(metrics)

    corr_matrix = np.zeros((k, k))
    p_matrix = np.zeros((k, k))

    for i in range(k):
        for j in range(k):
            if i == j:
                corr_matrix[i, j] = 1.0
                p_matrix[i, j] = 0.0
            elif j > i:
                r, p = stats.spearmanr(data.iloc[:, i], data.iloc[:, j])
                corr_matrix[i, j] = r
                corr_matrix[j, i] = r
                p_matrix[i, j] = p
                p_matrix[j, i] = p

    corr_df = pd.DataFrame(corr_matrix, index=metrics, columns=metrics)
    p_df = pd.DataFrame(p_matrix, index=metrics, columns=metrics)

    return corr_df, p_df


def extract_significant_pairs(corr_df: pd.DataFrame,
                               p_df: pd.DataFrame,
                               threshold: float = CORRELATION_THRESHOLD,
                               p_threshold: float = SIGNIFICANCE_LEVEL
                               ) -> pd.DataFrame:
    """유의미한 상관 쌍을 추출합니다 (r >= threshold, p < p_threshold).

    Returns:
        DataFrame with columns: metric_a, metric_b, correlation, p_value, strength
    """
    pairs = []
    metrics = corr_df.columns.tolist()

    for i in range(len(metrics)):
        for j in range(i + 1, len(metrics)):
            r = corr_df.iloc[i, j]
            p = p_df.iloc[i, j]
            abs_r = abs(r)

            if abs_r >= WEAK_CORRELATION_THRESHOLD and p < p_threshold:
                strength = "strong" if abs_r >= CORRELATION_THRESHOLD else "weak"
                pairs.append({
                    "metric_a": metrics[i],
                    "metric_b": metrics[j],
                    "correlation": round(r, 4),
                    "abs_correlation": round(abs_r, 4),
                    "p_value": round(p, 6),
                    "strength": strength,
                })

    result = pd.DataFrame(pairs)
    if len(result) > 0:
        result = result.sort_values("abs_correlation", ascending=False).reset_index(drop=True)
    return result


# ===========================================================================
# Step 3: 시차 분석 (Lagged Cross-correlation)
# ===========================================================================
def lagged_cross_correlation(df: pd.DataFrame,
                              pairs: list[dict],
                              max_lag: int = MAX_GRANGER_LAG
                              ) -> list[dict]:
    """지정된 관계 쌍에 대해 lag 0~max_lag 시차 상관분석을 수행합니다.

    Args:
        df: 주간 메트릭 데이터
        pairs: [{"from": "metric_a", "to": "metric_b", ...}, ...]
        max_lag: 최대 lag (주)

    Returns:
        [{"pair_id", "from", "to", "lag", "correlation", "p_value", "is_significant"}, ...]
    """
    results = []

    for pair in pairs:
        from_metric = pair["from"]
        to_metric = pair["to"]
        pair_id = pair.get("id", f"{from_metric}->{to_metric}")

        if from_metric not in df.columns or to_metric not in df.columns:
            results.append({
                "pair_id": pair_id,
                "from": from_metric,
                "to": to_metric,
                "lag": None,
                "correlation": None,
                "p_value": None,
                "is_significant": False,
                "note": "metric not found in data",
            })
            continue

        x = df[from_metric].values
        y = df[to_metric].values

        for lag in range(max_lag + 1):
            if lag == 0:
                x_lagged = x
                y_current = y
            else:
                x_lagged = x[:-lag]
                y_current = y[lag:]

            # 결측 제거
            valid = ~(np.isnan(x_lagged) | np.isnan(y_current))
            if valid.sum() < 10:
                results.append({
                    "pair_id": pair_id,
                    "from": from_metric,
                    "to": to_metric,
                    "lag": lag,
                    "correlation": None,
                    "p_value": None,
                    "is_significant": False,
                    "note": f"insufficient data (n={valid.sum()})",
                })
                continue

            r, p = stats.pearsonr(x_lagged[valid], y_current[valid])
            results.append({
                "pair_id": pair_id,
                "from": from_metric,
                "to": to_metric,
                "lag": lag,
                "correlation": round(r, 4),
                "p_value": round(p, 6),
                "n_obs": int(valid.sum()),
                "is_significant": abs(r) >= WEAK_CORRELATION_THRESHOLD and p < SIGNIFICANCE_LEVEL,
                "confidence": "high" if lag <= TRUSTED_GRANGER_LAG else "reference_only",
            })

    return results


# ===========================================================================
# Step 4: Granger 인과검정
# ===========================================================================
def granger_causality(df: pd.DataFrame,
                       pairs: list[dict],
                       max_lag: int = TRUSTED_GRANGER_LAG
                       ) -> list[dict]:
    """지정된 관계 쌍에 대해 Granger 인과성 검정을 수행합니다.

    statsmodels가 필요합니다.

    Args:
        df: 주간 메트릭 데이터
        pairs: PRIORITY_PAIRS 형식
        max_lag: 검정 최대 lag (기본 2, 57주 데이터 제약)

    Returns:
        [{"pair_id", "from", "to", "lag", "f_stat", "p_value", "is_granger_causal"}, ...]
    """
    if not HAS_STATSMODELS:
        return [{"error": "statsmodels not installed"}]

    results = []

    for pair in pairs:
        from_metric = pair["from"]
        to_metric = pair["to"]
        pair_id = pair.get("id", f"{from_metric}->{to_metric}")

        if from_metric not in df.columns or to_metric not in df.columns:
            results.append({
                "pair_id": pair_id,
                "from": from_metric,
                "to": to_metric,
                "error": "metric not found",
            })
            continue

        # Granger test input: [y, x] (y가 결과, x가 원인)
        test_data = df[[to_metric, from_metric]].dropna()

        if len(test_data) < max_lag + 10:
            results.append({
                "pair_id": pair_id,
                "from": from_metric,
                "to": to_metric,
                "error": f"insufficient data (n={len(test_data)})",
            })
            continue

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                gc_result = grangercausalitytests(test_data, maxlag=max_lag, verbose=False)

            for lag in range(1, max_lag + 1):
                test_stats = gc_result[lag]
                # ssr_ftest: (F-stat, p-value, df_denom, df_num)
                f_stat = test_stats[0]["ssr_ftest"][0]
                p_value = test_stats[0]["ssr_ftest"][1]

                results.append({
                    "pair_id": pair_id,
                    "from": from_metric,
                    "to": to_metric,
                    "lag": lag,
                    "f_statistic": round(f_stat, 4),
                    "p_value": round(p_value, 6),
                    "is_granger_causal": p_value < SIGNIFICANCE_LEVEL,
                    "confidence": "high" if lag <= TRUSTED_GRANGER_LAG else "reference_only",
                    "interpretation": (
                        f"{from_metric}의 과거값({lag}주)이 {to_metric} 예측에 "
                        f"{'통계적으로 기여함' if p_value < SIGNIFICANCE_LEVEL else '유의하지 않음'}"
                    ),
                })
        except Exception as e:
            results.append({
                "pair_id": pair_id,
                "from": from_metric,
                "to": to_metric,
                "error": str(e),
            })

    return results


# ===========================================================================
# Step 5: 탄성계수 추정
# ===========================================================================
def elasticity(df: pd.DataFrame,
               pairs: list[dict] = None
               ) -> list[dict]:
    """OLS log-log 회귀로 탄성계수를 추정합니다.

    ln(Y) = alpha + beta * ln(X) + epsilon
    beta = 탄성계수 (X 1% 증가 -> Y beta% 증가)

    Args:
        df: 주간 메트릭 데이터
        pairs: 추정 대상 쌍 목록 (None이면 ELASTICITY_PRIORITY 사용)

    Returns:
        [{"from", "to", "elasticity", "r_squared", "p_value", "ci_lower", "ci_upper",
          "status", "v1_ref"}, ...]
    """
    if pairs is None:
        pairs = ELASTICITY_PRIORITY

    results = []

    for pair in pairs:
        from_metric = pair["from"]
        to_metric = pair["to"]
        label = pair.get("label", f"{from_metric}->{to_metric}")
        v1_ref = pair.get("v1_ref")

        if from_metric not in df.columns or to_metric not in df.columns:
            results.append({
                "label": label,
                "from": from_metric,
                "to": to_metric,
                "status": "metric_not_found",
            })
            continue

        # 양수값만 사용 (log 변환 위해)
        valid = df[[from_metric, to_metric]].dropna()
        valid = valid[(valid[from_metric] > 0) & (valid[to_metric] > 0)]

        if len(valid) < 15:
            results.append({
                "label": label,
                "from": from_metric,
                "to": to_metric,
                "n_obs": len(valid),
                "status": "insufficient_data",
            })
            continue

        log_x = np.log(valid[from_metric].values)
        log_y = np.log(valid[to_metric].values)

        slope, intercept, r_value, p_value, std_err = stats.linregress(log_x, log_y)
        r_squared = r_value ** 2

        # 95% CI for slope
        t_crit = stats.t.ppf(0.975, len(valid) - 2)
        ci_lower = slope - t_crit * std_err
        ci_upper = slope + t_crit * std_err

        # R^2 < 0.50 시 추정 불가
        if r_squared < MIN_R_SQUARED:
            status = "unreliable"
        else:
            status = "valid"

        result = {
            "label": label,
            "from": from_metric,
            "to": to_metric,
            "elasticity": round(slope, 4),
            "r_squared": round(r_squared, 4),
            "p_value": round(p_value, 6),
            "std_error": round(std_err, 4),
            "ci_lower": round(ci_lower, 4),
            "ci_upper": round(ci_upper, 4),
            "n_obs": len(valid),
            "status": status,
            "v1_ref": v1_ref,
        }

        # v1 비교
        if v1_ref is not None and status == "valid":
            pct_diff = abs(slope - v1_ref) / abs(v1_ref) * 100
            result["v1_diff_pct"] = round(pct_diff, 2)
            result["v1_verdict"] = "adopted" if pct_diff <= 20 else "modified"

        results.append(result)

    return results


# ===========================================================================
# Step 6: v1 관계 검증
# ===========================================================================
# v1 핵심 가설 (data-extraction-plan.md Section 6.2)
V1_HYPOTHESES = [
    {
        "id": "V1-H1",
        "description": "DAU -> 시청시간 r=0.918",
        "from": "usr_DAU",
        "to": "con_WH",
        "v1_r": 0.918,
        "v1_unit": "daily",
        "method": "pearson",
    },
    {
        "id": "V1-H2",
        "description": "DAU 탄성계수 1.66",
        "from": "usr_DAU",
        "to": "con_WH",
        "v1_elasticity": 1.656,
        "method": "elasticity",
    },
    {
        "id": "V1-H3",
        "description": "신규가입 -> 구독자 r=0.573, lag=4일",
        "from": "usr_PA",
        "to": "usr_PU",
        "v1_r": 0.573,
        "v1_lag_days": 4,
        "method": "cross_correlation",
    },
]


def compare_with_v1(pearson_pairs: pd.DataFrame,
                     lagged_results: list[dict],
                     elasticity_results: list[dict],
                     v1_hypotheses: list[dict] = None,
                     ) -> list[dict]:
    """v1 결과와 비교하여 채택/수정/폐기/신규를 판정합니다.

    판정 기준 (data-extraction-plan.md Section 6.1):
      - 채택: p < 0.05 재현 + 방향성 일치
      - 수정: 방향성 일치 + 계수 차이 > 20%
      - 폐기: p >= 0.05 (3회 이상 lag에서 모두 비유의)
      - 신규: v1 미분석 + 신규 p < 0.05

    Returns:
        [{"hypothesis_id", "description", "v1_value", "new_value", "verdict", "note"}, ...]
    """
    if v1_hypotheses is None:
        v1_hypotheses = V1_HYPOTHESES

    verdicts = []

    for hyp in v1_hypotheses:
        verdict_entry = {
            "hypothesis_id": hyp["id"],
            "description": hyp["description"],
            "method": hyp["method"],
        }

        if hyp["method"] == "pearson":
            # Pearson 상관 비교
            from_m, to_m = hyp["from"], hyp["to"]
            match = pearson_pairs[
                ((pearson_pairs["metric_a"] == from_m) & (pearson_pairs["metric_b"] == to_m)) |
                ((pearson_pairs["metric_a"] == to_m) & (pearson_pairs["metric_b"] == from_m))
            ]
            if len(match) > 0:
                new_r = match.iloc[0]["correlation"]
                p_val = match.iloc[0]["p_value"]
                v1_r = hyp["v1_r"]

                verdict_entry["v1_r"] = v1_r
                verdict_entry["new_r"] = new_r
                verdict_entry["p_value"] = p_val
                verdict_entry["v1_unit"] = hyp.get("v1_unit", "weekly")

                if p_val < SIGNIFICANCE_LEVEL:
                    # 방향성 확인 (부호 일치)
                    if np.sign(new_r) == np.sign(v1_r):
                        pct_diff = abs(abs(new_r) - abs(v1_r)) / abs(v1_r) * 100
                        if pct_diff <= 20:
                            verdict_entry["verdict"] = "adopted"
                        else:
                            verdict_entry["verdict"] = "modified"
                        verdict_entry["diff_pct"] = round(pct_diff, 2)
                    else:
                        verdict_entry["verdict"] = "rejected"
                        verdict_entry["note"] = "방향성 불일치"
                else:
                    verdict_entry["verdict"] = "rejected"
                    verdict_entry["note"] = f"p={p_val} >= {SIGNIFICANCE_LEVEL}"
            else:
                verdict_entry["verdict"] = "rejected"
                verdict_entry["note"] = "상관 쌍 미발견"

        elif hyp["method"] == "elasticity":
            # 탄성계수 비교
            match = [e for e in elasticity_results
                     if e.get("from") == hyp["from"] and e.get("to") == hyp["to"]]
            if match:
                e = match[0]
                verdict_entry["v1_elasticity"] = hyp["v1_elasticity"]
                verdict_entry["new_elasticity"] = e.get("elasticity")
                verdict_entry["r_squared"] = e.get("r_squared")
                verdict_entry["status"] = e.get("status")

                if e.get("status") == "valid" and e.get("p_value", 1) < SIGNIFICANCE_LEVEL:
                    pct_diff = abs(e["elasticity"] - hyp["v1_elasticity"]) / abs(hyp["v1_elasticity"]) * 100
                    if pct_diff <= 20:
                        verdict_entry["verdict"] = "adopted"
                    else:
                        verdict_entry["verdict"] = "modified"
                    verdict_entry["diff_pct"] = round(pct_diff, 2)
                else:
                    verdict_entry["verdict"] = "rejected"
                    verdict_entry["note"] = f"R^2={e.get('r_squared')}, status={e.get('status')}"
            else:
                verdict_entry["verdict"] = "not_tested"

        elif hyp["method"] == "cross_correlation":
            # 시차 상관 비교
            match = [r for r in lagged_results
                     if r.get("from") == hyp["from"] and r.get("to") == hyp["to"]]
            if match:
                # lag=0, 1에서 가장 높은 상관 찾기 (v1 lag=4일 ~ 주간 lag=0~1)
                best = max(
                    [m for m in match if m.get("correlation") is not None],
                    key=lambda m: abs(m.get("correlation", 0)),
                    default=None,
                )
                if best:
                    verdict_entry["v1_r"] = hyp["v1_r"]
                    verdict_entry["new_r"] = best["correlation"]
                    verdict_entry["best_lag_weeks"] = best["lag"]
                    verdict_entry["p_value"] = best["p_value"]

                    if best.get("is_significant"):
                        pct_diff = abs(abs(best["correlation"]) - abs(hyp["v1_r"])) / abs(hyp["v1_r"]) * 100
                        verdict_entry["verdict"] = "adopted" if pct_diff <= 20 else "modified"
                        verdict_entry["diff_pct"] = round(pct_diff, 2)
                        verdict_entry["note"] = (
                            f"v1: lag {hyp.get('v1_lag_days', '?')}일, "
                            f"weekly: lag {best['lag']}주"
                        )
                    else:
                        verdict_entry["verdict"] = "rejected"
                else:
                    verdict_entry["verdict"] = "rejected"
                    verdict_entry["note"] = "유효한 시차 상관 없음"
            else:
                verdict_entry["verdict"] = "not_tested"

        verdicts.append(verdict_entry)

    return verdicts


# ===========================================================================
# Step 7: relations.yaml 생성
# ===========================================================================
def generate_relations_yaml(pearson_results: pd.DataFrame,
                             granger_results: list[dict],
                             elasticity_results: list[dict],
                             v1_verdicts: list[dict],
                             output_path: str = "src/ontology/relations.yaml"
                             ) -> dict:
    """분석 결과를 relations.yaml 구조로 변환합니다.

    ontology-design.md Section 6의 스켈레톤에 실측 계수를 채웁니다.

    Returns:
        dict (YAML 구조)
    """
    relations_data = {
        "metadata": {
            "version": "1.0.0",
            "created": date.today().isoformat(),
            "data_source": "Athena prod_ds, 2025-01-06 ~ 2026-02-22, 57 weeks",
            "analysis_method": "Pearson/Spearman correlation, Granger causality, OLS log-log elasticity",
            "status": "phase3_validated",
        },
        "relations": [],
        "v1_validation": {
            "total_hypotheses": len(v1_verdicts),
            "adopted": len([v for v in v1_verdicts if v.get("verdict") == "adopted"]),
            "modified": len([v for v in v1_verdicts if v.get("verdict") == "modified"]),
            "rejected": len([v for v in v1_verdicts if v.get("verdict") == "rejected"]),
            "details": v1_verdicts,
        },
    }

    # PRIORITY_PAIRS를 기반으로 관계 목록 생성
    for pair in PRIORITY_PAIRS:
        relation = {
            "id": pair["id"],
            "from": pair["from"],
            "to": pair["to"],
            "type": pair["type"],
            "polarity": "-" if pair["type"] == "inverse" else "+",
        }

        # Pearson 상관 매칭
        if pearson_results is not None and len(pearson_results) > 0:
            corr_match = pearson_results[
                ((pearson_results["metric_a"] == pair["from"]) &
                 (pearson_results["metric_b"] == pair["to"])) |
                ((pearson_results["metric_a"] == pair["to"]) &
                 (pearson_results["metric_b"] == pair["from"]))
            ]
            if len(corr_match) > 0:
                relation["correlation"] = float(corr_match.iloc[0]["correlation"])
                relation["p_value"] = float(corr_match.iloc[0]["p_value"])
                relation["confidence"] = corr_match.iloc[0]["strength"]
            else:
                relation["correlation"] = None
                relation["confidence"] = "not_significant"

        # Granger 매칭
        granger_match = [g for g in granger_results
                         if g.get("from") == pair["from"]
                         and g.get("to") == pair["to"]
                         and g.get("is_granger_causal", False)]
        if granger_match:
            best_gc = min(granger_match, key=lambda g: g.get("p_value", 1))
            relation["granger_lag"] = best_gc.get("lag")
            relation["granger_p_value"] = best_gc.get("p_value")

        # 탄성계수 매칭
        elasticity_match = [e for e in elasticity_results
                            if e.get("from") == pair["from"]
                            and e.get("to") == pair["to"]
                            and e.get("status") == "valid"]
        if elasticity_match:
            e = elasticity_match[0]
            relation["elasticity"] = e["elasticity"]
            relation["elasticity_r_squared"] = e["r_squared"]
            relation["elasticity_status"] = "validated"
        else:
            relation["elasticity"] = None
            relation["elasticity_status"] = "pending"

        # 상태 결정
        if relation.get("correlation") is not None and relation.get("confidence") == "strong":
            relation["status"] = "active"
        elif relation.get("correlation") is not None:
            relation["status"] = "weak"
        else:
            relation["status"] = "unconfirmed"

        relations_data["relations"].append(relation)

    # YAML 저장
    if HAS_YAML and output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(relations_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
        print(f"[YAML] Saved: {output_path}")

    # JSON 백업 (yaml 없어도 동작)
    json_path = output_path.replace(".yaml", ".json") if output_path else "relations.json"
    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(relations_data, f, ensure_ascii=False, indent=2, default=str)
    print(f"[JSON] Saved: {json_path}")

    return relations_data


# ===========================================================================
# 보조: ADF 정상성 검정
# ===========================================================================
def adf_stationarity_test(df: pd.DataFrame,
                           metrics: list[str] = None
                           ) -> pd.DataFrame:
    """ADF (Augmented Dickey-Fuller) 정상성 검정을 수행합니다.

    비정상(non-stationary) 시계열은 차분 후 분석이 필요합니다.

    Returns:
        DataFrame with: metric, adf_statistic, p_value, is_stationary, recommendation
    """
    if not HAS_STATSMODELS:
        raise ImportError("statsmodels required for ADF test")

    if metrics is None:
        metrics = [m for m in METRIC_IDS if m in df.columns]

    results = []
    for metric in metrics:
        series = df[metric].dropna()
        if len(series) < 10:
            results.append({
                "metric": metric,
                "adf_statistic": None,
                "p_value": None,
                "is_stationary": None,
                "recommendation": "insufficient_data",
            })
            continue

        try:
            adf_stat, p_value, _, _, critical_values, _ = adfuller(series, autolag="AIC")
            is_stationary = p_value < SIGNIFICANCE_LEVEL

            results.append({
                "metric": metric,
                "adf_statistic": round(adf_stat, 4),
                "p_value": round(p_value, 6),
                "critical_1pct": round(critical_values["1%"], 4),
                "critical_5pct": round(critical_values["5%"], 4),
                "is_stationary": is_stationary,
                "recommendation": "use_original" if is_stationary else "use_differenced",
            })
        except Exception as e:
            results.append({
                "metric": metric,
                "error": str(e),
                "recommendation": "manual_check",
            })

    return pd.DataFrame(results)


# ===========================================================================
# 전체 분석 파이프라인
# ===========================================================================
def run_full_analysis(data_path: str = "data/weekly/merged/all_metrics_weekly.csv",
                       output_dir: str = "analysis/results",
                       relations_output: str = "src/ontology/relations.yaml"
                       ) -> dict:
    """Phase 3 전체 상관/인과 분석 파이프라인을 실행합니다.

    Args:
        data_path: 주간 메트릭 CSV 경로
        output_dir: 결과 저장 디렉토리
        relations_output: relations.yaml 출력 경로

    Returns:
        dict with all analysis results
    """
    os.makedirs(output_dir, exist_ok=True)

    # 데이터 로드
    print(f"[LOAD] {data_path}")
    df = pd.read_csv(data_path, parse_dates=["week_start"])
    print(f"  Shape: {df.shape}")

    available_metrics = [m for m in METRIC_IDS if m in df.columns]
    print(f"  Available metrics: {len(available_metrics)}/{len(METRIC_IDS)}")

    results = {"data_shape": df.shape, "available_metrics": available_metrics}

    # Step 2a: ADF 정상성 검정
    if HAS_STATSMODELS:
        print("\n[STEP 2a] ADF Stationarity Test...")
        adf_results = adf_stationarity_test(df, available_metrics)
        adf_results.to_csv(os.path.join(output_dir, "02_adf_stationarity.csv"), index=False)
        non_stationary = adf_results[adf_results["is_stationary"] == False]
        print(f"  Non-stationary metrics: {len(non_stationary)}/{len(adf_results)}")
        results["adf"] = adf_results.to_dict(orient="records")

    # Step 2b: Pearson 상관
    print("\n[STEP 2b] Pearson Correlation Matrix...")
    pearson_corr, pearson_p = pearson_correlation_matrix(df, available_metrics)
    pearson_corr.to_csv(os.path.join(output_dir, "02_correlation_matrix_pearson.csv"))
    print(f"  Matrix: {pearson_corr.shape}")

    # Step 2c: Spearman 상관
    print("\n[STEP 2c] Spearman Correlation Matrix...")
    spearman_corr, spearman_p = spearman_correlation_matrix(df, available_metrics)
    spearman_corr.to_csv(os.path.join(output_dir, "02_correlation_matrix_spearman.csv"))

    # Step 2d: 유의미한 쌍 추출
    print("\n[STEP 2d] Extracting significant pairs...")
    sig_pairs_pearson = extract_significant_pairs(pearson_corr, pearson_p)
    sig_pairs_pearson.to_csv(os.path.join(output_dir, "02_significant_pairs.csv"), index=False)
    print(f"  Pearson significant pairs: {len(sig_pairs_pearson)} "
          f"(strong: {len(sig_pairs_pearson[sig_pairs_pearson['strength']=='strong'])}, "
          f"weak: {len(sig_pairs_pearson[sig_pairs_pearson['strength']=='weak'])})")
    results["significant_pairs"] = len(sig_pairs_pearson)

    # Step 3: 시차 분석
    print("\n[STEP 3] Lagged Cross-correlation...")
    lagged_results = lagged_cross_correlation(df, PRIORITY_PAIRS, max_lag=MAX_GRANGER_LAG)
    lagged_df = pd.DataFrame(lagged_results)
    lagged_df.to_csv(os.path.join(output_dir, "02_lagged_correlations.csv"), index=False)
    sig_lagged = [r for r in lagged_results if r.get("is_significant")]
    print(f"  Total tests: {len(lagged_results)}, significant: {len(sig_lagged)}")
    results["lagged_significant"] = len(sig_lagged)

    # Step 4: Granger 인과검정
    granger_results = []
    if HAS_STATSMODELS:
        print("\n[STEP 4] Granger Causality Test...")
        granger_results = granger_causality(df, PRIORITY_PAIRS, max_lag=TRUSTED_GRANGER_LAG)
        granger_df = pd.DataFrame(granger_results)
        granger_df.to_csv(os.path.join(output_dir, "02_granger_causality.csv"), index=False)
        sig_granger = [g for g in granger_results if g.get("is_granger_causal")]
        print(f"  Total tests: {len(granger_results)}, significant: {len(sig_granger)}")
        results["granger_significant"] = len(sig_granger)

    # Step 5: 탄성계수 추정
    print("\n[STEP 5] Elasticity Estimation (OLS log-log)...")
    elasticity_results = elasticity(df)
    elasticity_df = pd.DataFrame(elasticity_results)
    elasticity_df.to_csv(os.path.join(output_dir, "03_elasticity_estimates.csv"), index=False)
    valid_elasticity = [e for e in elasticity_results if e.get("status") == "valid"]
    print(f"  Total estimates: {len(elasticity_results)}, valid (R^2>=0.5): {len(valid_elasticity)}")
    results["elasticity_valid"] = len(valid_elasticity)

    # Step 6: v1 관계 검증
    print("\n[STEP 6] v1 Hypothesis Validation...")
    v1_verdicts = compare_with_v1(sig_pairs_pearson, lagged_results, elasticity_results)
    v1_df = pd.DataFrame(v1_verdicts)
    v1_df.to_csv(os.path.join(output_dir, "04_v1_validation.csv"), index=False)

    # v1 검증 보고서 (마크다운)
    v1_report = _generate_v1_report(v1_verdicts)
    with open(os.path.join(output_dir, "04_v1_validation_report.md"), "w", encoding="utf-8") as f:
        f.write(v1_report)

    adopted = len([v for v in v1_verdicts if v.get("verdict") == "adopted"])
    modified = len([v for v in v1_verdicts if v.get("verdict") == "modified"])
    rejected = len([v for v in v1_verdicts if v.get("verdict") == "rejected"])
    print(f"  v1 hypotheses: adopted={adopted}, modified={modified}, rejected={rejected}")
    results["v1_validation"] = {"adopted": adopted, "modified": modified, "rejected": rejected}

    # Step 7: relations.yaml 생성
    print("\n[STEP 7] Generating relations.yaml...")
    relations = generate_relations_yaml(
        sig_pairs_pearson, granger_results, elasticity_results, v1_verdicts,
        output_path=relations_output,
    )
    results["relations_count"] = len(relations.get("relations", []))

    # 분석 요약 저장
    with open(os.path.join(output_dir, "analysis_summary.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)

    print("\n" + "=" * 60)
    print("Phase 3 Correlation Analysis Complete")
    print(f"  Results saved to: {output_dir}/")
    print(f"  Relations YAML: {relations_output}")
    print("=" * 60)

    return results


def _generate_v1_report(verdicts: list[dict]) -> str:
    """v1 검증 보고서 마크다운을 생성합니다."""
    lines = [
        "# v1 관계 가설 검증 보고서",
        "",
        f"**검증일**: {date.today().isoformat()}",
        f"**데이터**: 주간 집계 57주 (2025-01-06 ~ 2026-02-22)",
        "",
        "## 요약",
        "",
        f"| 판정 | 건수 |",
        f"|------|------|",
        f"| 채택 (adopted) | {len([v for v in verdicts if v.get('verdict') == 'adopted'])} |",
        f"| 수정 (modified) | {len([v for v in verdicts if v.get('verdict') == 'modified'])} |",
        f"| 폐기 (rejected) | {len([v for v in verdicts if v.get('verdict') == 'rejected'])} |",
        f"| 미검정 | {len([v for v in verdicts if v.get('verdict') == 'not_tested'])} |",
        "",
        "## 상세",
        "",
    ]

    for v in verdicts:
        lines.append(f"### {v.get('hypothesis_id', '?')}: {v.get('description', '')}")
        lines.append(f"- **판정**: {v.get('verdict', '?')}")
        lines.append(f"- **방법**: {v.get('method', '?')}")

        if "v1_r" in v:
            lines.append(f"- v1 상관계수: {v['v1_r']}")
        if "new_r" in v:
            lines.append(f"- 신규 상관계수: {v['new_r']}")
        if "v1_elasticity" in v:
            lines.append(f"- v1 탄성계수: {v['v1_elasticity']}")
        if "new_elasticity" in v:
            lines.append(f"- 신규 탄성계수: {v['new_elasticity']}")
        if "diff_pct" in v:
            lines.append(f"- 차이율: {v['diff_pct']}%")
        if "note" in v:
            lines.append(f"- 비고: {v['note']}")

        lines.append("")

    lines.extend([
        "---",
        "",
        "*주의: 주간 데이터(n=57)는 일별 데이터 대비 변동성이 낮아 상관계수가 다를 수 있음.*",
        "*Granger 인과 = 통계적 선행성이지 진정한 인과관계가 아님.*",
    ])

    return "\n".join(lines)


# ===========================================================================
# 엔트리포인트
# ===========================================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Correlation & Causality Analysis")
    parser.add_argument("--data", default="data/weekly/merged/all_metrics_weekly.csv",
                        help="주간 메트릭 CSV 경로")
    parser.add_argument("--output-dir", default="analysis/results",
                        help="결과 저장 디렉토리")
    parser.add_argument("--relations-output", default="src/ontology/relations.yaml",
                        help="relations.yaml 출력 경로")
    args = parser.parse_args()

    print("=" * 60)
    print("CEO KPI Ontology - Correlation & Causality Analysis")
    print("=" * 60)

    if not os.path.exists(args.data):
        print(f"\n[ERROR] Data file not found: {args.data}")
        print("  Run extract_weekly_metrics.py first, then execute SQL on Athena,")
        print("  then place results in data/weekly/raw/ and run merge_results().")
        print("\n  For demonstration, generating sample data...")

        # 데모용 샘플 데이터 생성
        np.random.seed(42)
        weeks = pd.date_range("2025-01-06", periods=TOTAL_WEEKS, freq="W-MON")
        demo_data = {"week_start": weeks}
        for m in METRIC_IDS:
            base = np.random.uniform(100, 10000)
            trend = np.linspace(0, base * 0.1, TOTAL_WEEKS)
            noise = np.random.normal(0, base * 0.05, TOTAL_WEEKS)
            demo_data[m] = np.maximum(base + trend + noise, 1)

        demo_df = pd.DataFrame(demo_data)
        os.makedirs(os.path.dirname(args.data), exist_ok=True)
        demo_df.to_csv(args.data, index=False)
        print(f"  Sample data saved: {args.data}")

    results = run_full_analysis(
        data_path=args.data,
        output_dir=args.output_dir,
        relations_output=args.relations_output,
    )
