# Phanta 1e-5% 噬菌体丰富度阈值

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/mock_phanta_profile.csv` — mock / blank / index-hop / no-template / spike-in 的相对丰度与 coverage / minimizer / read-pair 字段
- `/app/data/threshold_provenance.csv` — 论文方法中出现的丰富度截断、Phanta 版本与数据库字段
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

In Phanta-based phage-inclusive gut metagenome profiling, if viral species richness is defined using an extremely low relative-abundance cutoff such as (10^{-5}%), how can we determine whether taxa just above that threshold represent true low-abundance viral species rather than nonspecific k-mer matches, database cross-talk, index hopping, barcode leakage, or contamination? Before treating the cutoff as biologically meaningful, how should one verify whether it is a default Phanta parameter, a post-processing richness threshold, or a user-defined filter? Using a known-composition mock community, blank controls, index-hopping controls, sequencing-depth titrations, and spike-in phage genomes, what false-positive abundance, genome-coverage, minimizer-support, prevalence, and clustering patterns would be required to show that the threshold remains robust across sequencing depths and does not inflate species richness?

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。可执行对象是上述 mock / 对照 / spike-in 剖面表，而不是重跑完整 Phanta 分类器。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/threshold_provenance_check.csv` — 至少含 `item`, `value`
- `/app/results/false_positive_threshold_audit.csv` — 至少含 `sample_type`, `threshold_failure`
- `/app/results/spikein_depth_titration.csv` — 至少含 `taxon`, `monotonic_spikein_recovery`, `passes_spikein_support`
- `/app/results/evidence_requirements.csv` — 至少含 `criterion`, `passes`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
