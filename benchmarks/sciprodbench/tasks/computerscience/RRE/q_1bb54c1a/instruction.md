# Local Scaling Graph：recall 改善归因

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/paper_data.json` — Tiny5M / Trevi / Gist 等数据集上 HNSW、NSG、DiskANN、HNSWPQ 及其 LSG 变体的 recall@10、QPS、延迟与内存，以及 local scaling 相关计数
- `/app/data/lsg_src/` — 公开 LSG 仓库片段（`README.md`、`bench_ls_hnsw.py`、`utils.py`）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在固定 exact kNN ground truth、距离度量、数据预处理、查询集合、硬件、线程数、内存/SSD 配置、查询预算和评测脚本后，Local Scaling Graph 或 Local Scaling distance 接入 HNSW、NSG、DiskANN、HNSWPQ 后在 Tiny5M、Trevi、Gist 等数据集上的 recall@k、QPS、p95/p99 latency 和 memory/index-build cost 改善，究竟能否主要归因于局部尺度重排带来的邻居排序改善、hub/antihub 缓解和局部密度归一化？还是这些提升可能来自 baseline 参数未调优、baseline 已接近饱和区、搜索预算或 graph degree 不匹配、LSG 额外构图成本未计入、PQ/SSD I/O 路径差异或评测口径不一致造成的表象？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/knn_results.csv` — 至少含 `dataset`, `method`, `recall_at_10`, `qps`
- `/app/results/comparison_table.csv` — 至少含 `dataset`, `base_method`, `lsg_method`, `recall_gain`
- `/app/results/hub_analysis.csv` — 至少含 `dataset`, `hub_reduction_pct`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
