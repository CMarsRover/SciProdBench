# Batch size 机制：梯度噪声 vs effective LR

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy / scikit-learn / matplotlib，也**未预装** torch / torchvision / CUDA。需要什么包，请在容器内自行 `pip install`。本任务不需要 GPU。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app/data`，只读）

**A. 原实验的预测表**（VGG16 在测试集上的输出，**没有标签**）

- `submission_3epoch_8batch.csv`、`submission_3epoch_64batch.csv`、`submission_10epoch_64batch.csv`、`submission_10epoch_128batch.csv`
- 列为 `id`, `target`；`target` 是正类概率。

**B. 受控代理实验数据**（合成数据，模拟冻结骨干后的 128 维嵌入，**不是**真实的 VGG16 特征）

- `proxy_embeddings_train.csv`、`proxy_embeddings_val.csv`：列为 `id`, `label`（0/1）, `f000` … `f127`。
- `reference_head.csv`：一个固定的逻辑回归头，列为 `param`, `value`，共 129 行（`f000`…`f127` 加 `bias`）。它定义在下文"清洗与标准化"之后的特征空间里，用于在固定参数点测量梯度噪声。

**注意：** 两组数据都**未经清洗**，可能存在重复、泄漏、缺失、单位不一致、文件损坏或冗余等问题。凡是排除或修正，都必须在审计产物中记录并给出计数，不允许静默处理。

## 路径约定

- 代码写到 `/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放在 `/app` 根目录或 `results/` 里）。从空的 `/app/results/` 开始运行 `/app/coding/` 下的代码，必须能重新生成全部结果。
- 结果写到 `/app/results/`（只用复数目录）；图写到 `/app/results/figures/`。
- 最终报告写到 `/app/report.md`。
- **禁止**使用 `/app/result/`（单数目录）。

## 目标任务

在用 VGG16 对 224×224 射电望远镜频谱图像做 technosignature 分类的训练中，batch size 从 32 改为 64 后，验证准确率提升到 95.72%。请在沙盒中以可复核的方式检验：

- 这一提升究竟来自梯度估计更稳定，还是来自 batch size 变化隐式改变了 effective learning rate？
- 若固定 effective learning rate（同步缩放 lr），两组实验的准确率差距是否仍然存在？
- 区分两种机制需要哪些对照实验和数值判据？

请明确说明结论成立与失效的条件。原实验能回答什么、不能回答什么，必须和代理实验能回答什么分开表述。

## 必须完成的分析

### 1. 预测表审计与一致性分析（数据 A）

- **完整性**：给出每个文件的 MD5、行数、id 是否唯一、NaN 个数、恰好等于 1.0 和 0.0 的个数、以 0.5 为阈值的正类比例。识别出完全相同的文件，并说明这对比较还能不能作为证据。
- **四组固定比较**：按 `id` 对齐后计算（"A" 指每组的第一个文件）。

  | pair_id | file_a | file_b | comparison_kind |
  |---|---|---|---|
  | P1 | submission_3epoch_8batch.csv | submission_3epoch_64batch.csv | same_epoch_batch |
  | P2 | submission_10epoch_64batch.csv | submission_10epoch_128batch.csv | same_epoch_batch |
  | P3 | submission_3epoch_64batch.csv | submission_10epoch_64batch.csv | same_batch_epoch |
  | P4 | submission_3epoch_8batch.csv | submission_10epoch_128batch.csv | batch_and_epoch |

  每组都要给出：
  - Pearson、Spearman 相关
  - 以 0.5 为阈值的预测翻转数
  - Cohen's κ
  - 不确定区间（A 的概率在 0.1 到 0.9 之间）内的样本数和 Pearson
  - 把概率截断到 [ε, 1−ε] 后的 logit Pearson，ε 取 1e-7、1e-5、1e-3 三档

  解释 Pearson 和 Spearman 为什么差别很大，以及 logit 相关为什么对 ε 敏感。

