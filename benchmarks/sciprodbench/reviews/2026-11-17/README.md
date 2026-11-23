# 2026-11-17：题集重整、审查意见应用、生物题审查

本轮产出修订版题集 [`tasks/`](../../tasks/manifest.json)，目录为 `tasks/<学科>/<RR|RRE>/<题号>/`。`original/` 的 368 个文件哈希未变；外部 Harbor 目录未改动。

## 目录与来源

| 学科 | RR | RRE |
|---|---:|---:|
| biology | 40 | 5 |
| chemistry | 36 | 9 |
| computerscience | 43 | 7 |
| physics | 35 | 9 |

- RR：`text.json` + `rubrics.json`，取自 `original/`。
- RRE：Harbor 任务包（`instruction.md`、`task.toml`、`environment/`、`solution/`、`tests/`；rubric 在 `tests/rubrics/report_rubrics.json`），不含 `rollout`、`judge_cache` 等运行产物。
- 共 184 题、3581 条 rubric。比原始 3595 条少 14 条，因为 Harbor 最终版与原始快照不同：`physics/q_248fd184`、`q_82d581cc` 各由 24 条重写为 13 条，`chemistry/q_029f2a3b`、`q_ac3f8c28` 各多 2 条，`physics/q_eb8c7eed` 多 4 条。
- `chemistry/q_67739ef4`：冻结清单 `original/manifest.json` 标为 RRE，但标准 Harbor 目录里从来没有对应任务包。按用户 2026-11-18 的决定改归 **RR**，现位于 `tasks/chemistry/RR/q_67739ef4`。冻结清单不改，改判记录在 `build_tasks.py` 的 `MODE_OVERRIDES`，`tasks/manifest.json` 中该题保留 `manifest_mode: RRE` 以便追溯。

## 2026-10-29 审查意见的应用情况

应用前核对：181 组意见此前一条都没有应用到 `original/` 或 Harbor。本轮逐条判断后的结果（逐条理由见 [decisions.csv](decisions.csv)）：

| 学科 | 应用 | 不应用 | 未处理 |
|---|---:|---:|---:|
| chemistry | 16 | 9 | 26 |
| computerscience | 33 | 11 | 0 |
| physics | 77 | 9 | 0 |

- **未处理的 26 组化学意见**：处理过程两次被自动安全检查中断，没有绕过，原样留给人工。清单见 decisions.csv 中 `decision=未处理` 的行；其中 13 组是正文确认问题（含优先确认清单里的 `q_9034b49e-01`、`q_bb699ec7-01` 和题干问题 `q_f4990a26-01`）。
- **不应用的主要原因**：14 组“覆盖建议”需要新增条目，本轮不增删 rubric（RRE 的执行要求已由 verifier 检查）；8 组在 Harbor 最终版里已不存在（题干已补全或 rubric 已重写）；其余是核对后认为审查意见不成立，例如 `CHEM-q_88f4b902-02`（按题包数据 Phase II 确占差额约 74%）。
- **标签**：27 组 polarity 不一致全部按正文改了标签，共 50 处。上一轮审查的建议是“未经确认不改”，这是本轮的判断，需确认。

## 生物 45 题审查

1217 条 rubric 全部逐条审过，逐题结论在 [bio_notes/](bio_notes/)。发现 48 个问题，应用 44、留待确认 4。类型：全局替换造成的文字损坏、方向被颠倒的逻辑错误（“必然”被改成“可能”）、rubric 引用了题干没有给出的信息（原为可见背景，后被删除）、1 处 polarity 标签。3 道题通过在题干补回被删前提来修复（`q_6c307329`、`q_727c6f87`、`q_76f343d4`）。

## 全局文字损坏

生成流水线的 `hypothesis_guard` 步骤做过全局替换（记录在每条 rubric 的 `normalization_repairs`）：确定→需要证据支持、结论→候选解释、必然→可能、已证明→有证据提示、proven→supported as a testable interpretation。本轮处理：

- 切进词内或颠倒语义的（“不确定性”“确定性”“provenance”、方向反转的“必然”）已修复；审查未覆盖的残留另做了一次全库扫描，7 条，见 `patches/zz_global_residue.json`。
- **“候选解释”未统一回改**：criterion 中仍有 458 处。多数可读（如“不得编造文献候选解释”），只改了语义明显失效的约 30 处。是否全库回改为“结论”**待决定**。

## 修改统计

264 处编辑，涉及 108 题：criterion 180、polarity 50、scoring_note 19、failure_mode 10、题干 5。RR 233 处，RRE 31 处。每处的原值和新值见 [applied_edits.json](applied_edits.json)。

RRE 的 `report_rubrics.json` 里带有参考模型的 `reference_verdict`/`reference_reason`，对被修改的条目已过期。没有重跑 Judge，没有重算成绩。

## 需要确认的条目

- 改动较大、带判断成分的重写：`PHY-q_9e5063a9-02`（依据对原论文的记忆，未联网核对）、`PHY-q_98731b89-01`（占位词按题意重建）、`PHY-q_98cfad67-01`（预设结论改为“如实报告是否如此”）、`PHY-q_2dbcf6e2-02`、`PHY-q_9acc5d23-03`、`PHY-q_e06c8b6c-02`、`CS-q_4fdc7c96-02`、`CS-q_505b2c18-02`、`CS-q_86c3169a-02`。
- 题干修改：`physics/q_4f84de87`（“S₃ 的阶等于三”改为“S₃ 是三个对象的置换群”）、`computerscience/q_d1c0ab10`（消融归因方向）、上述 3 道生物题。
- `PHY-q_f3d42def-02`：题干“0.9 个百分点”与 95.72%−94.72% 不符。题干没改，四条 criterion 写成两种数值都接受。
- 留待专业确认、未改：`BIO-q_1eb804af-01`（SI-4“充分保证嵌套”是否依赖聚类规则）、`BIO-q_e1bd82c9` EC-1（OXA-48 设为必答而题干未提）、`BIO-q_dc3a8152` CQ-6、`CS-q_999e6460-01`。

## 重建

```bash
python3 benchmarks/sciprodbench/reviews/2026-11-17/build_tasks.py --harbor-root <Harbor题目根目录>
```

脚本从 `original/` 和 Harbor 目录重建 `tasks/`，按 `patches/*.json` 应用 `decision=apply` 的编辑（原值必须精确匹配，否则报错），并写出 `tasks/manifest.json` 与 `applied_edits.json`。撤销某项修改：把对应补丁项的 `decision` 改为 `skip` 后重建。
