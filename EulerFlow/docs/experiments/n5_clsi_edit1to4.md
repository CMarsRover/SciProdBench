# 实验记录：Edit 1-4 在复杂任务上的 N=5 复测

> 日期：2026-05-22
> 分支：`optimize/harness-v5`
> 配置：commit `4a7e568`（4-commit fan-out 基线）+ 4 个 prompt Edit（Task Strategy 分流 / Subtask complexity 表 / Turn sequence 0-item 分支 / Output Style phase-gated 压缩）
> 任务：CLSI 药敏判读 + MDR 定义叠加时自动化系统在断点附近误差的累积放大与生效条件
> 关联方法论：[ab_analysis_guide.md](ab_analysis_guide.md)

---

## 一、实验背景

Edit 1-4 设计目标：
- 单事实任务：跳过 plan init、压缩中间过程，命中"决策表行 1"
- 复杂任务：plan items 仍约 4、mean_width 仍 ~2.3、output 17K → 8-10K

第一次 #2 跑（Prior_#2, `a34be6bd...154542`）给出的指标 vs commit4 baseline：
- Cost +55%、Output tokens +73%、Worker turns +110%、max_width 翻倍、Plan items +140%、出现 dups 与新增 root id "1"

仅凭这 1 次 run，初步判断为"复杂任务上回归"。但单 run 不构成方向性证据——需复测确认。

---

## 二、实验设定

| 项 | 值 |
|---|---|
| 同任务 | CLSI/MDR 折点误差累积（同 task_description）|
| 配置版本 | 4-commit baseline + Edit 1-4（不变）|
| 复测次数 | 5 次（含 Prior_#2 在内）|
| 基线对照 | commit4 baseline 1 次（`3b6d3aa4...140238`）|
| 评估方法 | [ab_analysis_guide.md](ab_analysis_guide.md) 中四段脚本，取中位数与极差 |

5 次 run 的目录后缀（按时间序）：

| 标签 | 目录后缀 |
|---|---|
| Prior_#2 | `clsi newsingle_task_a34be6bd-6b4e-4d94-957e-fde8a134ef3c_20260522_154542` |
| A | `single_task_53eefdb7-b4fa-4db4-9efe-7c70d28c47a2_20260522_164027` |
| B | `single_task_e75610af-c12b-453b-b141-4bd283f37d6d_20260522_164032` |
| C | `single_task_cf5e8023-d03b-4e72-ab1c-4ba96af74d66_20260522_171332` |
| D | `single_task_f00d2dd9-1d5e-44b4-a6fd-63543b615279_20260522_171335` |

---

## 三、原始数据（每 run 全指标）

```
run                cost    output   w_turns   w_tools    w_mean     w_max edit_plan    scrape    search     items     roots      dups  wall_min  rep_chars     cites      urls
commit4_base       0.45     19834        10        23      2.30         4         8         9         8         5         1         0     35.60     10641       184         7
Prior_#2           0.69     34329        21        57      2.71         8        14        20        26       11         2         1     25.53     14183       251        15  ← outlier
A_53eefdb7         0.34     19266         9        23      2.56         6         8         9         7         5         1         0     11.86     12728       164        10
B_e75610af         0.48     20150        14        25      1.79         4         7        10        10         5         1         0     13.40     12606       221         9
C_cf5e8023         0.33     15708        11        21      1.91         3         8         7         8         5         1         0     10.05      9940       209         7
D_f00d2dd9         0.42     19079        11        24      2.18         4         7        11         8         5         1         0     11.41     12350       172        10
```

---

## 四、中位数对照（Edit 1-4 N=5 vs commit4 baseline N=1）

| 指标 | baseline | 中位数 | 中位 Δ% | 极差 | 判定 |
|---|---|---|---|---|---|
| **Wall (min)** | 35.6 | **11.9** | **-67%** | [10.0, 25.5] | ⭐ **真改善（5/5 击败 baseline）** |
| Cost ($) | 0.45 | 0.42 | -5% | [0.33, 0.69] | ~ 持平 |
| Output tokens | 19,834 | 19,266 | -3% | [15.7K, 34.3K] | ~ 持平 |
| Worker turns | 10 | 11 | +10% | [9, 21] | ~ 持平 |
| Worker total tools | 23 | 24 | +4% | [21, 57] | ~ 持平 |
| Worker mean width | 2.30 | 2.18 | -5% | [1.79, 2.71] | ~ 持平 |
| Worker max width | 4 | 4 | 0% | [3, 8] | ~ 持平 |
| edit_plan | 8 | 8 | 0% | [7, 14] | ~ 持平 |
| scrape | 9 | 10 | +11% | [7, 20] | ~ 持平 |
| search | 8 | 8 | 0% | [7, 26] | ~ 持平 |
| Plan items | 5 | 5 | 0% | [5, 11] | ~ 持平 |
| Plan roots | 1 | 1 | 0% | [1, 2] | ~ 持平 |
| dups | 0 | 0 | 0% | [0, 1] | ~ 持平 |
| Report 字数 | 10,641 | 12,606 | +18% | [9.9K, 14.2K] | ✅ 略升 |
| Citations | 184 | 209 | +14% | [164, 251] | ✅ 略升 |
| Unique URLs | 7 | 10 | **+43%** | [7, 15] | ✅ 升 |

---

## 五、三条关键发现

### 5.1 ⭐ 墙钟 -67%：唯一通过 N=5 robust 验证的真效益

5 次 run 的 wall 排序：`[10.0, 11.4, 11.9, 13.4, 25.5]` min，**全部低于 baseline 35.6 min**。