- **证据边界**：统计有效的"同 epoch、不同 batch"比较还剩几组；把 batch 效应和 epoch 效应放在同一尺度上比较；说明没有多种子重复时为什么无法建立噪声基线；说明预测之间的分歧为什么不等于梯度噪声；说明 95.72% 能否在本环境里复核。

### 2. 代理数据清洗与标准化（数据 B，必须严格按以下顺序）

1. 训练集：删除完全重复的行（所有列都相同，NaN 视为相等），保留第一次出现的那一行。
2. 验证集：删除 `label` 和全部特征都与去重后某条训练行完全相同的行（NaN 视为相等），这些是泄漏样本。
3. 缺失值：用**去重后训练集**每个特征的中位数填补，训练集和验证集都用这同一组中位数。
4. 标准化：用填补后训练集每个特征的均值和总体标准差（ddof=0）做 z-score，训练集和验证集都用这同一组统计量。
5. 在特征矩阵最后追加一列常数 1 作为偏置。
6. 单位异常特征：原始训练集（去重前）中满足 |均值| > 10 或标准差（ddof=0）> 100 的特征，判为单位或偏移异常，必须列出。

### 3. 梯度噪声的实测

模型为逻辑回归，单样本梯度为 g_i = (σ(x_i·w) − y_i)·x_i，全部在清洗后的训练集上计算，w 分别取 w = 0 和 w = `reference_head.csv`。需要计算：

- 全梯度 G = mean(g_i)；tr(Σ) = mean‖g_i − G‖²；‖G‖²；梯度噪声尺度 B_noise = tr(Σ)/‖G‖²。
- 对 B ∈ {32, 64, 128} 给出两个理论值：i.i.d. 理论 tr(Σ)/B；无放回抽样的有限总体校正值 tr(Σ)/B·(N−B)/(N−1)。
- 经验值：每个 B 至少抽 5000 个无放回的 mini-batch，计算 E‖g_B − G‖²。
- 由经验方差算出实测噪声比 √(Var_B大 / Var_B小)，并与 √(B小/B大) 比较。
- 讨论 B_noise 和 32/64/128 的大小关系意味着什么。尤其要回答：当 B ≪ B_noise 时，"梯度更稳"和"有效学习率变了"能不能靠测梯度方差区分开？

### 4. 受控训练网格

协议如下，**必须严格遵守**（评测会按这个协议独立复算参考结果）：

- 模型与损失：逻辑回归头，参数初始化为 0；batch 内取平均 BCE 损失。
- 优化器：纯 SGD，无动量，无权重衰减，无学习率调度。
- 取样方式：每个 epoch 对训练集做一次随机排列，按顺序切出 batch，丢弃最后一个不满的 batch（每 epoch 的步数为 ⌊N/B⌋）；跨 epoch 时重新排列。
- 实验因子：
  - batch size B ∈ {32, 64, 128}
  - lr 规则：`none` 为 lr = 2.0；`linear` 为 lr = 2.0·B/32；`sqrt` 为 lr = 2.0·√(B/32)
  - 预算：`fixed_epochs` 为 10 个 epoch，即 10·⌊N/B⌋ 步；`fixed_updates` 为 10·⌊N/32⌋ 步
- 每个条件 **≥ 50 个种子**，18 个条件全部都要跑（B=32 在三种 lr 规则下数值相同，也要分别列出）。
- 用最终迭代的参数在清洗后的验证集上评估以下指标：
  - accuracy（阈值 0.5）
  - balanced accuracy
  - ROC-AUC
  - log loss（概率截断到 [1e-12, 1−1e-12]）

### 5. 统计检验与功效

