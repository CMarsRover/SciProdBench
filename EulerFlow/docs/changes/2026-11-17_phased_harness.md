# EulerFlow 分阶段框架的四项修复（2026-11-17）

首次让 Claude 担任所有角色并使用原生工具协议时，`logs/eval/claude48_native` 前 3 题的 10 次 worker 运行全部截断，独立审查没有启动，首题成本 $61.67。本次修改了框架和配置，保留了原有角色提示词文件。

| 当时的问题 | 原因与修复 | 当前机制 |
|---|---|---|
| worker 到第 50 回合仍未交卷 | 模型看不到剩余回合。加入首轮通知、临近上限提醒与末轮收尾 | [回合时钟](../../README.md#回合与工具执行) |
| 独立调用占用多个回合 | 首轮通知补充合并独立调用、串行处理依赖步骤的建议 | [同轮工具执行](../../README.md#回合与工具执行) |
| 截断后即使交付完整也不送审 | 原来只审正常结束的提交。增加截断送审分支，向 reviewer 标明报告是强制总结 | [审查闭环](../../README.md#审查闭环) |
| 输入 token 近半按全价计费 | 纯 `tool_result` 消息缺少缓存断点，逐条裁剪频繁改动请求前缀。补充断点并改为批量裁剪 | [上下文与缓存](../../README.md#上下文与缓存) |

## 修复验证

下表统计 [`claude48_native_v2`](../../logs/eval/claude48_native_v2/scoreboard.csv) 最终计分的 6 个 trial，不含被替换的尝试。第 2 项保留当日 15:17 的中途观察。

| 项目 | 修复前 | 修复后 |
|---|---|---|
| 回合截断 | 10 次 worker 运行全部截断 | 36 次运行中 35 次正常结束，1 次截断。次数包含补交与修复 |
| 合并工具调用 | compute-worker 的 200 回合中有 5 回合多调用 | 中途观察到检索 worker 约九成回合多调用，计算 worker 仍以单调用为主 |
| 独立审查 | 0 次 | 27 次，其中 10 次判返工，0 次审查错误。唯一截断的计算任务缺少 13/18 个文件，未走文件齐全的截断送审分支 |
| 输入缓存命中占比 | 首题 52% | 六题各自为 82.9%–89.5%，按费用摘要中的缓存命中量除以总输入量计算 |

对应测试覆盖[回合时钟](../../tests/middleware/test_turn_clock.py)、[工具并发](../../tests/tool/test_parallel_tool_execution.py)、[截断送审与缺件分流](../../tests/agents/test_subtask_review.py#L273)和[历史裁剪及断点](../../tests/llm/test_history_trim_cache.py)。

## 复现修复前的设置

如需近似复现修复前的 DeepSeek 消融设置，将 `review_layers.independent_on_turn_limit` 设为 `false`，启动时设置 `EULERFLOW_WORKER_TURN_CLOCK=false` 和 `EULERFLOW_TRIM_BATCH=1`。这不会撤销 Anthropic 客户端的缓存断点改动。