零假设"Edit 1-4 对墙钟无影响"下 P(5/5 全低于 baseline) = (½)⁵ = **3.1%**，可拒绝零假设。

中位数 -67%、最差 -28%、最优 -72%。即使考虑 baseline N=1 可能本身偏 +1σ 高，5/5 击败 baseline 这一现象仍强烈支持"Edit 1-4 系统性缩短墙钟"。

机制推测：Edit 1（单事实分流）+ Edit 3（0-item 分支合法化）+ Edit 4（phase-gated 压缩）联合让 worker 把工作打包得更紧凑，给底层 `asyncio.gather`（Commit 1）更多并行机会。

### 5.2 Plan thrash 是低频尾事件（频率 ~20%）

Prior_#2 是 **N=5 中唯一**出现 plan 异常的 run：
- roots=2（出现 id "1" 补查支）
- dups=1（subtask 0.5 文本重复 0.4）
- cancel=1

其余 4 次 plan 全部 clean（5 items / 1 root / 0 dups）。

按 prompt 设计，id "1" 是合法补查分支——"出现"本身不是 bug。但 Prior_#2 走该分支时**同时带来 plan 描述重复**，说明模型在补查路径上对计划状态把握偏弱。

频率 1/5 ≈ 20%，构成**尾风险**而非"失控"。不需回滚 Edit 2。

### 5.3 其余差异全在变异内

Cost、Output、Worker turns、edit_plan、fan-out 强度、Plan 结构——所有中位数 Δ% 都在 ±11% 内。前一轮基于 Prior_#2 单 run 写下的所有"+55% / +73% / +110% / max 翻倍"判断，**全部是该单 run 的 outlier 表征**，不构成方向性效应。

---

## 六、方法论教训

### 6.1 单 run 不可下方向性结论

Prior_#2 在每一个数值指标上都是 5 个 run 的极端高尾。若仅以它为证据：
- ❌ "Edit 1-4 让 cost +55%" → 真值 -5%
- ❌ "Output +73% 证明 phase-gated 失败" → 真值 -3%
- ❌ "Plan 树膨胀失控" → 4/5 干净
- ❌ "fan-out max 翻倍" → 中位数未变

教训：**任何 prompt/harness 改动的方向性效应判定，必须 N≥3 才能开始解读；N=1 只能用来发现"出现了什么新现象"，不能下"是否变好"结论**。

### 6.2 中位数 + 极差 > 均值 + 标准差

在小样本（N=5）且明显有 outlier 的情况下，均值会被 outlier 拉偏。**报告中位数 + min/max 极差**比报告 mean ± stdev 更稳健、更可读。

### 6.3 Baseline 也需要 N≥3

本实验有一个未消除的混杂：**baseline 仅 N=1**。35.6 min 是否本身偏 +1σ 不知。若 baseline 真实分布是 18-25 min，那"-67%"会缩成"-30%"，仍是改善但量级不同。

下次发布"X% 改善"结论前，baseline 必须复测到至少 N=3。

### 6.4 区分"低频合法路径"与"高频失控行为"

Prior_#2 走的 id "1" 补查支是 prompt 设计内允许的路径。它的出现频率 1/5 ≈ 20% 应理解为"模型在判断需要补查时合法触发"，不是缺陷。

但同一 run 上叠加的 plan dups 是真正的 thrash 信号——**"出现一个 outlier" 可能混合 1 个合法决策 + 1 个真实 bug**，必须拆开分析，不能整体打成"失败 run"。

---

## 七、未解决问题

| 编号 | 问题 | 优先级 | 处置 |
|---|---|---|---|
| Q1 | baseline 仅 N=1，墙钟 -67% 量级未定 | 高 | 跑 commit4 baseline × 3-5 次，确定真实分布 |
| Q2 | 报告质量代理指标（字数/引用/URL）不等于真质量 | 中 | 建 5-10 项 rubric，对 baseline 与 Edit 1-4 中 3 个 run 盲评 |
| Q3 | Plan thrash 20% 频率是否可降 | 低 | 当前不需动 prompt；若未来频率升至 ≥40% 再考虑 |
| Q4 | Output tokens 极差 [15.7K, 34.3K] 是否预示 Edit 1-4 引入更大方差 | 中 | 需对比 baseline N=3+ 的极差 |
| Q5 | 单事实任务（#1 反例题）的复测 | 中 | 同步跑 N=5，确认 escape hatch 行为也稳定 |

---

## 八、当前结论

**Edit 1-4 在复杂 CLSI 任务上是净增益**，但唯一通过 N=5 robust 验证的效益是**墙钟 -67%**。其余指标在变异范围内持平。

不撤销 Edit 1-4 中任何一条；不引入新的 prompt 改动；优先消除 Q1（baseline 复测）后再做下一步决策。

---

## 附录：分析复现命令

```bash
# 一次性跑 N=5 全表（脚本嵌在 ab_analysis_guide.md 中）
# 注意：以下三个脚本不在 scripts/ 目录中，需将 ab_analysis_guide.md 中的内联代码
# 手动保存为对应文件后才能运行
python scripts/analyze_turns.py logs/single_task_tests/*/task_*.json
python scripts/decode_turn_composition.py logs/single_task_tests/*/task_*.json
python scripts/compare_reports.py logs/single_task_tests/*/report_*.md
```

完整聚合脚本（输出本文档表 3 的格式）见本次会话产出，可固化为 `scripts/n5_summary.py`。
