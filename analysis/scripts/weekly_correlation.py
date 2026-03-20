"""
Weekly Correlation Analysis
- traffic_weekly.csv 저장
- viewing_wh_weekly.csv 저장
- subscriber + traffic + viewing_wh 병합 후 상관분석
- 결과를 correlation_results.json에 저장
"""

import csv
import json
import math
import os

BASE = r"C:\Users\user\Desktop\프로젝트\ceo-kpi-ontology\analysis\results\weekly"

# ============================================================
# 작업 1: traffic_weekly.csv
# ============================================================
traffic_data = [
    ("2025-01-06", 1981103, 4862087, 40.75),
    ("2025-01-13", 1919202, 4528922, 42.38),
    ("2025-01-20", 1921847, 4553339, 42.21),
    ("2025-01-27", 1955900, 4777253, 40.94),
    ("2025-02-03", 1941650, 4751323, 40.87),
    ("2025-02-10", 1873488, 4533812, 41.32),
    ("2025-02-17", 1846343, 4494413, 41.08),
    ("2025-02-24", 1827097, 4356471, 41.94),
    ("2025-03-03", 1793912, 4189497, 42.82),
    ("2025-03-10", 1868316, 4145786, 45.07),
    ("2025-03-17", 1862987, 4369675, 42.63),
    ("2025-03-24", 2074899, 4546074, 45.64),
    ("2025-03-31", 1886396, 4124677, 45.73),
    ("2025-04-07", 2018869, 4399141, 45.89),
    ("2025-04-14", 2047943, 4270848, 47.95),
    ("2025-04-21", 2046554, 4223560, 48.46),
    ("2025-04-28", 2114157, 4405085, 47.99),
    ("2025-05-05", 2124091, 4394338, 48.34),
    ("2025-05-12", 2045052, 4267878, 47.92),
    ("2025-05-19", 2010507, 4094512, 49.10),
    ("2025-05-26", 2061610, 4253346, 48.47),
    ("2025-06-02", 2125155, 4461914, 47.63),
    ("2025-06-09", 2066066, 4308434, 47.95),
    ("2025-06-16", 2258361, 5264159, 42.90),
    ("2025-06-23", 2210700, 4909640, 45.03),
    ("2025-06-30", 2171660, 4607276, 47.14),
    ("2025-07-07", 2110332, 4620272, 45.68),
    ("2025-07-14", 2064856, 4666309, 44.25),
    ("2025-07-21", 2257071, 4719280, 47.83),
    ("2025-07-28", 2230056, 4678796, 47.66),
    ("2025-08-04", 2261753, 4682617, 48.30),
    ("2025-08-11", 2228582, 4565361, 48.82),
    ("2025-08-18", 2195434, 4438345, 49.47),
    ("2025-08-25", 2178648, 4459634, 48.85),
    ("2025-09-01", 2083365, 4297482, 48.48),
    ("2025-09-08", 2019270, 4122437, 48.98),
    ("2025-09-15", 2081027, 4393966, 47.36),
    ("2025-09-22", 2085788, 4575257, 45.59),
    ("2025-09-29", 2054361, 4694707, 43.76),
    ("2025-10-06", 2170574, 4813534, 45.09),
    ("2025-10-13", 2227821, 4833149, 46.09),
    ("2025-10-20", 2317880, 4953205, 46.80),
    ("2025-10-27", 2334222, 5099060, 45.78),
    ("2025-11-03", 2085096, 4743824, 43.95),
    ("2025-11-10", 2131101, 4762732, 44.75),
    ("2025-11-17", 2181921, 4971737, 43.89),
    ("2025-11-24", 2153568, 4827556, 44.61),
    ("2025-12-01", 2188082, 5044478, 43.38),
    ("2025-12-08", 2040557, 4593894, 44.42),
    ("2025-12-15", 1987161, 4597318, 43.22),
    ("2025-12-22", 1946654, 4547050, 42.81),
    ("2025-12-29", 1993168, 4776407, 41.73),
    ("2026-01-05", 1994979, 4775949, 41.77),
    ("2026-01-12", 2036501, 4885682, 41.68),
    ("2026-01-19", 2016970, 4774277, 42.25),
    ("2026-01-26", 1912034, 4465309, 42.82),
    ("2026-02-02", 1959859, 4611856, 42.50),
    ("2026-02-09", 1878556, 4395346, 42.74),
    ("2026-02-16", 1871775, 4435808, 42.20),
]

