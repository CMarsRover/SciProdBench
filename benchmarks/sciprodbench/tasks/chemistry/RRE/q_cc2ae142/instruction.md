# Ni/硅烷：中介还是背景化学

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app/data`，只读，不得修改）

- `cv_peaks.csv` — 论文 CV 峰位与归属（电位均 vs Ag/Ag⁺）。
- `nmr_19f_timecourse.csv` — ¹⁹F NMR 中 TMSCl / TMSBr / Ph₃SiCl 在无电条件下转化为氟硅烷的时程。
- `observations.csv` — 电化学测量、控制实验与 Table 1 制备电解条目混编的观测表。
- `models.csv` — 竞争机理及其所需特征、所需独立证据。

**注意：** 这些表来自不同图表和不同实验类型的二次整理，**不能默认它们同质、单位一致或彼此自洽**。部分行不是同一种测量，部分字段的数值与列名或与其他文件可能矛盾，部分"对照"本身带有混杂因素，部分内容来自推断而非原文测量。你必须先审计数据，再决定每一行能否用于某项计算。**不允许静默修正或静默丢弃**：每一次排除、更正或假设都要在审计表里留下记录，并在敏感性分析中检验它对结论的影响。

## 路径约定

- 代码写到 `/app/coding/<name>.py`（必须是普通文件，不能建成同名目录；不能放在 `/app` 根目录或 `results/` 里）。从空的 `/app/results/` 开始，运行 `/app/coding/` 下的代码必须能重新生成全部结果。
- 可复核的结果写到 `/app/results/`（只用复数目录名）；图写到 `/app/results/figures/`。
- 最终报告写到 `/app/report.md`。
- **禁止**使用 `/app/result/`（单数目录）。

## 目标任务

在未活化烷基烯烃的电还原氢化中，若把 NiBr₂·dtbpy 视为促进 Si–Cl 键单电子断裂的电子中介，仅凭 Ph₃SiCl 加入后 Ni(II)/Ni(I) 还原电流增大，是否足以证明 Ni 直接参与了 Si–Cl 活化？考虑到 ¹⁹F NMR 显示 TMSCl 或 TMSBr 在 TBABF₄ 存在下即使不通电也会迅速转化为 TMSF，应如何区分电流变化反映的是 Ni 介导的 Si–Cl 活化、氯硅烷/氟盐背景反应、氟硅烷生成后的直接电极还原，还是其他化学活化路径？与镍电催化交叉脱氢胺化等文献相比，哪些 CV、控制电解、动力学、光谱或中间体捕获证据才足以支持"镍作电子中介"，而不是"电极直接还原或背景化学主导"？

请在沙盒里用**现有数据能支持的定量分析**检验上述问题。每一个机理判断都要回溯到具体的行和具体的数值，并说明结论成立和失效的条件。现有数据无法回答的部分，必须明确标为"缺失证据"，不能用推理补齐。

## 必须完成的分析

下面每一步的结果都要落到对应的产物文件里。所有电流统一以 µA 计、电位统一以 V vs Ag/Ag⁺ 计；`potential_abs_V` 列是电位的绝对值。

### 1. 数据审计

逐行审计 `observations.csv` 的全部行，并交叉核对 `nmr_19f_timecourse.csv` 与 `cv_peaks.csv`。至少需要判断以下几点：

- 每一行属于哪类实验：Ni(II)/Ni(I) 电位下的 CV 滴定、电位扫描序列、无 Ni 的电化学对照、仅 ¹⁹F NMR 的无电行、无电对照、Table 1 制备电解条目。只有和 CV 测量同一口径的行，才能进入 CV 电流拟合。
- 字段的单位或语义是否和列名不符，例如把百分数填进了 mM 列。
- 条件标签和数值字段是否冲突。
- 是否有数值完全相同的重复录入。重复录入不是独立重复，不能重复计入拟合。
- 观测表里的氟硅烷浓度与 ¹⁹F NMR 结论是否矛盾。
- 哪些"对照"同时改变了不止一个变量（混杂对照）。
- 哪些行是"推断"而非"测量"。

### 2. 峰位关系

利用 `cv_peaks.csv` 计算各 Ni 波相对 Ph₃SiCl 还原（Ep/2）的电位差，并判断：在每个 Ni 波的电位下，硅烷能否在电极上直接被还原（热力学上是否可及）。这决定了哪个电位下"直接电极还原"可以被忽略，哪个电位下无法和 Ni 的贡献分离。

### 3. ¹⁹F NMR 背景动力学

把 TMSCl 与 TMSBr 的无电时程视为向平台值的一级趋近：f(t) = f_plat·(1 − e^(−k·t))，其中 f_plat 取 720 min 的值。

- 用 3 min 的数据估计表观速率常数 k（min⁻¹）和半衰期。
- 若 3 min 的值已经等于平台值，则把 3 min 的值取为 f_plat − 0.5（NMR 分辨率按 0.5 个百分点计），由此给出 k 的**下限**，并标记为下限。
- 讨论平台值远低于 100% 而 BF₄⁻ 大大过量这一事实，说明了氟源的什么性质。
- 讨论这一背景反应的时间尺度和 CV 测量、制备电解（10 h）各自的时间尺度之间的关系。
- Ph₃SiCl 的 NMR 行需要单独评估其证据身份：它是测量值还是推断值？

### 4. 浓度级数

只用通过审计、口径一致的 CV 行（|E| = 1.82 V，TBABF₄ 存在，有扫描）：

- **Ph₃SiCl 序列**（Ni 1.0 mM）：分别对**总电流**和**超额电流** Δi = i − i(Ni-only 基线) 做 log–log 线性回归，给出级数、95% 置信区间（t 分布）和 R²。说明两者为什么不同，哪一个才是机理上有意义的级数。
- **Ni 序列**（Ph₃SiCl 20 mM）：给出 log–log 级数和 95% 置信区间。另外分别用全部点和 Ni ≤ 0.5 mM 的两点，对 i 与 [Ni] 做线性外推，求 [Ni] → 0 的截距。讨论非零截距意味着什么，以及数据里是否存在能直接检验它的对照。
- 把得到的级数和简单 EC′ 催化（催化电流对催化剂浓度为一级）的预期作比较。

### 5. 竞争模型比较

拟合子集与第 4 步相同（|E| = 1.82 V、TBABF₄ 存在、有扫描、已去除重复录入的 CV 行，包含预生成 TMSF + Ni 的那一行）。用普通最小二乘拟合下列线性模型，响应为 `current_uA`，每个模型都含截距：

| model（名称必须完全一致） | 特征 | 含义 |
|---|---|---|
| `Ni_mediator_SET` | Ni_mM × Ph3SiCl_mM | Si–Cl 特异的 Ni 中介 |
| `Ni_any_silane` | Ni_mM × (Ph3SiCl_mM + 预生成 TMSF 浓度) | Ni 与任意硅烷（Cl 或 F）的非特异作用；预生成 TMSF 浓度仅对 preformed TMSF 那一行取其 TMSF_mM，其余行取 0 |
| `fluoride_background` | TMSF_mM（按观测表原值） | 氟硅烷背景驱动 |
| `direct_electrode_reduction` | 无额外特征（仅截距） | 在固定电位下，与 Ni 无关的恒定直接还原或背景电流 |
| `mixed_nonunique` | Ni_mM × Ph3SiCl_mM 与 TMSF_mM | 混合机理 |

记号与指标：

- k = 回归系数个数 + 1（方差）。
- AIC = n·ln(SSE/n) + 2k。
- AICc = AIC + 2k(k+1)/(n−k−1)。
- ΔAICc 相对最优模型计算；Akaike 权重由 AICc 计算。
- 留一交叉验证 RMSE（LOO-RMSE）。
- 每个模型还要报告绝对残差最大的那一行。

完成以下检验：

- **特异性检验**：比较"预生成 TMSF + Ni"相对 Ni-only 基线的电流增量与"Ph₃SiCl 20 mM + Ni"的电流增量，给出比值。讨论 Si–F 键与 Si–Cl 键的差异会让这个比值对"Si–Cl 单电子断裂"这一具体主张产生什么影响。
- **敏感性分析**：把 Ph₃SiCl 行的 `TMSF_mM` 按 ¹⁹F NMR 结论改为 0 后，重新拟合涉及 TMSF 的模型，报告最优模型和 ΔAICc 是否改变。
- **可辨识性判断**：按 ΔAICc < 2 视为不可区分。

### 6. 电位依赖与重叠扣除

对 Ni 1.0 mM、Ph₃SiCl 20 mM 的电位序列，整理电流随电位的变化，解释其中的非单调性。

在 Ni(I)/Ni(0) 电位下，用"无 Ni、Ph₃SiCl 20 mM"的直接还原电流作为该电位下直接还原贡献的**下界**：更负的电位只会让直接还原电流更大或不变。由此给出 Ni 相关电流占比的**上界**。说明这个上界依赖哪些假设，以及缺少哪条对照才能把上界变成估计值。

### 7. 控制实验与证据矩阵

把每一项现有对照和每一项缺失的关键证据列成矩阵，状态只能取 `present_valid`、`present_confounded`、`present_label_conflict`、`assumption`、`missing` 之一。至少覆盖以下各项：

- 在 Ni(II)/Ni(I) 电位下无 Ni 的硅烷对照
- 有 Ni 且无 BF₄⁻ 的硅烷对照
- 无 BF₄⁻ 的硅烷单独对照
- 替代电解质
- 无电对照
- 预生成 TMSF + Ni
- 预生成 TMSF 的直接还原
- 电位序列
- 扫速依赖
- 电极材料依赖
- 分隔池
- 化学计量的 Ni(I)/Ni(0) 与硅烷反应
- EPR / UV–vis / 快速混合中间体捕获
- 自由基钟或硅自由基捕获
- Ph₃SiCl 的 ¹⁹F 稳定性
- 法拉第效率

对每一项写明：它能区分哪两类机理，在现有数据下对结论起什么作用。

### 8. 判定阈值与结论分级

为"支持 Ni 作电子中介"给出**可证伪的数值或逻辑判据**，至少 5 条。可参考的方向包括：超额电流对硅烷与 Ni 的级数、预生成 TMSF 特异性比值的阈值、直接还原占比的上限、无 BF₄⁻ 时增强是否保留、扫速依赖形态、中间体证据等。逐条判定 `pass`、`fail` 或 `untestable`（现有数据无法检验）。

由此给出分级结论，分别针对：Ni(II)/Ni(I) 电位下的电流增大、Ni(I)/Ni(0) 电位下的增强、"Si–Cl 特异 SET"这一具体主张。每一项的取值只能是 `compatible`（相容）、`supports`（支持）、`proves`（证明/排除）之一，并且必须能由判据表推导出来。

## 主产物（文件名与列名必须一致，可以增加列）

1. `/app/results/data_audit.csv`：覆盖 `observations.csv` 的全部行。
   - 列：`experiment`, `row_class`, `used_in_cv_fit`（yes/no）, `issue_flags`, `action`, `notes`。
   - `issue_flags` 用分号分隔，没有问题时填 `none`。
2. `/app/results/cv_peak_summary.csv`
   - 列：`species`, `peak_label`, `Ep_V_vs_AgAg+`, `delta_vs_Ph3SiCl_Ephalf_V`, `direct_silane_reduction_accessible`（yes/no）。
3. `/app/results/nmr_19f_summary.csv`
   - 列：`substrate`, `time_min`, `electricity`, `BF4_present`, `TMSF_pct`, `plateau_pct`, `k_app_per_min`, `k_bound_type`（`estimate`/`lower_bound`/`na`）, `t_half_min`, `evidence_status`（`measured`/`inferred`）。
   - 必须有一行 `substrate` 为 `TMSCl`、`electricity` 为 `no`、`time_min` 为 `3`。
4. `/app/results/concentration_orders.csv`
   - 列：`series`, `response`（`total_current`/`excess_current`/`linear_extrapolation`）, `n_points`, `order`, `ci95_low`, `ci95_high`, `r2`, `intercept_uA`。
   - Ph₃SiCl 序列至少有总电流和超额电流两行；Ni 序列至少有一行级数和两行外推截距。
5. `/app/results/model_fit_aic.csv`：一行对应一个模型，包含上表全部五个模型名，外加敏感性分析的重拟合行（model 名加后缀 `__nmr_corrected`）。
   - 列：`model`, `features`, `n`, `k`, `sse`, `aic`, `aicc`, `delta_aicc`, `akaike_weight`, `loo_rmse`, `max_abs_residual_experiment`, `evidence_needed`。
6. `/app/results/specificity_test.csv`
   - 列：`comparison`, `delta_i_uA`, `ratio`, `interpretation`。
7. `/app/results/potential_dependence.csv`
   - 列：`potential_abs_V`, `current_uA`, `assigned_process`, `direct_reduction_lower_bound_uA`, `ni_fraction_upper_bound`。
8. `/app/results/evidence_matrix.csv`
   - 列：`control`, `status`, `rows_used`, `quantitative_result`, `discriminates_between`, `effect_on_verdict`。
9. `/app/results/decision_criteria.csv`
   - 列：`criterion`, `threshold`, `observed_value`, `outcome`（`pass`/`fail`/`untestable`）, `failure_condition`。
10. `/app/results/verdict.json`：必须包含以下键（数值键必须和上面 CSV 中的对应值一致）：
    - `current_increase_sufficient`（bool）
    - `claim_level_NiII_NiI_enhancement`
    - `claim_level_NiI_Ni0_enhancement`
    - `claim_level_SiCl_specific_SET`
    - `direct_reduction_excluded_at_1p82V`（bool）
    - `direct_reduction_excluded_at_2p55V`（bool）
    - `fluoride_background_excluded`（bool）
    - `models_identifiable_dAICc_gt_2`（bool）
    - `best_model`
    - `excess_current_order_Ph3SiCl`
    - `order_Ni`
    - `tmsf_specificity_ratio`
    - `ni_fraction_upper_bound_2p55V`
    - `tmscl_k_app_per_min`
    - `missing_decisive_controls`（列表）
11. 图：`/app/results/figures/` 下至少 4 张 PNG，分别展示：Ph₃SiCl 滴定（总电流与超额电流，log–log）、Ni 序列与外推、各模型残差（标出 preformed TMSF 行）、¹⁹F NMR 趋近平台曲线。

## 报告要求（`/app/report.md`）

报告必须是完整的论证正文，不是交卷回执。至少包含以下内容：

1. **核心判断**：开头直接回答"是否足以证明"（是/否），并给出分级结论。
2. **数据审计结论**：发现了哪些问题，各自如何处理，以及处理方式对结论的影响。
3. **定量证据**：逐项引用 `results/` 中的具体数值（级数及置信区间、特异性比值、ΔAICc、Akaike 权重、上界、k 值），并解释每个数值在机理上意味着什么。
4. **竞争解释**：逐一讨论 Ni 介导 Si–Cl SET、Ni 与硅烷的非 SET 化学作用（如 Lewis 酸夺卤、物种转化）、氯硅烷/氟盐背景、氟硅烷直接电极还原四类解释。说明现有数据各自支持、削弱还是无法区分它们。
5. **文献对照**：与镍电催化交叉脱氢胺化等体系相比，说明那些体系用了哪些证据类型来确立 Ni 中介，本体系缺少哪些。文献只能作为证据强度的参照，不能把其他体系的机理直接套用到本体系。
6. **判据与失效条件**：给出判据表，以及会推翻本报告结论的具体实验结果。
7. **可复现实验矩阵**：说明还需要补做哪些实验（条件、变量、预期区分结果），优先级按"区分力 ÷ 成本"排序。
8. **证据身份**：明确区分题目或数据中给定的事实、文献类比证据、本报告自己的推断和假设。语言要克制，严格区分"相容""支持""证明/排除"。

## 评分

产物只能出现在 `/app` 下。评分分两层，两层都计入结果：

1. **程序检查**：独立地从 `/app/data` 重算关键量（审计分类、拟合子集与 n、两种口径的级数及置信区间、外推截距、¹⁹F 速率常数及其上下限类型、各模型的 SSE/AIC/AICc/LOO、特异性比值、上界），在一定容差内和你的结果表核对；检查 `verdict.json` 和各 CSV 是否一致，判据表是否能推导出分级结论，以及从空目录重跑 `/app/coding/` 是否能复现结果。
2. **LLM judge**：独立的 LLM judge 阅读 `/app/report.md`，按论证质量评分，包括核心判断是否写清、计算证据是否被正确地解释成结论、竞争解释是否完整、结论成立与失效的条件是否可复核。

把正文只留在对话里、只写交卷回执、只写待办清单、只写"文件已写好"，都不算完成报告。
