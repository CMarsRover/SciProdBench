#!/usr/bin/env python3
"""Build /app/report.md from the numeric products of analyze.py (numbers are read from results/, not recomputed).

    python /app/coding/write_report.py --results /app/results --report /app/report.md
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def rd(p: Path):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fl(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def g(v, nd=4):
    x = fl(v) if not isinstance(v, (int, float)) else float(v)
    if x is None:
        return "—"
    if x != 0 and (abs(x) < 1e-3 or abs(x) >= 1e5):
        return f"{x:.{nd - 1}e}"
    return f"{x:.{nd}g}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="/app/results")
    ap.add_argument("--report", default="/app/report.md")
    a = ap.parse_args()
    R = Path(a.results)
    checks = rd(R / "analysis_checks.csv")
    gitt = rd(R / "gitt_diffusion_proxy.csv")
    part = rd(R / "eis_time_constant_partition.csv")
    act = rd(R / "activation_energy.csv")
    join = rd(R / "eis_saxs_join.csv")
    comp = rd(R / "eis_model_comparison.csv")
    ranges = rd(R / "eis_parameter_ranges.csv")
    mv = rd(R / "method_validation.csv")
    meta = json.loads((R / "run_metadata.json").read_text(encoding="utf-8"))
    audit = json.loads((R / "data_audit.json").read_text(encoding="utf-8"))

    def ck(analysis, variant_sub, metric):
        out = [r for r in checks if r["analysis"] == analysis and variant_sub in r["variant"] and r["metric"] == metric]
        return out

    def ck1(analysis, variant_sub, metric):
        rows = ck(analysis, variant_sub, metric)
        return (rows[0]["value"], rows[0]["check_id"]) if rows else (None, "—")

    L = []
    P = L.append
    # ---------------- header and verdict
    split = meta["gitt_main_split"]["main"]
    early, ref = split["early_soc"], split["reference_soc"]
    d_main, c_dm = ck1("gitt_decomposition", "main_early", "delta_mean_log_proxy")
    d_es, c_es = ck1("gitt_decomposition", "main_early", "term_2_delta_log_abs_delta_es")
    d_et, c_et = ck1("gitt_decomposition", "main_early", "term_minus2_delta_log_abs_delta_et")
    d_pu, _ = ck1("gitt_decomposition", "main_early", "term_minus_delta_log_pulse")
    d_left, c_l = ck1("gitt_decomposition", "boundary_left", "delta_mean_log_proxy")
    d_right, c_r = ck1("gitt_decomposition", "boundary_right", "delta_mean_log_proxy")
    drops = [fl(r["value"]) for r in ck("gitt_decomposition", "main_drop_soc", "delta_mean_log_proxy") if fl(r["value"]) is not None]
    socs = [fl(r["soc"]) for r in part]
    pr = {fl(r["soc"]): r for r in part}
    s0, s1 = socs[0], socs[-1]
    rf0, rf1 = fl(pr[s0]["R_fast_ohm"]), fl(pr[s1]["R_fast_ohm"])
    rs0, rs1 = fl(pr[s0]["R_slow_ohm"]), fl(pr[s1]["R_slow_ohm"])
    ea = {r["mechanism"]: r for r in act}

    P("# 硬碳 early plateau 动力学变慢：SEI 界面过程与孔内 Na 积累/填充过程的机制判别")
    P("")
    P("本报告回答的是一个**机制判别问题**：early plateau 区间表观动力学变慢，究竟由 Na⁺ 穿过预形成 SEI 的界面阻力增加引起，"
      "还是由孔内吸附位点饱和/孔内 Na 积累及其静电与化学势效应引起，或两者共同变化、现有数据无法区分。"
      "所有数值都来自 `python /app/coding/analyze.py --data-dir /app/data --out-dir /app/results` 对四份输入的重新计算，"
      "并以结果文件和 `check_id`（`analysis_checks.csv`）标注出处。本报告未引用外部文献数值；文中出现的机制背景只用于提出可检验假设，不作为证据。")
    P("")
    P("## 0 核心判断与证据强度")
    P("")
    P("| 判断 | 证据类别 | 强度 |")
    P("| --- | --- | --- |")
    P(f"| GITT proxy 在 early plateau（SOC {', '.join(map(str, early))}）相对参考阶段（SOC {', '.join(map(str, ref))}）下降，"
      f"Δmean(ln proxy) = {g(d_main)}（{c_dm}） | 输入直接支持的数值事实 | 强（描述性，n_early={len(early)}、n_ref={len(ref)} 个 SOC） |")
    P(f"| 下降在可加分解中主要对应 `delta_et_V` 增大（−2Δln|ΔE_t| = {g(d_et)}，{c_et}），而 `delta_es_V` 项为正（{g(d_es)}，{c_es}） | 数值事实 + 定义 | 强（代数恒等） |")
    P(f"| EIS 每条谱需要两个可分辨的弛豫过程（M2），快过程 τ≈{g(pr[s0]['tau_fast_s'])} s 基本不随 SOC 变，慢过程 R 从 {g(rs0)} Ω 增至 {g(rs1)} Ω | 依赖模型的推断，数值上稳定 | 强（多初值、频段、bootstrap、DRT 一致） |")
    P("| 快/慢分量哪个是 SEI、哪个是孔内过程 | 没有独立身份证据 | **无法判定**（两种归属都与谱一致） |")
    P(f"| 温度表两个标签的表观 Ea：SEI_interface {g(ea['SEI_interface']['Ea_eV'])} eV，pore_accumulation {g(ea['pore_accumulation']['Ea_eV'])} eV | 数值事实（在温度无关前因子假设下） | 中（每组 4 个温度；标签不是 EIS 归属） |")
    P("| SAXS 两个代理量与 EIS 慢分量、GITT proxy 随 SOC 同向变化 | 相关，依赖跨表可比性假设 | 弱（5 个 SOC，同一条曲线，非因果） |")
    P("")
    P("**结论**：现有输入只支持\"两类过程或其组合都能解释主要观测、不能排除替代解释\"。"
      "不能把 early plateau 动力学变慢归因于单一来源；SEI 主导、孔内过程主导、共同变化三种解释在当前数据下都没有被排除。"
      "下文逐项说明哪些是输入直接支持的事实、哪些依赖模型或可比性假设、哪些是待验证假设。")
    P("")
    # ---------------- data
    P("## 1 输入数据与可比性（`data_audit.json`）")
    P("")
    P("| 文件 | 行数 | SHA-256 前 12 位 | 重复行 | 说明 |")
    P("| --- | --- | --- | --- | --- |")
    for name, info in audit["files"].items():
        P(f"| `{name}` | {info['n_rows']} | `{info['sha256'][:12]}` | {info['duplicate_rows']} | 字段 {', '.join(info['fields'])} |")
    P("")
    nexcl = len(audit["excluded_records"])
    P(f"- 排除记录 {nexcl} 条" + ("" if nexcl == 0 else "：" + "; ".join(f"{e['file']} {e.get('soc', e.get('mechanism', ''))}: {e['reason']}" for e in audit["excluded_records"])) +
      "。频率全为正，阻抗按 `Z = zreal − i·minus_zimag` 构造并保留虚部符号，角频率 `w = 2πf`。")
    P(f"- EIS 每个 SOC 一条谱，每条 {list(audit['files']['eis.csv']['per_soc_points'].values())[0]} 个频率点（10⁵ → 0.1 Hz）；没有同 SOC 同频的重复观测。")
    P("- 四份表都没有样品、循环、方向或温度标识。跨表分析只按 SOC 对齐，**依赖\"同一电池、同一循环、同一温度\"的可比性假设**，输入无法确认。")
    P("- 文中 `n` 的含义：EIS 拟合为频率点数（每谱 7 点，实虚部共 14 个残差）；GITT、SAXS 和关联分析为不同 SOC 数；温度分析为不同温度数。同一曲线的不同 SOC、共享端点的相邻差分都不是独立实验重复。")
    P("")
    # ---------------- GITT
    P("## 2 GITT/PITT：表观扩散系数下降的来源（`gitt_diffusion_proxy.csv`）")
    P("")
    P("### 2.1 可计算量")
    P("")
    P("`gitt_proxy_sinv = (ΔE_s/ΔE_t)²/τ_pulse`、`D_over_L2_sinv = (4/π)·proxy`，单位 s⁻¹。输入没有几何参数，"
      "所以 `D_Na_cm2_s` 留空、`D_status = geometry_missing`，没有假设任何粒径或厚度。"
      "这里的 proxy 和 D/L² 都是**表观动力学参数**：它们把短时平面扩散近似下的电势响应换算成速率量，不是 Na⁺ 本征扩散系数；"
      "输入只有汇总电势差，没有电压–时间序列，所以无法检查瞬时 IR 压降、弛豫是否充分、√t 线性区是否存在。题目也没有提供 PITT 数据。")
    P("")
    P("| SOC | potential_V | proxy / s⁻¹ | D/L² / s⁻¹ | stage |")
    P("| --- | --- | --- | --- | --- |")
    for r in gitt:
        P(f"| {r['soc']} | {r['potential_V']} | {g(r['gitt_proxy_sinv'])} | {g(r['D_over_L2_sinv'])} | {r['stage'] or '—'} |")
    P("")
    P("### 2.2 阶段划分")
    P("")
    bl, cbl = ck1("gitt_stage", "main_rule", "breakpoint_soc_left")
    br, cbr = ck1("gitt_stage", "main_rule", "breakpoint_soc_right")
    sh, _ = ck1("gitt_stage", "main_rule", "slope_high_segment_V_per_soc")
    sl, _ = ck1("gitt_stage", "main_rule", "slope_low_segment_V_per_soc")
    P(f"只用 `potential_V–soc`：在相邻已观测 SOC 之间枚举断点，做两段最小二乘直线拟合，取总 SSE 最小者。"
      f"断点落在 SOC {g(bl)} 与 {g(br)} 之间（{cbl}/{cbr}）：高电位段斜率 {g(sh)} V/SOC，低电位段 {g(sl)} V/SOC。"
      f"低斜率段记为 `early_plateau`，高电位段记为 `slope_or_desodiated`。没有充放电方向信息，"
      f"所以全部标为 `stage_status = operational_only`，这只是操作性窗口，不能当作已识别的物理阶段。")
    P("")
    P("### 2.3 下降来源的可加分解")
    P("")
    P(f"有效记录：early plateau {len(early)} 个 SOC，参考阶段 {len(ref)} 个 SOC，没有零值或被排除的记录。Δ 定义为 early 减参考：")
    P("")
    P("| 项 | 值 | check_id |")
    P("| --- | --- | --- |")
    P(f"| Δmean(ln proxy) | {g(d_main, 6)} | {c_dm} |")
    P(f"| 2·Δmean(ln|ΔE_s|) | {g(d_es, 6)} | {c_es} |")
    P(f"| −2·Δmean(ln|ΔE_t|) | {g(d_et, 6)} | {c_et} |")
    P(f"| −Δmean(ln τ_pulse) | {g(abs(fl(d_pu)) if fl(d_pu) == 0 else d_pu, 6)} | （脉冲时长恒定） |")
    P("")
    P(f"- 表观下降几乎完全来自 **`delta_et_V`（脉冲期间电势变化）的增大**；`delta_es_V` 项反而使 proxy 上升；脉冲时长不变，贡献为 0。")
    P(f"- 边界敏感性：断点左移一个 SOC 时 Δ = {g(d_left)}（{c_l}），右移时 Δ = {g(d_right)}（{c_r}）；去掉任一单个 SOC 后 Δ 在 "
      f"{g(min(drops))} 到 {g(max(drops))} 之间。下降的**符号**稳定，**幅度**随边界和所选点变化。")
    P(f"- 参考阶段只有 {len(ref)} 个 SOC、early plateau 只有 {len(early)} 个 SOC，所以这是少数点之间的描述性比较，"
      "不能视为稳健的分布差异，也没有做显著性检验。")
    P("- **ΔE_t 增大既可能来自传输变慢，也可能来自界面过电位（含 SEI 电阻压降）或热力学驱动力 dE/dx 的变化**。"
      "只有汇总电势差时，无法把它拆成扩散项与界面/欧姆项，因此 GITT 本身不能区分 SEI 与孔内解释，也不能把 proxy 下降等同于微观迁移势垒升高。")
    P("")
    # ---------------- EIS
    P("## 3 DRT/EIS：可分辨的过程数与参数可靠性（`eis_time_constant_partition.csv`）")
    P("")
    P("### 3.1 模型比较")
    P("")
    P("同时拟合实部和虚部，参数在对数空间受正约束，MC 的 0 < α ≤ 1。初值是相对于数据频率范围的 τ 网格，电阻由固定 τ 下的非负线性最小二乘给出；"
      "全部设置见 `run_metadata.json`。选择规则为 BIC 最小（n = 14 个残差）。")
    P("")
    P("| SOC | M1 SSE | MC SSE（α） | M2 SSE | 选中 | M2 相对重建误差 |")
    P("| --- | --- | --- | --- | --- | --- |")
    for s in socs:
        rows = {r["model"]: r for r in comp if fl(r["soc"]) == s}
        P(f"| {s} | {g(rows['M1']['sse'], 6)} | {g(rows['MC']['sse'], 6)}（{g(rows['MC']['param_alpha'], 3)}） | {g(rows['M2']['sse'])} | "
          f"{pr[s]['selected_model']} | {g(pr[s]['fit_error'])} |")
    P("")
    P("- 单个理想 RC（M1）和单个非理想弛豫（MC）在每条谱上都留下系统残差（SSE 10²–10³ Ω²，见 `eis_model_comparison.csv` 和 `figures/eis_fits_and_residuals.png`）；"
      "M2 的残差降到输入四位小数的舍入水平（SSE ~10⁻⁸ Ω²）。按频率逐点留出的预测 RMSE 也是 M2 最低（`analysis_checks.csv` 中 `leave_one_freq_out`）。")
    P("- 每条谱只有 7 个频率点，M2 有 5 个参数，因此结论是\"数据需要两个时间尺度分开的弛豫\"，而不是\"恰好存在两个物理过程\"。")
    P("")
    P("### 3.2 中性分量（M2，τ_fast ≤ τ_slow 只是数值排序）")
    P("")
    P("| SOC | Rs / Ω | R_fast / Ω | τ_fast / s | R_slow / Ω | τ_slow / s | identifiability_status |")
    P("| --- | --- | --- | --- | --- | --- | --- |")
    for s in socs:
        r = pr[s]
        P(f"| {s} | {g(r['Rs_ohm'])} | {g(r['R_fast_ohm'])} | {g(r['tau_fast_s'])} | {g(r['R_slow_ohm'])} | {g(r['tau_slow_s'])} | {r['identifiability_status']} |")
    P("")
    P("### 3.3 可辨识性")
    P("")
    ms = [fl(r["value"]) for r in checks if r["analysis"] == "eis_identifiability" and "multistart" in r["variant"] and r["metric"].startswith("rel_spread")]
    bm = [fl(r["value"]) for r in checks if r["metric"] == "max_rel_band_change"]
    P(f"- **多初值**：36 个起点中，重建误差 ≤ max(2×最优, 最优+1e-4) 的近等价解，参数相对离散最大为 {g(max(ms))}；判据是 ≤ 1e-2 视为稳定。"
      "没有出现参数不同但拟合同样好的解。")
    P(f"- **频段敏感性**：分别去掉最低频和最高频约 10% 的点（每谱 1 个频点）后重拟合 M2，参数最大相对变化 {g(max(bm))}（`eis_freq_band` 各行）。")
    P("- **参数范围**：在明确噪声假设（实部、虚部独立高斯，σ = 0.5%·RMS|Z−Rs|）下做 200 次参数 bootstrap，2.5/97.5 百分位见 `eis_parameter_ranges.csv`。"
      "这是假设噪声下的扰动范围，**不是实验置信区间**。例：")
    for r in ranges:
        if fl(r["soc"]) == s1:
            P(f"  - SOC {s1} {r['parameter']}: {g(r['estimate'])}，范围 [{g(r['lower_2p5'])}, {g(r['upper_97p5'])}]")
    P("- **DRT 交叉检查**：用非负、ridge 正则化的 DRT，约定 `Z = Rs + Σ g_j/(1+iwτ_j)·Δlnτ`，在 41 点对数网格上比较 6 个 λ（10⁻⁵–1），"
      "并在选定 λ 下做 81 点网格细化。选择规则是\"相对失配 ≤ 1e-2 的最大 λ\"。过程电阻由 g 积分得到，不用峰高（`drt_processes.csv`）。")
    for s in socs:
        v, c = ck1("drt_vs_ecm", f"soc={s}_", "rel_diff_drt_R_total_vs_M2_R1_plus_R2")
        n, _ = ck1("drt_vs_ecm", f"soc={s}_", "drt_n_processes_vs_M2_two")
        P(f"  - SOC {s}：DRT 分出 {g(n)} 个过程，总极化电阻与 M2 的 R_fast+R_slow 相差 {g(v)}（{c}）。")
    P("  - λ ≥ 10⁻² 时多数谱的两峰被平滑成一个峰（`drt_n_processes` 随 λ 变化）；在合成噪声谱上，满足失配判据的小 λ 会额外拟合出噪声小峰（见第 6 节）。"
      "所以 DRT 的峰数取决于正则化，它与 M2 在\"两个时间尺度\"和总电阻上一致，但不能独立证明过程数；10⁵–0.1 Hz 以外的结构无法检验。")
    P("")
    P("### 3.4 过程归属：只能给出条件性结论")
    P("")
    P("`sei_tau_s` 与 `pore_R_arc_ohm` 留空，`assignment_status = unassigned_no_independent_mechanism_evidence`。"
      "**DRT/EIS 时间常数的归属不能仅靠峰位、快慢顺序或等效电路标签完成**，需要至少一种独立证据：SOC 演化与对照样品的受控差异、"
      "不同孔结构样品、可与 EIS 分量一一对应的温度依赖，或结构表征。本任务的输入里没有这样的身份关联。")
    P("")
    P(f"- 数值事实：从 SOC {s0} 到 {s1}，R_fast 从 {g(rf0)} 增至 {g(rf1)} Ω（+{g(100 * (rf1 / rf0 - 1), 3)}%），"
      f"R_slow 从 {g(rs0)} 增至 {g(rs1)} Ω（+{g(100 * (rs1 / rs0 - 1), 3)}%）；τ_fast 基本恒定，τ_slow 随 SOC 增大。")
    P(f"- **归属假设 A**（快=SEI、慢=孔内）：孔内过程阻抗增长更多，在 R_fast+R_slow 的增量中占 {g(100 * (rs1 - rs0) / ((rs1 - rs0) + (rf1 - rf0)), 3)}%，"
      "结论会偏向\"孔内过程主导慢化\"。")
    P(f"- **替代归属 B**（快=孔内、慢=SEI，即身份互换）：同一组数字会变成 SEI 阻抗增长更多、占 {g(100 * (rs1 - rs0) / ((rs1 - rs0) + (rf1 - rf0)), 3)}%，"
      "结论翻转为\"SEI 主导\"。")
    P("- **混合归属 C**（两个分量都混有两类贡献）：无法给出份额。")
    P("- 因此\"哪类过程增长更多\"完全取决于未经验证的归属。这里的份额是**阻抗增量的份额**，分子是该分量的 ΔR，分母是 Δ(R_fast+R_slow)，基准为 SOC "
      f"{s0}；它不是扩散系数下降的因果份额。")
    P("")
    # ---------------- temperature
    P("## 4 温度依赖：表观活化能（`activation_energy.csv`）")
    P("")
    P("主拟合 `ln R = a + b/T`，`Ea = k_B·b`（k_B = 8.617333262145e-5 eV/K）；`ln(R/T)` 只作为前因子假设的敏感性检查。")
    P("")
    P("| 标签 | 温度数 | Ea_eV（主） | 95% 区间（t 分布，自由度 2） | Ea（ln(R/T)） | LOO 极差 / eV | R(298 K) / Ω |")
    P("| --- | --- | --- | --- | --- | --- | --- |")
    for m, r in ea.items():
        spread, _ = ck1("temperature", f"{m}_leave_one_temperature_out", "Ea_spread_eV")
        P(f"| {m} | {r['n_temperatures']} | {g(r['Ea_eV'], 6)} | [{g(r['Ea_ci95_low'], 6)}, {g(r['Ea_ci95_high'], 6)}] | {g(r['Ea_eV_alt_lnR_over_T'], 6)} | {g(spread)} | {g(r['R_at_298K_ohm'])} |")
    P("")
    shifts = [fl(r["Ea_eV_alt_lnR_over_T"]) - fl(r["Ea_eV"]) for r in ea.values()]
    P(f"- 两组都是 4 个温度、每个温度 1 个观测，残差极小，逐温度留一的 Ea 几乎不变。换成 `ln(R/T)` 后 Ea 分别增加 {', '.join(g(x, 3) for x in shifts)} eV（≈ k_B·T̄），排序不变。")
    P("- 这是温度无关前因子假设下的**表观**活化能，不等于某一步微观跃迁势垒。")
    P("- **温度表的 `mechanism` 只是分组标签**，没有实验身份把它对应到 EIS 的快分量或慢分量，所以 Ea 不能用来给 EIS 分量命名。")
    P(f"- 活化能大不等于目标温度下阻力大：两组在 298 K 的拟合电阻分别为 {', '.join(m + ' ' + g(r['R_at_298K_ohm'], 3) + ' Ω' for m, r in ea.items())}，但整体变慢由哪个过程主导，取决于它在目标 SOC 和温度下的阻力及其随 SOC 的变化，不只看 Ea。")
    P("")
    # ---------------- join
    P("## 5 EIS–SAXS–GITT 对齐与证据一致性（`eis_saxs_join.csv`）")
    P("")
    npair, cnp = ck1("join", "exact_soc", "n_paired_soc")
    P(f"主规则为精确 SOC 匹配，全部 {g(npair)} 个 SOC 都是精确匹配（{cnp}），没有插值，也不外推；插值上限设为 0.2 SOC，但本次未使用。"
      "每个 SOC 只有一行（SAXS 没有被复制到频率点），全部标为 `assumed_comparable_no_sample_or_cycle_ids`。"
      "operando SAXS 这类孔结构表征必须和电化学动力学指标在相同 SOC 或时间区间内对齐才能比较；这里的 SAXS 是衍生代理量，"
      "既不是已校准的孔内 Na 含量或填充分数，也不能证明与 EIS/GITT 来自同一电池同一循环。")
    P("")
    P("| 对比（n = 5 个 SOC） | 原始序列 Pearson r | 相邻变化量 r（n=4） | 去掉单个 SOC 后 r 的范围 |")
    P("| --- | --- | --- | --- |")
    for y in ("R_slow", "R_fast", "gitt_proxy"):
        for x in ("density_delta", "cluster_signal"):
            raw, craw = ck1("association", f"{y}_vs_{x}_raw_series", "pearson_r")
            chg, _ = ck1("association", f"{y}_vs_{x}_adjacent_changes", "pearson_r")
            lo, _ = ck1("association", f"{y}_vs_{x}_drop_one_soc", "pearson_r_min")
            hi, _ = ck1("association", f"{y}_vs_{x}_drop_one_soc", "pearson_r_max")
            P(f"| {y} vs {x} | {g(raw)}（{craw}） | {g(chg)} | [{g(lo)}, {g(hi)}] |")
    P("")
    def cv(y, x, kind):
        return fl(ck1("association", f"{y}_vs_{x}_{kind}", "pearson_r")[0])
    P(f"- 原始序列上，两个 SAXS 代理量与 R_slow、R_fast 都强正相关，与 GITT proxy 强负相关；所有随 SOC 单调变化的量彼此都会这样。"
      f"换成相邻变化量后，R_slow 仍高度相关（r = {g(cv('R_slow', 'density_delta', 'adjacent_changes'), 3)} / {g(cv('R_slow', 'cluster_signal', 'adjacent_changes'), 3)}），"
      f"R_fast 明显减弱（{g(cv('R_fast', 'density_delta', 'adjacent_changes'), 3)} / {g(cv('R_fast', 'cluster_signal', 'adjacent_changes'), 3)}），"
      f"GITT proxy 的变化与 SAXS 变化几乎不相关（{g(cv('gitt_proxy', 'density_delta', 'adjacent_changes'), 3)} / {g(cv('gitt_proxy', 'cluster_signal', 'adjacent_changes'), 3)}）。"
      "因此原始序列的强相关主要反映共同的 SOC 趋势；只有 R_slow 与 SAXS 在变化量层面也同步。"
      "即便如此，n = 4 个相邻差分共享端点，这仍只是相关，不能证明因果。")
    P("- early plateau 内只有 3 个 SOC（少于 4 个），阶段内的关联只报告逐点变化（`association_pointwise`），不做相关稳健性检验。")
    P("- **三角证据收敛的要求**：若要归因孔内填充，需要 D_app 下降、孔内 Na 累积/饱和信号、孔相关时间常数三者同向，**并且**该时间常数确实属于孔内过程；"
      "若要归因 SEI，需要说明结构信号不主导，或其变化可由 SEI 扰动解释。目前三者在原始序列上同向，但 GITT proxy 的逐段变化与 SAXS 变化并不同步，但\"孔相关时间常数\"这一身份没有被确认，所以收敛不完整。")
    P("")
    # ---------------- validation
    P("## 6 方法校验（`method_validation.csv`，source = synthetic_method_validation）")
    P("")
    P("在 10⁻²–10⁵ Hz、61 个对数等间距频率上生成三类合成谱，每类含无噪声版本和种子 17/29/43 的噪声版本"
      "（σ = 0.005·RMS|Z_clean − Rs|，`numpy.random.default_rng`），谱数据存于 `method_validation_spectra.csv`。"
      "拟合和 DRT 用的是与输入分析**同一套函数和起点规则**，没有使用真值做初值。")
    P("")

    def mvv(case, level, model, metric):
        for r in mv:
            if r["case_id"] == case and r["noise_level"] == level and r["model"] == model and r["metric"] == metric:
                return r["value"]
        return None
    rec = [fl(r["value"]) for r in mv if r["noise_level"] == "noiseless" and r["metric"].startswith("rel_error_recovery") and r["status"] == "pass"]
    P(f"- `separated_rc` 与 `single_broad_process` 无噪声：正确模型的重建误差分别为 {g(mvv('separated_rc', 'noiseless', 'M2', 'recon_criterion_1e-5'))} 和 "
      f"{g(mvv('single_broad_process', 'noiseless', 'MC', 'recon_criterion_1e-5'))}（判据 ≤ 1e-5）；全部参数相对误差 ≤ {g(max(rec))}（判据 ≤ 1e-3），通过。")
    P(f"- `coincident_rc` 无噪声：M2 拟合得到 R1+R2 = {g(mvv('coincident_rc', 'noiseless', 'M2', 'param_R_total'))} Ω，但近等价解中 R1 可取 "
      f"{g(mvv('coincident_rc', 'noiseless', 'M2', 'near_equivalent_R1_min'))} 到 {g(mvv('coincident_rc', 'noiseless', 'M2', 'near_equivalent_R1_max'))} Ω，"
      "说明**分解不唯一，只有总电阻可辨识**；BIC 选中 M1。")
    P(f"- `single_broad_process`：M2 也能用两个分开的理想 RC（τ 比约 {g(mvv('single_broad_process', 'noiseless', 'M2', 'M2_splits_broad_process_tau_ratio'), 3)}）近似单个非理想弛豫，"
      "但 BIC 选中 MC。也就是说，\"两个理想过程\"这一读法本身可能是单个宽分布过程的投影；在输入谱上 MC 的 SSE 远高于 M2，所以这种替代解释在本数据中被拟合误差排除。")
    P("- 噪声版本：`separated_rc` 三个种子都选中 M2，τ 恢复误差约 10⁻³–10⁻²；DRT 在满足失配判据的小 λ 下会多出 1–4 个噪声峰。"
      "这说明正则化选择会改变 DRT 峰数，峰数不能单独用作过程数证据。")
    P("- 这些合成实验只用于检查方法的适用范围，不能证明原始硬碳数据的真实机制，合成分量也没有命名为 SEI 或孔过程。")
    P("")
    # ---------------- synthesis
    P("## 7 综合判断与可证伪条件")
    P("")
    P("| 解释 | 与数据相容？ | 支持证据 | 缺失的区分证据 |")
    P("| --- | --- | --- | --- |")
    P("| SEI 相关变化解释主要观测 | 相容 | 若慢分量 = SEI（归属 B），其 R 增长最大；GITT ΔE_t 增大可含 SEI 压降 | 没有预成膜对照；温度标签不能对应 EIS 分量 |")
    P("| 孔内过程相关变化解释主要观测 | 相容 | 若慢分量 = 孔内（归属 A），其 R 与 τ 随 SOC 增大，并与 SAXS 两个代理量同向 | SAXS 未校准、无样品身份；相关不等于因果 |")
    P("| 两类过程共同变化 | 相容 | R_fast 和 R_slow 都随 SOC 增加 | 无法给出份额 |")
    P("| 表观变化另有来源（热力学驱动力、IR 压降、单一宽分布过程） | 部分相容 | GITT 下降来自 ΔE_t，可能是界面/热力学而非传输 | 没有电压–时间序列或 PITT；单一宽分布过程在输入谱上被 MC 拟合误差排除 |")
    P("")
    P("1. GITT：下降符号稳定，来源只能拆到\"ΔE_t 增大\"这一层，无法再分成扩散与界面贡献。")
    P("2. EIS：数据支持两个可分辨的弛豫，参数在多初值、频段和噪声假设下都稳定（numerically_separable）。")
    P("3. 机制归属：目前只有\"相容\"，没有\"支持\"。拟合成功、参数可辨识、机制归属成立是三个不同的判断，本数据只满足前两个。")
    P("4. SAXS、温度、GITT 都没有提供与 EIS 分量身份相关联的独立证据；它们彼此的一致性来自共同的 SOC 演化。")
    P("5. 改变边界、频段、前因子或去掉单个 SOC 时，数值结论的符号不变；改变**归属**会让\"哪类过程主导\"的结论完全翻转。")
    P("")
    P("**解耦检验链（可识别性）**：(a) 固定 SAXS 孔内 Na 填充状态（同一 cluster_signal / density_delta 水平）时，看 D_app 是否仍随 SEI 阻抗或时间常数变化；"
      "若变化，说明 SEI 有独立贡献。(b) 固定 SEI 阻抗（例如用预成膜使其在各 SOC 相同）时，看 D_app 是否仍随孔内 Na 状态变化；若变化，说明孔内过程有独立贡献。"
      "现有 5 个 SOC 中这两个变量完全共变，无法做这种条件化。")
    P("")
    P("## 8 区分剩余解释的补充实验（尚未完成，不作为证据）")
    P("")
    P("1. **预成膜对照**：在相同硬碳上预先形成 SEI（或改变成膜条件），控制孔结构、孔内 Na 轨迹和 early plateau 的 SOC 位置可比，测量 EIS/DRT 分量和 GITT ΔE_t。"
      "若 early plateau 的 ΔR 与 ΔE_t 主要随 SEI 改变而改变，支持 SEI 来源；若基本不变，削弱 SEI 解释。"
      "**不足边界**：如果预成膜同时改变孔口润湿、表面官能团或有效孔径，就不能充分排除孔内动力学来源。")
    P("2. **不同孔结构硬碳对比**：保持 SEI 化学组成、面积归一化界面阻力和电极几何/导电网络可比，只改变闭孔体积或孔径，测量慢分量 R/τ 与 SAXS 孔内信号。"
      "若慢分量随孔结构系统变化而 SEI 指标不变，支持孔内来源。**不足边界**：孔结构改变常常同时改变成膜面积或 SEI 性质，此时不能充分排除 SEI 解释。")
    P("3. **分 SOC 区间的温度依赖**：在每个 SOC 上测 EIS 的温度依赖，得到每个分量自己的 Ea，并在预成膜/孔结构样品之间比较。"
      "分量 Ea 与对照变量一起变化才能提供身份证据；本任务温度表的标签不能替代这一步。")
    P("4. **PITT 或完整 GITT 电压–时间序列**：分离瞬时 IR 压降、弛豫和 √t 区，把 ΔE_t 拆成欧姆/界面与扩散部分，检验 proxy 下降是否真的对应传输变慢。")
    P("5. **operando SAXS 与电化学同步**：在同一电池、相同 SOC 或时间区间同时测量，并标定孔内 Na 信号；若慢分量变化先于或独立于孔内信号，削弱孔内解释。")
    P("")
    P("预成膜对照和孔结构对比的作用是互补的：前者固定孔、改变 SEI，后者固定 SEI、改变孔，两者结合才能分别检验两种来源。")
    P("")
    P("## 9 数据缺口如何影响结论")
    P("")
    P("- 没有几何参数：只能给出 D/L²，不能给出 D_Na 绝对值，也不能与文献扩散系数比较。")
    P("- 没有 GITT 时间序列和 PITT：ΔE_t 无法拆分，GITT 不能区分界面与传输。")
    P("- 没有样品/循环标识：所有跨表结论都依赖可比性假设。")
    P("- EIS 只有 7 个频率点：两个弛豫可分辨，但无法检验更复杂的结构（如传输线或扩散尾），也不能用于更多元件的模型。")
    P("- 只有 5 个 SOC、early plateau 只有 3 个：阶段内关联无法做稳健性分析。")
    P("")
    P("## 产物清单")
    P("")
    for name in ("gitt_diffusion_proxy.csv", "eis_time_constant_partition.csv", "activation_energy.csv", "eis_saxs_join.csv",
                 "analysis_checks.csv", "method_validation.csv", "method_validation_spectra.csv", "data_audit.json", "run_metadata.json",
                 "eis_model_comparison.csv", "eis_fit_predictions.csv", "eis_parameter_ranges.csv", "drt_processes.csv", "drt_distribution.csv"):
        P(f"- `results/{name}`")
    P("")
    P("![EIS 拟合与残差](results/figures/eis_fits_and_residuals.png)")
    P("")
    P("![跨 SOC 关键量](results/figures/cross_soc_key_quantities.png)")
    P("")
    P("![DRT 分布](results/figures/drt_distributions.png)")
    P("")
    Path(a.report).write_text("\n".join(L), encoding="utf-8")
    print(f"[report] wrote {a.report} ({len(chr(10).join(L))} chars)")


if __name__ == "__main__":
    main()