traffic_path = os.path.join(BASE, "traffic_weekly.csv")
with open(traffic_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["week_start", "usr_DAU", "usr_WAU", "stickiness"])
    for row in traffic_data:
        writer.writerow(row)
print(f"[OK] traffic_weekly.csv saved ({len(traffic_data)} rows)")

# ============================================================
# 작업 2: viewing_wh_weekly.csv
# ============================================================
viewing_data = [
    ("2025-01-06", 24939027), ("2025-01-13", 24816482), ("2025-01-20", 23616639),
    ("2025-01-27", 25853310), ("2025-02-03", 25082061), ("2025-02-10", 24275963),
    ("2025-02-17", 23947418), ("2025-02-24", 22734212), ("2025-03-03", 23564585),
    ("2025-03-10", 24518437), ("2025-03-17", 23381827), ("2025-03-24", 26082874),
    ("2025-03-31", 23428273), ("2025-04-07", 25998565), ("2025-04-14", 27757737),
    ("2025-04-21", 27279414), ("2025-04-28", 28468839), ("2025-05-05", 30407607),
    ("2025-05-12", 27429522), ("2025-05-19", 26361249), ("2025-05-26", 25905783),
    ("2025-06-02", 28041821), ("2025-06-09", 26253558), ("2025-06-16", 28087113),
    ("2025-06-23", 26737695), ("2025-06-30", 28134223), ("2025-07-07", 26359641),
    ("2025-07-14", 25994009), ("2025-07-21", 29480334), ("2025-07-28", 29387516),
    ("2025-08-04", 29924854), ("2025-08-11", 29842937), ("2025-08-18", 28382700),
    ("2025-08-25", 27644743), ("2025-09-01", 25698218), ("2025-09-08", 24631488),
    ("2025-09-15", 25383532), ("2025-09-22", 24408643), ("2025-09-29", 24298326),
    ("2025-10-06", 29020994), ("2025-10-13", 27409732), ("2025-10-20", 30385027),
    ("2025-10-27", 29645758), ("2025-11-03", 26764752), ("2025-11-10", 27129456),
    ("2025-11-17", 26759939), ("2025-11-24", 26136203), ("2025-12-01", 25948300),
    ("2025-12-08", 23600838), ("2025-12-15", 22676209), ("2025-12-22", 22584473),
    ("2025-12-29", 23858067), ("2026-01-05", 23700602), ("2026-01-12", 24218139),
    ("2026-01-19", 24293002), ("2026-01-26", 23305135), ("2026-02-02", 23593974),
    ("2026-02-09", 22078959), ("2026-02-16", 22797750),
]

viewing_path = os.path.join(BASE, "viewing_wh_weekly.csv")
with open(viewing_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["week_start", "con_WH"])
    for row in viewing_data:
        writer.writerow(row)
print(f"[OK] viewing_wh_weekly.csv saved ({len(viewing_data)} rows)")

# ============================================================
# 작업 3: 상관분석
# ============================================================

