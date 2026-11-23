# EST：剪枝加速归因

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/paper_data.json` — WN18RR、FB15k-237、YAGO、DBpedia、NELL 等设定下 SInC / EST 的时间、内存、speedup、剪枝率与 aPCA
- `/app/data/wn18rr/` — 公开 WN18RR 三分片
- `/app/data/fb15k237/` — 公开 FB15k-237 三分片
- `/app/data/kgdata/` — 附加 KG 文本（如 `nell.tsv`）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 YAGO、DBpedia 等大规模知识库的 generic first-order Horn rule mining 中，EST 相对 SInC 的 wall-clock 加速究竟有多少可以归因于 Entailment Cardinality Estimation / Rule Score Estimation 触发的提前剪枝，而不是 SInC 的内存瓶颈、缓存实现差异、搜索空间或规则约束不一致、observation ratio 设置、Java/C++实现差异或低 observation ratio 下估计模块本身开销不对称？在使用公开代码复核 peak memory、候选规则数、specialization 扩展数、entailment 计算次数、剪枝命中率、估计误差和最终规则质量时，该归因是否仍成立？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/mining_performance.csv` — 至少含 `dataset`, `knowledge_base`, `time_s`, `speedup`, `pruning_rate_pct`
- `/app/results/rule_quality.csv` — 至少含 `dataset`, `SInC_aPCA`, `EST_aPCA`
- `/app/results/speedup_predictors.csv` — 至少含 `predictor`, `spearman_rho`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
