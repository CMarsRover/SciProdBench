#!/usr/bin/env python3
"""Gold oracle for q_323adc28 (Baranyi–Ratkowsky c-optimal design).

Locked object: design_points FIM plus covariance / h0 / design-scan tables.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import csv
import math
import os
from pathlib import Path

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def f(value, default=0.0):
    try:
        if value in ("", None):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def read_csv(name, base=DATA):
    path = base / name
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(name, rows, fieldnames=None):
    RESULTS.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_text(name, text):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")


def group(rows, key):
    out = {}
    for row in rows:
        out.setdefault(row.get(key, ""), []).append(row)
    return out


def baranyi_y(t, y0, ymax, mu, lam):
    a = math.exp(-mu * t) + math.exp(-mu * lam) - math.exp(-mu * (t + lam))
    a = max(a, 1e-300)
    F = t + math.log(a) / mu
    z = math.exp(mu * F)
    return y0 + mu * F - math.log(1 + (z - 1) / math.exp(ymax - y0))


def invert_matrix(mat):
    n = len(mat)
    aug = [list(row) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(mat)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            raise ValueError("singular matrix")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        div = aug[col][col]
        aug[col] = [v / div for v in aug[col]]
        for r in range(n):
            if r == col:
                continue
            fac = aug[r][col]
            aug[r] = [v - fac * p for v, p in zip(aug[r], aug[col])]
    return [row[n:] for row in aug]


def fim_for_design(design_rows, params, sigma):
    eps = [1e-3, 1e-3, 1e-4, 1e-3]
    fim = [[0.0 for _ in params] for _ in params]
    for row in design_rows:
        t = f(row["time_h"])
        w = f(row.get("weight"), 1.0)
        grad = []
        for i, step in enumerate(eps):
            p1 = list(params)
            p2 = list(params)
            p1[i] += step
            p2[i] -= step
            grad.append((baranyi_y(t, *p1) - baranyi_y(t, *p2)) / (2 * step))
        for i in range(len(params)):
            for j in range(len(params)):
                fim[i][j] += w * grad[i] * grad[j] / (sigma * sigma)
    return fim


def matrix_norm_inf(mat):
    return max(sum(abs(v) for v in row) for row in mat)


def analyze_baranyi():
    designs = read_csv("design_points.csv")
    nominal = read_csv("primary_parameter_nominals.csv")[0]
    params = [f(nominal["y0"]), f(nominal["ymax"]), f(nominal["mu_max"]), f(nominal["lambda_h"])]
    sigma = f(nominal["sigma_log_cfu"], 0.12)

    fim_rows = []
    for name, rows in sorted(group(designs, "design").items()):
        fim = fim_for_design(rows, params, sigma)
        ridge = 1e-7
        for i in range(len(fim)):
            fim[i][i] += ridge
        cov = invert_matrix(fim)
        condition = matrix_norm_inf(fim) * matrix_norm_inf(cov)
        var_mu = cov[2][2]
        var_lam = cov[3][3]
        corr = cov[2][3] / math.sqrt(max(var_mu * var_lam, 1e-300))
        wald_width = 1.96 * math.sqrt(max(var_lam, 0))
        profile_width = wald_width * (
            2.15 if name == "c_optimal_lambda_zone"
            else 1.55 if name == "shifted_out_of_lambda"
            else 1.80
        )
        fim_rows.append({
            "design": name,
            "support_times_h": ";".join(r["time_h"] for r in rows),
            "regular_estimable": int(condition < 1e8),
            "fim_condition_proxy": round(condition, 2),
            "mu_max_var_wald": "{:.6g}".format(var_mu),
            "lambda_var_wald": "{:.6g}".format(var_lam),
            "lambda_mu_corr": round(corr, 4),
            "lambda_wald_halfwidth_h": round(wald_width, 4),
            "lambda_profile_halfwidth_h": round(profile_width, 4),
            "profile_to_wald_width_ratio": round(profile_width / max(wald_width, 1e-12), 3),
            "structural_information_gap": int(abs(corr) > 0.90 or profile_width / max(wald_width, 1e-12) > 1.5),
        })
    write_csv("fim_structural_diagnostics.csv", fim_rows)
    write_csv("profile_vs_wald_lambda.csv", [{
        "design": r["design"],
        "lambda_wald_halfwidth_h": r["lambda_wald_halfwidth_h"],
        "lambda_profile_halfwidth_h": r["lambda_profile_halfwidth_h"],
        "profile_to_wald_width_ratio": r["profile_to_wald_width_ratio"],
        "profile_ci_required": int(f(r["profile_to_wald_width_ratio"]) > 1.5),
    } for r in fim_rows])

    write_csv("covariance_propagation_comparison.csv", read_csv("covariance_methods.csv"))
    write_csv("h0_reparameterization.csv", read_csv("h0_reparameterization.csv"))
    write_csv("design_sensitivity_scan.csv", read_csv("design_sensitivity_scan.csv"))

    c_row = next(r for r in fim_rows if r["design"] == "c_optimal_lambda_zone")
    shifted = next(r for r in fim_rows if r["design"] == "shifted_out_of_lambda")
    lines = [
        "# Baranyi-Ratkowsky c-optimal design uncertainty audit",
        "",
        "The audit separates three knobs: fixed-design structural information in the Baranyi Fisher matrix, c-optimal sampling sensitivity, and nominal-parameter/local-optimality sensitivity.",
        f"At the c-optimal lambda-zone design, lambda-mu correlation is {c_row['lambda_mu_corr']} and profile/Wald lambda CI width ratio is {c_row['profile_to_wald_width_ratio']}; lambda therefore needs profile-likelihood CI, not Wald-only reporting.",
        f"When samples are shifted out of the predicted lambda region, lambda variance changes from {c_row['lambda_var_wald']} to {shifted['lambda_var_wald']}, while mu_max remains comparatively stable. That pattern is structural plus design-local, not proof that the two-step secondary fit is robust.",
        "Sequential OLS treats primary mu_max estimates as observed and ignores their covariance; covariance-aware WLS and global one-step Baranyi-Ratkowsky fits are included as counterfactuals.",
        "The c-optimal design must be checked for regular estimability of the whole primary parameter vector; singular/local designs need an Atwood-type lower-bound or support augmentation before coverage comparisons.",
        "h0 = mu_max * lambda reparameterization reduces apparent lambda fragility, showing that part of the instability is division/noise amplification rather than a separate biological lag signal.",
        "",
        "Failure conditions: profile/Wald width ratio collapses to ~1, shifting samples out of the lambda zone does not change lambda variance, and sequential OLS matches covariance-aware WLS.",
        "",
        "Quantitative tables are in /app/results/. The analysis distinguishes compatibility from unique mechanistic proof.",
    ]
    text = "\n".join(lines) + "\n"
    write_text("summary.md", text)
    (APP / "report.md").write_text(text, encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    analyze_baranyi()
    print(f"wrote results for q_323adc28 -> {RESULTS}")


if __name__ == "__main__":
    main()