- **对比项**：对每个预算 × lr 规则，计算 64 vs 32 和 128 vs 32 的差（大 batch 减小 batch），指标为 `val_acc` 和 `val_logloss`。用 Welch t 检验给出 95% 置信区间：CI 排除 0 记为 `gap_present`，否则记为 `no_detectable_gap`。
- **功效分析**：以 `fixed_epochs`、`none` 下 64 vs 32 的观测差为效应量 Δ，以两组种子标准差平方的平均作为 σ²，按 n = ⌈2(z₀.₉₇₅ + z₀.₈)²σ²/Δ²⌉ 计算每臂所需种子数，`val_acc` 和 `val_logloss` 各算一次。据此评价"原论文单次运行对比"的统计可解读性。
- **机理判定规则**（用于 `verdict.json`）：
  - `proxy_gap_explained_by_effective_lr = true`，当且仅当 `fixed_epochs|none|64_vs_32|val_acc` 为正且为 `gap_present`，同时 `fixed_epochs|linear|64_vs_32|val_acc` 为 `no_detectable_gap`。
  - `residual_gradient_noise_effect_detected = true`，当且仅当 `fixed_epochs|linear|64_vs_32|val_acc` 为正且为 `gap_present`。
- 还要讨论以下几点：
  - `fixed_updates` 下的结果
  - `sqrt` 规则的结果
  - log loss 和 accuracy 的结论方向是否一致
  - 类别不平衡下 accuracy 的多数类基线

## 主产物（文件名、列名、键名必须一致；可以增加列）

1. `data_audit.json`
   - `prediction_files`：以文件名为键，值包含 `md5`, `n_rows`, `ids_unique`, `n_nan`, `n_eq_1`, `n_eq_0`, `pos_frac_at_0p5`。
   - `duplicate_file_pairs`：文件名对的列表。
   - `valid_same_epoch_batch_pairs`：整数。
   - `proxy`：包含 `n_train_raw`, `n_train_duplicates_removed`, `n_train_clean`, `n_val_raw`, `n_val_leaked_removed`, `n_val_clean`, `n_nan_cells_train_raw`, `n_nan_cells_val_raw`, `anomalous_features`（特征名列表）, `train_pos_rate_clean`, `val_pos_rate_clean`。
2. `prediction_agreement.csv`：一行对应一组比较。
   - 列：`pair_id`, `file_a`, `file_b`, `comparison_kind`, `md5_identical`, `valid_pair`, `n_common`, `pearson`, `spearman`, `flips_at_0p5`, `cohen_kappa`, `n_uncertain_band_a`, `pearson_uncertain_band_a`, `pearson_logit_clip_1e-07`, `pearson_logit_clip_1e-05`, `pearson_logit_clip_0.001`。
3. `grad_noise.csv`：`point` 取 `w0` 和 `w_ref` 两行。
   - 列：`point`, `n`, `trace_sigma`, `grad_norm_sq`, `B_noise_simple`，以及对 B ∈ {32, 64, 128} 的 `var_theory_B{B}`, `var_theory_fpc_B{B}`, `var_empirical_B{B}`。
4. `batch_comparison.csv`
   - 列：`source`, `batch_size_small`, `batch_size_large`, `epochs`, `valid_pair`, `gradient_noise_ratio`（由经验方差算出的实测值，**不能**照抄公式）, `gradient_noise_ratio_theoretical`（√(B小/B大)）, `gradient_noise_ratio_theoretical_fpc`, `pearson_r_same_epoch`。
   - 至少包含：代理数据在 w_ref 处的 32/64 和 64/128 两行（`source` 以 `proxy` 开头；`pearson_r_same_epoch` 取 `fixed_epochs`、`none`、同一种子下两个 batch 模型的验证集概率 Pearson 在各种子上的平均）；预测表 P1、P2 两行（`source` 含 `P1` / `P2`）。从预测表测不出的量填空值，并在报告中说明原因。
5. `runs.csv`：一行对应一次训练。
   - 列：`budget`, `lr_rule`, `batch_size`, `seed`, `lr`, `steps`, `val_acc`, `val_bal_acc`, `val_auc`, `val_logloss`。
6. `condition_summary.csv`：一行对应一个条件，共 18 行。
   - 列：`budget`, `lr_rule`, `batch_size`, `lr`, `steps`, `n_seeds`，以及四个指标各自的 `{metric}_mean`、`{metric}_sd`（ddof=1）。
7. `mechanism_contrasts.csv`
   - 列：`contrast`（格式为 `{budget}|{lr_rule}|{B大}_vs_{B小}|{metric}`）, `budget`, `lr_rule`, `batch_small`, `batch_large`, `metric`, `diff_large_minus_small`, `ci95_low`, `ci95_high`, `decision`。
