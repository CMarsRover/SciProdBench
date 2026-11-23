# Auto-TSF：跨数据族优势归因

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/paper_data.json` — 22 个公开时序数据集上 Auto-TSF / AutoTS / Naive 的 sMAPE、top-1 标记与 HPO 时间
- `/app/data/ETTh1.csv` — 公开 ETT 小时序列（含 date 与负荷/油温等列）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 M4、ETT、NN5 等 22 个公开时序预测数据集上，如果统一 sMAPE/MASE/RMSE 等评价指标、训练/验证/测试切分、预测 horizon、候选算法与超参数搜索空间、HPO/硬件预算和重复实验随机种子，Auto-TSF 相对两阶段剪枝式 AutoTS 及异步并行 HPO 的 top-1 选模率、平均误差和运行时间优势是否仍能跨数据族稳定复现？这种优势能否主要归因于 proxy model 提供的元学习排序/性能预测能力，而不是指标选择、数据切分、搜索空间不对齐、预算分配不均、候选模型覆盖差异或硬件并行度造成的评估偏差？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/benchmark_results.csv` — 至少含 `dataset`, `Auto_TSF_smape`, `AutoTS_smape`
- `/app/results/model_ranking.csv` — 至少含 `method`, `top1_rate_pct`, `mean_smape`
- `/app/results/domain_stability.csv` — 至少含 `domain`, `Auto_TSF_top1_rate`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
