# SciProdBench 原始题目包

本目录保留论文正式题集的原始题干与Rubric，作为后续审查的固定基线。共184题、3595条Rubric：153道RR、31道RRE。按照正式清单筛选，未把候选目录中的其他题目加入。

| 学科 | 题数 | Rubric条数 |
|---|---:|---:|
| biology | 45 | 1217 |
| chemistry | 45 | 764 |
| computerscience | 50 | 831 |
| physics | 44 | 783 |

[manifest.json](manifest.json)列出每题模式、文件路径、字节数、SHA256及来源标识，路径以仓库根目录为基准。

```text
tasks/<subject>/<qid>/
  text.json       原始题干及生成元数据（183题）
  rubrics.json    原始完整Rubric（184题）
  instruction.md q_98cfad67的留存题干
```

原始368个文件逐字节保留，包含未用于最终Judge的生成字段；这些字段用于追溯，不表示它们参与评分。最终Judge的字段说明见[审查报告](../reviews/2026-10-29/JUDGE_FIELDS.md)。原数据里保留的历史路径只是来源信息，不要求在新环境重建这些路径。

## 特殊题目与执行范围

`physics/q_98cfad67`没有找到正式`text.json`，因此保留已有trial的`instruction.md`，没有人为补造题干文件。该题的原始`report_rubrics.json`仅以`rubrics.json`文件名收录，正文及字段未改；来源中的`axis`未在此快照改写成`dimension_code`。审查记录核对的11份题干内容一致。

这是审查用题干与Rubric快照。RRE完整可执行环境、任务附件和verifier并未由这个快照重建；运行实验还需相应任务包。模型终答、轨迹、Judge原始响应、依赖环境和缓存未收录。

## 继续审查

- 从本清单定位题号，结合完整题干审查`criterion`。
- 原始快照保持不变；新增意见放入`../reviews/<日期>/`，记录条目ID、原文、依据、拟修改和用户决定。
- [2026-10-29审查](../reviews/2026-10-29/README.md)已审查139题；生物45题保留原数据、暂跳过专业审查。
- 已确认的修订另存版本并记录原始哈希与差异；当前发布没有应用任何审查建议，也没有更改论文得分。