# --- Load subscriber data ---
subscriber = {}
sub_path = os.path.join(BASE, "subscriber_weekly.csv")
with open(sub_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    for row in reader:
        ws = row["week_start"]
        subscriber[ws] = {
            "usr_PU": float(row["usr_PU"]),
            "usr_PA": float(row["usr_PA"]),
            "usr_PC": float(row["usr_PC"]),
            "usr_PCR": float(row["usr_PCR"]),
            "usr_NRS": float(row["usr_NRS"]),
        }

# --- Build traffic dict ---
traffic_dict = {}
for ws, dau, wau, stick in traffic_data:
    traffic_dict[ws] = {
        "usr_DAU": float(dau),
        "usr_WAU": float(wau),
        "stickiness": float(stick),
    }

# --- Build viewing dict ---
viewing_dict = {}
for ws, wh in viewing_data:
    viewing_dict[ws] = {"con_WH": float(wh)}

# --- Merge on week_start ---
common_weeks = sorted(set(subscriber.keys()) & set(traffic_dict.keys()) & set(viewing_dict.keys()))
print(f"\n[MERGE] Common weeks: {len(common_weeks)}")

merged = []
for ws in common_weeks:
    row = {"week_start": ws}
    row.update(subscriber[ws])
    row.update(traffic_dict[ws])
    row.update(viewing_dict[ws])
    merged.append(row)

# --- Helper functions ---
def mean(vals):
    return sum(vals) / len(vals)

def pearson_r(x, y):
    """Pearson correlation coefficient"""
    n = len(x)
    mx, my = mean(x), mean(y)
    num = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y))
    den_x = math.sqrt(sum((xi - mx) ** 2 for xi in x))
    den_y = math.sqrt(sum((yi - my) ** 2 for yi in y))
    if den_x == 0 or den_y == 0:
        return 0.0
    return num / (den_x * den_y)

def t_stat_r(r, n):
    """t-statistic for Pearson r"""
    if abs(r) >= 1.0:
        return float("inf")
    return r * math.sqrt((n - 2) / (1 - r * r))

def p_value_approx(t, df):
    """Approximate two-tailed p-value using normal approximation for large df"""
    # For df >= 30, t-distribution ~ normal
    # Using logistic approximation of normal CDF
    z = abs(t)
    # More accurate approximation using math.erfc
    p = math.erfc(z / math.sqrt(2))
    return p

def ols_log_log(x, y):
    """Log-log OLS regression: log(y) = a + b*log(x), returns (b=elasticity, a=intercept, r2)"""
    lx = [math.log(xi) for xi in x]
    ly = [math.log(yi) for yi in y]
    n = len(lx)
    mx, my = mean(lx), mean(ly)
    ss_xy = sum((lxi - mx) * (lyi - my) for lxi, lyi in zip(lx, ly))
    ss_xx = sum((lxi - mx) ** 2 for lxi in lx)
    if ss_xx == 0:
        return 0.0, 0.0, 0.0
    b = ss_xy / ss_xx
    a = my - b * mx
    # R-squared
    ss_tot = sum((lyi - my) ** 2 for lyi in ly)
    ss_res = sum((lyi - a - b * lxi) ** 2 for lxi, lyi in zip(lx, ly))
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    # Standard error of b
    if n > 2 and ss_xx > 0:
        mse = ss_res / (n - 2)
        se_b = math.sqrt(mse / ss_xx)
    else:
        se_b = 0.0
    return b, a, r2, se_b

def extract_col(data, col):
    return [row[col] for row in data]


# ============================================================
# 3-1: Pearson Correlations
# ============================================================
pairs = [
    ("usr_DAU", "con_WH"),
    ("usr_PA", "usr_PU"),
    ("usr_PC", "usr_PU"),
    ("usr_PU", "usr_DAU"),
    ("con_WH", "usr_PC"),
    ("stickiness", "usr_PCR"),
]

n = len(merged)
print(f"\n{'='*60}")
print(f"Pearson Correlation Analysis (n={n})")
print(f"{'='*60}")
print(f"{'Pair':<25} {'r':>8} {'t-stat':>10} {'p-value':>12} {'Strength':<15}")
print(f"{'-'*70}")

corr_results = []
for col_a, col_b in pairs:
    x = extract_col(merged, col_a)
    y = extract_col(merged, col_b)
    r = pearson_r(x, y)
    t = t_stat_r(r, n)
    p = p_value_approx(t, n - 2)

    # Effect size interpretation
    abs_r = abs(r)
    if abs_r >= 0.7:
        strength = "Strong"
    elif abs_r >= 0.4:
        strength = "Moderate"
    elif abs_r >= 0.2:
        strength = "Weak"
    else:
        strength = "Negligible"

    direction = "positive" if r > 0 else "negative"
    sig = "***" if p < 0.001 else ("**" if p < 0.01 else ("*" if p < 0.05 else "n.s."))

    print(f"{col_a} <-> {col_b:<10} {r:>8.4f} {t:>10.3f} {p:>12.6f} {strength} {sig}")

    corr_results.append({
        "pair": [col_a, col_b],
        "pearson_r": round(r, 4),
        "t_statistic": round(t, 3),
        "p_value_approx": round(p, 6),
        "strength": strength,
        "direction": direction,
        "significant_at_005": p < 0.05,
    })

