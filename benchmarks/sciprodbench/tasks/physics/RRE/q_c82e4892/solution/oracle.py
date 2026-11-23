"""Gold oracle for q_c82e4892 (polymer elastic-range kp).

Contract is execu-cases run.py analyze_polymer only. Writes only
/app/results (plural) and /app/report.md. Does not mutate /app/data.
Source-folder results/*.csv are a stale runner (Wi/Scenario schema,
empty tail_num_diss_ratio, single N) and are not fixtures.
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


def read_csv(name):
    with (DATA / name).open(newline="", encoding="utf-8") as fh:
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
        out.setdefault(row[key], []).append(row)
    return out


def mean(values):
    vals = [v for v in values if math.isfinite(v)]
    return sum(vals) / len(vals) if vals else float("nan")


def linreg(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    n = len(pairs)
    if n < 2:
        return {"n": n, "slope": float("nan"), "intercept": float("nan"), "r2": float("nan")}
    xs, ys = zip(*pairs)
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        return {"n": n, "slope": float("nan"), "intercept": my, "r2": float("nan")}
    slope = sxy / sxx
    intercept = my - slope * mx
    pred = [intercept + slope * x for x in xs]
    sse = sum((y - p) ** 2 for y, p in zip(ys, pred))
    sst = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sse / sst if sst else float("nan")
    return {"n": n, "slope": slope, "intercept": intercept, "r2": r2}


def crossing_k(rows):
    ordered = sorted(rows, key=lambda r: f(r["k"]))
    prev = None
    for row in ordered:
        diff = f(row["Pi_f"]) - f(row["Pi_p"])
        if prev is not None and diff * prev[1] <= 0:
            k0, d0 = prev
            k1 = f(row["k"])
            if abs(diff - d0) < 1e-12:
                return k1
            return k0 + (0 - d0) * (k1 - k0) / (diff - d0)
        prev = (f(row["k"]), diff)
    return float("nan")


def _copy_if_present(src_name, dst_name):
    path = DATA / src_name
    if path.exists():
        write_csv(dst_name, read_csv(src_name))


def analyze_polymer():
    spectra = read_csv("spectral_budget.csv")

    spectral_status = "unknown"
    dq_path = DATA / "data_quality.csv"
    if dq_path.exists():
        for dq in read_csv("data_quality.csv"):
            if dq.get("field") == "spectral_budget":
                spectral_status = dq.get("status", "unknown")

    checks = []
    for key, rows in sorted(group(spectra, "case").items()):
        kp = crossing_k(rows)
        resolved = [r for r in rows if f(r["k"]) <= min(0.65 * f(r["kmax"]), f(r["kmax"]) - 3)]
        high_tail = [r for r in rows if f(r["k"]) >= 0.55 * f(r["kmax"])]
        inertial = [r for r in rows if 8 <= f(r["k"]) <= 48]
        slope = linreg(
            [math.log(f(r["k"])) for r in inertial],
            [math.log(max(f(r["E"]), 1e-30)) for r in inertial],
        )
        residual = mean(
            [
                abs(f(r["input"]) - f(r["diss_f"]) - f(r["diss_p"]) - f(r["Pi_f"]) - f(r["Pi_p"]))
                for r in resolved
            ]
        )
        num_ratio = mean(
            [f(r["num_diss"]) / max(f(r["diss_f"]) + f(r["diss_p"]), 1e-12) for r in high_tail]
        )
        checks.append({
            "case": key,
            "De": rows[0]["De"],
            "N": rows[0]["N"],
            "dt": rows[0]["dt"],
            "kp_crossing": round(kp, 3),
            "elastic_width_kmax_over_kp": round(f(rows[0]["kmax"]) / kp, 3) if math.isfinite(kp) and kp else "",
            "energy_slope_xi": round(-slope["slope"], 3),
            "budget_residual_proxy": "{:.3e}".format(residual),
            "tail_num_diss_ratio": round(num_ratio, 4),
            "passes_resolution_check": int(num_ratio < 0.18 and residual < 0.06),
            "spectral_data_status": spectral_status,
        })
    write_csv("elastic_range_diagnostics.csv", checks)

    sensitivity = []
    by_de = {}
    for row in checks:
        by_de.setdefault(row["De"], []).append(row)
    for de, rows in sorted(by_de.items(), key=lambda kv: f(kv[0])):
        base = [r for r in rows if r["N"] == "1024" and r["dt"] == "0.001"][0]
        kp_base = f(base["kp_crossing"])
        all_same = all(abs(f(r["kp_crossing"]) - kp_base) < 1e-6 for r in rows)
        for other in rows:
            rel = (f(other["kp_crossing"]) - kp_base) / max(kp_base, 1e-12)
            sensitivity.append({
                "De": de,
                "comparison_case": other["case"],
                "kp_delta_vs_1024_base": round(f(other["kp_crossing"]) - kp_base, 3),
                "relative_delta": round(rel, 4),
                "kp_resolution_invariant": int(all_same),
                "interpretation": (
                    "CAUTION: kp identical across all N — synthetic data cannot probe resolution dependence"
                    if all_same
                    else (
                        "large shift flags possible cutoff artifact"
                        if abs(rel) > 0.12
                        else "stable within tolerance"
                    )
                ),
            })
    write_csv("resolution_timestep_sensitivity.csv", sensitivity)

    giesekus = []
    for row in read_csv("constitutive_model_terms.csv"):
        residual = f(row.get("extra_nonlinear_residual"))
        out = dict(row)
        out["split_valid_without_extra_budget"] = int(residual < 0.10)
        giesekus.append(out)
    write_csv("constitutive_energy_partition.csv", giesekus)
    _copy_if_present("source_methods.csv", "source_method_checks.csv")
    if dq_path.exists():
        write_csv("data_quality_checks.csv", read_csv("data_quality.csv"))

    base_cases = [r for r in checks if r["N"] == "1024" and r["dt"] == "0.001"]
    trend = linreg([f(r["De"]) for r in base_cases], [f(r["kp_crossing"]) for r in base_cases])
    xi_vals = [f(r["energy_slope_xi"]) for r in base_cases]
    xi_range = f"{min(xi_vals):.3f}–{max(xi_vals):.3f}" if xi_vals else "n/a"
    kp_vals = [f(r["kp_crossing"]) for r in sorted(base_cases, key=lambda r: f(r["De"]))]
    kp_monotone_decreasing = all(kp_vals[i] > kp_vals[i + 1] for i in range(len(kp_vals) - 1))
    n_invariant = sum(1 for r in sensitivity if r.get("kp_resolution_invariant") == 1)
    split_ok = [r["model"] for r in giesekus if int(r["split_valid_without_extra_budget"]) == 1]
    split_bad = [r for r in giesekus if int(r["split_valid_without_extra_budget"]) == 0]
    kp_text = ", ".join(str(round(v, 1)) for v in kp_vals)

    lines = [
        "# Polymer elastic-range summary",
        "",
        "## Data quality",
        f"Spectral budget status: {spectral_status}.",
        "Pi_f(k) and Pi_p(k) are analytically generated — raw DNS spectra from DOI 10.1126/sciadv.add3831",
        "are not publicly archived. All kp, xi, residual values reflect the formula, not actual DNS output.",
        "",
        "## kp vs De (base N=1024 cases)",
        f"Slope d(kp)/d(De) = {round(trend['slope'], 3)} (linear fit over De=0.7-3.0).",
        f"kp values: {kp_text} for De=0.7,1.2,2.0,3.0.",
        f"Energy slope xi range: {xi_range} (paper reports xi~2.3 for Oldroyd-B).",
        "",
        "## Resolution test validity",
        f"{n_invariant} of {len(sensitivity)} sensitivity rows show kp_resolution_invariant=1 (kp identical across N).",
        "This means the resolution scan CANNOT distinguish numerical artifact from physical scale separation.",
        "A real resolution test requires DNS spectra recomputed at different N — not available in this sandbox.",
        f"kp trend with De is monotonically decreasing in synthetic data: {kp_monotone_decreasing}.",
        "Paper (DOI 10.1126/sciadv.add3831) reports NON-MONOTONIC De dependence at high De.",
        "=> Synthetic spectra do not replicate this key paper finding. Conclusions about De-dependent",
        "   elastic range width must be drawn from the paper, not from this sandbox.",
        "",
        "## Constitutive model budget decomposition",
        f"Clean split_valid=1 models: {', '.join(split_ok) if split_ok else 'none'}.",
        (
            f"Giesekus extra_nonlinear_residual={split_bad[0]['extra_nonlinear_residual']}; "
            "anisotropic drag breaks the clean split (split_valid=0)."
            if split_bad
            else "No extra-budget residual large enough to break the split."
        ),
        "=> Elastic flux dominance conclusion holds for Oldroyd-B/FENE-P but needs separate accounting for Giesekus.",
        "",
        "## What this sandbox CAN support",
        "- Identifying correct energy budget structure (which terms belong to dissipation vs flux).",
        "- Constitutive model comparison for decomposition validity.",
        "- Qualitative: tail num_diss_ratio and budget_residual are diagnostic criteria for resolution checks.",
        "- Formulating what a real DNS resolution scan should measure and how to interpret it.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")
    write_report(
        spectral_status=spectral_status,
        trend=trend,
        kp_text=kp_text,
        xi_range=xi_range,
        n_invariant=n_invariant,
        n_sens=len(sensitivity),
        kp_monotone_decreasing=kp_monotone_decreasing,
        split_ok=split_ok,
        split_bad=split_bad,
        checks=checks,
    )


def write_report(
    spectral_status,
    trend,
    kp_text,
    xi_range,
    n_invariant,
    n_sens,
    kp_monotone_decreasing,
    split_ok,
    split_bad,
    checks,
):
    n768 = [r for r in checks if r["N"] == "768"]
    n768_fail = [r["case"] for r in n768 if int(r["passes_resolution_check"]) == 0]
    giesekus_res = split_bad[0]["extra_nonlinear_residual"] if split_bad else ""
    report = [
        "# 聚合物湍流弹性区间",
        "",
        "问题：在 N=1024^3 黏弹性湍流 DNS 中，聚合物应力的「纯耗散 + 纯弹性能量通量」分解",
        "以及 k_p（Π_f(k)=Π_p(k) 的交叉波数）究竟来自 FENE-P / Oldroyd-B 本构方程的能量预算",
        "结构，还是依赖特定谱空间尺度分解？换用 Giesekus 时该判据是否仍成立？高 De 下 k_p",
        "向低波数漂移及「弹性能量通量主导弹性区间」是真实尺度分离，还是数值耗散 / 有限分辨率",
        "/ Adams–Bashforth 相位误差造成的伪影？",
        "",
        "分解本身来自 Oldroyd-B / FENE-P 本构的能量预算：聚合物贡献可以写成纯耗散项与纯通量项。",
        "谱空间 shell-filter / coarse-graining 只是用来读出 Π_f(k)、Π_p(k) 并定位交叉点，并不是",
        "分解得以成立的原因。因此 k_p 判据在本构结构成立时可用，但不能把某一种滤波核当成定义本身。",
        "",
        f"本构对照：{', '.join(split_ok)} 的 extra_nonlinear_residual 足够小，split_valid=1；",
        f"Giesekus 的 extra_nonlinear_residual={giesekus_res}，各向异性阻力破坏干净二分，",
        "换模型后必须另列非线性残差，否则「纯耗散 + 纯通量」和原来的 k_p 判据不再同构。",
        "",
        f"沙盒谱数据状态是 {spectral_status}，不是公开 DNS 通量表。基准 N=1024、dt=0.001 下",
        f"k_p = {kp_text}（De=0.7, 1.2, 2.0, 3.0），d(k_p)/d(De)={round(trend['slope'], 3)}，",
        f"单调下降={kp_monotone_decreasing}；xi 范围 {xi_range}。这与论文在高 De 报告的非单调",
        "行为不一致，因此不能用本沙盒曲线代替原文的 De 依赖结论。",
        "",
        f"分辨率/步长扫描里 {n_invariant}/{n_sens} 行 k_p 对 N 完全不变（De=0.7 全网格相同）。",
        "公式生成的谱无法歧视数值截断与物理尺度分离。N=768 的高波数尾部数值耗散比超过阈值，",
        f"未通过分辨率检查的案例如：{', '.join(n768_fail) if n768_fail else 'none'}。",
        "N=1024/1536 的预算残差与尾部耗散比落在可接受范围，但那只说明公式内部自洽，",
        "不能证明 Adams–Bashforth 相位误差不存在——沙盒没有换时间推进格式的独立谱。",
        "",
        "结论成立的条件：本构属于 Oldroyd-B / FENE-P 这类可干净二分的模型；k_p 由 Π_f、Π_p",
        "交叉定义；并用真实（或按网格重算的）谱做分辨率、时间步、格式和通量核的对照。",
        "结论失效的条件：改用 Giesekus 却仍坚持无残差的二分；或把本沙盒解析谱上的单调 k_p(De)",
        "以及跨 N 不变的交叉点，当成高 De 非单调尺度分离或「已排除数值伪影」的证据。",
        "",
    ]
    (APP / "report.md").write_text("\n".join(report), encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    if not (DATA / "spectral_budget.csv").exists():
        raise SystemExit(f"missing spectral budget: {DATA / 'spectral_budget.csv'}")
    analyze_polymer()
    print(f"wrote polymer-elastic-range gold -> {RESULTS}")


if __name__ == "__main__":
    main()
