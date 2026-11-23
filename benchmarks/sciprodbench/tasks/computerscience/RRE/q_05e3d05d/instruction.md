# TRACER：coverage–成本归因

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/paper_data.json` — Banking77 / CLINC150 的 α、coverage、teacher-agreement 与查询成本字段
- `/app/data/banking77_train.csv` — 列含 utterance 与 category
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 Banking77 等意图分类任务上，TRACER 以 teacher trace 蒸馏和 teacher-agreement 阈值 α 控制 coverage；相较依赖部署前标注数据的 LLM routing 或 learning-to-defer，在相同 teacher、accuracy/agreement 指标和推理预算下，其成本-性能优势主要来自 trace 特征迁移、acceptor 阈值目标，还是评测协议差异？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/coverage_cost_curve.csv` — 至少含 `dataset`, `alpha`, `TRACER_coverage`, `LLM_routing_coverage`, `cost_TRACER_ms`
- `/app/results/attribution_decomposition.csv` — 至少含 `dataset`, `avg_coverage_gap_vs_router`
- `/app/results/alpha_coverage_monotonicity.csv` — 至少含 `dataset`, `spearman_rho_alpha_vs_coverage`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