# ============================================================
# 3-2: Elasticity (log-log OLS)
# ============================================================
print(f"\n{'='*60}")
print(f"Elasticity Analysis (log-log OLS)")
print(f"{'='*60}")

elasticity_pairs = [
    ("usr_DAU", "con_WH"),
]

elasticity_results = []
for x_col, y_col in elasticity_pairs:
    x = extract_col(merged, x_col)
    y = extract_col(merged, y_col)
    b, a, r2, se_b = ols_log_log(x, y)
    ci_lo = b - 1.96 * se_b
    ci_hi = b + 1.96 * se_b

    print(f"\nlog({y_col}) = {a:.4f} + {b:.4f} * log({x_col})")
    print(f"  Elasticity (beta): {b:.4f}")
    print(f"  95% CI: [{ci_lo:.4f}, {ci_hi:.4f}]")
    print(f"  R-squared: {r2:.4f}")
    print(f"  SE(beta): {se_b:.4f}")
    print(f"  Interpretation: 1% increase in {x_col} -> {b:.2f}% change in {y_col}")

    elasticity_results.append({
        "x": x_col,
        "y": y_col,
        "elasticity_beta": round(b, 4),
        "intercept": round(a, 4),
        "r_squared": round(r2, 4),
        "se_beta": round(se_b, 4),
        "ci_95": [round(ci_lo, 4), round(ci_hi, 4)],
    })

# ============================================================
# Full correlation matrix (numeric columns)
# ============================================================
numeric_cols = ["usr_PU", "usr_PA", "usr_PC", "usr_PCR", "usr_NRS",
                "usr_DAU", "usr_WAU", "stickiness", "con_WH"]

print(f"\n{'='*60}")
print(f"Full Correlation Matrix")
print(f"{'='*60}")

matrix = {}
for i, col_a in enumerate(numeric_cols):
    for j, col_b in enumerate(numeric_cols):
        if j >= i:
            x = extract_col(merged, col_a)
            y = extract_col(merged, col_b)
            r = pearson_r(x, y)
            matrix[f"{col_a}__{col_b}"] = round(r, 4)

# Print matrix header
header = f"{'':>12}" + "".join(f"{c:>12}" for c in numeric_cols)
print(header)
for col_a in numeric_cols:
    row_str = f"{col_a:>12}"
    for col_b in numeric_cols:
        key1 = f"{col_a}__{col_b}"
        key2 = f"{col_b}__{col_a}"
        r = matrix.get(key1, matrix.get(key2, 0))
        row_str += f"{r:>12.4f}"
    print(row_str)

# High correlation pairs (|r| > 0.7, excluding self)
print(f"\nHigh correlation pairs (|r| > 0.7):")
high_corr = []
for key, r in matrix.items():
    cols = key.split("__")
    if cols[0] != cols[1] and abs(r) > 0.7:
        print(f"  {cols[0]} <-> {cols[1]}: r={r:.4f}")
        high_corr.append({"pair": cols, "r": r})

# ============================================================
# Save results
# ============================================================
results = {
    "metadata": {
        "analysis_date": "2026-03-20",
        "n_weeks": n,
        "week_range": [common_weeks[0], common_weeks[-1]],
        "data_sources": [
            "subscriber_weekly.csv",
            "traffic_weekly.csv",
            "viewing_wh_weekly.csv",
        ],
    },
    "pearson_correlations": corr_results,
    "elasticity_log_log_ols": elasticity_results,
    "full_correlation_matrix": {
        "columns": numeric_cols,
        "values": matrix,
    },
    "high_correlation_pairs": high_corr,
}

result_path = os.path.join(BASE, "correlation_results.json")
with open(result_path, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\n[OK] correlation_results.json saved")
print(f"\nAll files saved to: {BASE}")
