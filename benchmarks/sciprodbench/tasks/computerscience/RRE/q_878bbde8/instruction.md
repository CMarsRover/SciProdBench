# HVI：压缩与重排序贡献

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/paper_data.json` — email-EuAll、wiki-Talk、soc-LiveJournal、roadNet-CA、com-DBLP 上 CSR / HVI 的查询时间、内存、LLC miss 与压缩比，以及表示说明
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 Network Repository 与 LDBC 的 15 个公开图上，HVI 相对 adjacency list 和 CSR 在 edge existence、triangle counting、PageRank 等查询中的加速，究竟主要来自区间编码降低内存占用、压缩邻接表示和减少 cache/LLC miss，还是来自顶点重排序本身改善邻接访问局部性？在相同硬件、编译器、线程数、查询集合、图预处理和实现优化下，能否通过原始 CSR、重排序 CSR、仅区间编码表示、HVI full、UI 表示和不同重排序策略的对照，复核 runtime、LLC miss、memory footprint、compression ratio、分支预测失败和查询正确性，从而分离“表示压缩贡献”与“重排序贡献”？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/graph_performance.csv` — 至少含 `graph`, `method`, `time_ms`, `memory_MB`
- `/app/results/memory_comparison.csv` — 至少含 `graph`, `csr_memory_MB`, `hvi_memory_MB`
- `/app/results/speedup_summary.csv` — 至少含 `graph`, `speedup_x`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
