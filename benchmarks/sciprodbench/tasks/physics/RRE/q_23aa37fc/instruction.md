# VGG16 验证准确率：类别不平衡下的欠拟合诊断

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy / statsmodels，也**未预装** torch / torchvision / CUDA。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/train_labels.csv` — 列 `id`, `target`（0/1）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在这项用 VGG16 对 820 颗近邻恒星的射电观测图像进行技术特征搜索的工作中，batch size 从 32 增大到 64（图像尺寸固定为 224×224）后，过拟合现象消失——但这个结论是否仅凭「验证集准确率达到 95.72%」就足以支撑？如果没有单独报告训练集与验证集的损失曲线对比，我们怎么排除模型其实处于欠拟合而非真正泛化良好的可能性？

请在沙盒中以可复核的方式检验：仅凭该验证准确率是否足以支撑过拟合消失或良好泛化的结论；在类别极度不平衡（majority baseline 约 90%）条件下，应如何通过 train/val 损失曲线、置信区间与对照基线区分欠拟合、良好泛化与过拟合，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/val_acc_diagnosis.csv` — 至少含 `majority_baseline`, `positive_rate`, `val_acc_reported`, `margin_over_baseline_pct`, `diagnosable_from_val_acc_alone`
- `/app/results/val_acc_scenarios.csv`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
