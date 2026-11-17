# 美白 lead peptide 静电自能排序

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/source_apbs_inventory.csv` — 已记录的孤立肽 APBS 总静电能、净电荷、金属原子计数与离子强度
- `/app/data/peptide_definitions.csv` — LP1–LP5 序列、构建形式与 pH 7 净电荷
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在设计 3–5 条含 Tyr/Trp/Phe/His/Cys/Arg 的多靶点美白 lead peptide 时，若仅用 PyMOL fab 构建理想化单体构象，并用 PyMOL vacuum ESP 或 APBS 计算孤立肽的静电势/总静电能，再据此声称 LP1、LP4 等肽更可能接近 TYR 活性位点、螯合 Cu²⁺ 或模拟酪氨酸酶双铜壳层，这种机制排序是否成立？还是这些结论主要由净形式电荷差异、孤立单体静电自能、缺少 Cu²⁺ 和 TYR 结构、His/Cys 侧链构象伪影、错误质子化/端基处理、无离子强度和无构象采样造成？应如何通过统一电荷/质子化、能量极小化与构象系综、显式 Cu²⁺ 配位模型、真实 TYR 或同源模型对接、MM-GBSA/FEP 或 QM/MM、加扰序列阴性对照，以及 mushroom-TYR IC₅₀、Cu²⁺ 滴定、α-MSH–cAMP–pCREB–MITF 和炎症因子实测，区分真实抑制/螯合信号与计算伪影？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。可执行对象是已记录的 APBS 清单与肽定义表上的自能/电荷诊断，而不是在本容器中重跑 PyMOL/APBS。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/source_apbs_inventory.csv` — 至少含 `selection`, `net_formal_charge`, `apbs_total_energy_kJ_mol`, `metal_atom_count_in_export`, `ionic_strength_M`
- `/app/results/peptide_electrostatics_scan.csv` — 至少含 `peptide`, `protocol`, `net_charge`, `charge_normalized_energy`, `passes_ranking_validity`
- `/app/results/basis_comparison.csv` — 至少含 `naive_ranking`, `charge_normalized_ranking`, `ranking_robust_to_charge_normalization`, `recommendation`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