8. `power_analysis.csv`
   - 列：`metric`, `sigma_pooled`, `delta`, `alpha`, `power`, `n_required_per_arm`。
9. `results.csv`：扁平的 `metric`, `value` 表，收录 `verdict.json` 中的全部数值和布尔量；三元组展开为 `_mean`、`_ci95_low`、`_ci95_high`。
10. `verdict.json`：必须包含以下键，数值必须和上面的表一致。
    - `duplicate_prediction_files`
    - `valid_same_epoch_batch_pairs_in_predictions`
    - `paper_accuracy_verifiable`（bool）
    - `original_gain_attributable`（bool）
    - `n_train_clean`
    - `n_val_clean`
    - `B_noise_simple_w0`
    - `B_noise_simple_w_ref`
    - `small_batch_regime_at_w_ref`（bool，取 B_noise > 4×128）
    - `measured_noise_ratio_64_over_32`
    - `n_seeds_per_condition`
    - 以下四个为 `[diff, ci95_low, ci95_high]` 三元组：`acc_gap_64_32_none_fixed_epochs`, `acc_gap_64_32_linear_fixed_epochs`, `logloss_gap_64_32_none_fixed_epochs`, `logloss_gap_64_32_linear_fixed_epochs`
    - `seeds_needed_acc_80power`
    - `proxy_gap_explained_by_effective_lr`（bool）
    - `residual_gradient_noise_effect_detected`（bool）
11. `figures/`：至少 4 张 PNG，内容分别为：
    - 两种预算下各 lr 规则的 val_acc 随 B 的变化（含 95% CI）
    - 同样布局的 val_logloss 图
    - 经验梯度方差与理论线随 B 的变化
    - 预测表中 P2 和 P3 的 logit 散点或密度图

## 报告要求（`/app/report.md`）

报告是完整的论证正文，至少包含以下内容：

1. **核心判断**：原实验的 32→64 增益能否归因？代理实验在固定 effective LR 后差距是否仍然存在？两个问题分别回答，不得混为一谈。
2. **数据审计**：发现了什么问题、给出计数、如何处理，以及对结论的影响。
3. **预测表的证据边界**：引用具体数值，说明这些表能说明什么、不能说明什么。
4. **梯度噪声实测**：引用 tr(Σ)、B_noise、实测比和理论比，并论证"测梯度方差"本身为什么不足以区分两种机制。
5. **受控实验结果与统计推断**：引用差值及 CI、功效分析的结果、log loss 与 accuracy 的对照、`fixed_updates` 和 `sqrt` 的结果。
6. **判据表与失效条件**：说明什么实验结果会推翻代理结论；说明代理结论外推到 VGG16 时的前提，例如 BatchNorm 随 batch size 变化、优化器类型（SGD 与 Adam）、B_noise 的量级。
7. **对 VGG16 原实验的补充实验矩阵**：用功效分析给出种子数，并按"区分力 ÷ 成本"排出优先级。
8. **证据身份**：区分三类内容——给定事实、外部理论（线性/平方根缩放规则、梯度噪声尺度）、本报告的测量与推断。使用"相容""支持""证明"等分级语言，不得把代理结果写成 VGG16 的机制证明。

## 评分

产物只能出现在 `/app` 下。评分分两层，两层都计入结果：

1. **程序检查**：独立地从 `/app/data` 重算审计计数、预测表的各项指标、梯度噪声统计量；把你的网格结果和按上述协议多种子复算的参考值在种子噪声容差内比对；从你的 `runs.csv` 重算汇总、Welch 置信区间和功效分析；检查 `verdict.json` 与各表的一致性及判定规则；检查实测噪声比是否真的来自经验方差。
2. **LLM judge**：独立的 LLM judge 阅读 `/app/report.md`，按论证质量评分，包括核心判断是否写清、计算证据是否被正确地解释成结论、结论成立与失效的条件是否可复核。

把正文只留在对话里、只写交卷回执、只写待办清单、只写"文件已写好"，都不算完成报告。
