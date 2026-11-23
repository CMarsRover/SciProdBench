# DENV-2 cvcDNA 环状性与 RT 因果

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/source_contig_inventory.csv` — CCDENV21 中 DENV-2 匹配 contig 的重叠、跨 junction reads 与 graph 支持
- `/app/data/nuclease_gradient_controls.csv` — ExoV / RNase / DNase 梯度与线性/环状 spike-in 回收
- `/app/data/residual_origin_controls.csv` — mock / 灭活病毒 / 洗涤时间 / 无细胞提取 / RT 抑制对照
- `/app/data/junction_validation_plan.csv` — 环状 junction 与物理形态验证项目清单
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 C6/36 细胞 DENV-2 持续感染体系中，若 Exonuclease V 消化后仍能检测到少量 DENV-2 相关 DNA 片段，且 metagenomic assembly 从大量 contigs 中仅识别出极少数病毒匹配 contigs，其中部分候选 cvcDNA 仅依赖短末端重叠或局部拼接证据，这是否足以证明这些序列是宿主逆转录酶参与生成的环状 vcDNA/cvcDNA？还是仍可能由接种病毒残留、线性病毒 DNA 或 RNA-DNA 中间体残留、Exonuclease V 消化不完全、非特异 PCR 扩增、RCA/Phi29 偏倚、低丰度 reads 的随机组装伪影或宿主 EVE 相关片段造成？应如何通过无感染接种残留对照、RNase/DNase/Exonuclease V 梯度消化、RT 抑制、线性/环状 spike-in、junction-spanning PCR、inverse PCR、long-read/targeted sequencing、read-pair 跨 junction 证据和 5′/3′ 末端物理结构验证，区分“RT 介导环状 vcDNA”与“线性残留或组装伪影”？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。可执行对象是 contig 支持表、核酸酶梯度、残留/RT 对照与验证阶梯，而不是重做湿实验测序。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/contig_artifact_risk.csv` — 至少含 `contig_id`, `artifact_risk_score`
- `/app/results/nuclease_spikein_recovery.csv` — 至少含 `treatment`, `exoV_specificity_pass`
- `/app/results/cvcdna_evidence_ladder.csv` — 至少含 `test`
- `/app/results/rt_causality_controls.csv` — 至少含 `condition`, `rt_specific_junction_reduction`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
