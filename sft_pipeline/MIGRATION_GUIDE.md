# v1 → v2 迁移检查清单

## 必须更新的文件

| 文件 | 状态 | 说明 |
|------|------|------|
| `data_types.py` | ✅ | 新增 `SearchRound`, `MultiRoundTrajectory` 等结构 |
| `prompts.py` | ✅ | 新增 Prompt 10-14（Turn0 + 搜索模拟） |
| `step02_gt_trajectory_gen.py` | ✅ | 完整重写为多轮搜索轨迹生成 |
| `step03_sample_assembler.py` | ✅ | 完整重写为多轮样本组装 |
| `step04_quality_validator.py` | ✅ | 新增多轮验证规则（v2规则 + v1 legacy委派） |
| `step05_sft_formatter.py` | ✅ | 更新为多轮对话格式 |
| `main.py` | ✅ | 更新 `process_single_anchor` 传入 `noise_pool` |

## 新增文件

| 文件 | 状态 | 说明 |
|------|------|------|
| `step06_search_simulator.py` | ✅ | 搜索环境模拟核心 |
| `test_multi_round.py` | ✅ | 调试测试脚本 |

---

## 输出格式变化

### v1 样本结构
```json
{
  "input_candidate_pool": [...],
  "output_turn1": "...",
  "output_turn2": "...",
  "output_turn3": "...",
  "output_turn4": "..."
}
```

### v2 样本结构
```json
{
  "input_research_question": "...",
  "output_turn1": "...",
  "rounds": [
    {
      "round_id": 1,
      "input_search_results": "...",
      "output_turn0_turn2_turn3": "...",
      "decision": "continue"
    },
    {
      "round_id": 2,
      "input_search_results": "...",
      "output_turn0_turn2_turn3": "...",
      "decision": "stop"
    }
  ],
  "output_turn4": "..."
}
```

### v2 对话消息结构

```
[system]    SYSTEM_PROMPT
[user]      Research Question + "begin analysis"
[assistant] Turn1: Dimension Planning
[user]      Round 1 search results
[assistant] Round 1: Turn0 + Turn2 + Turn3
[user]      Round 2 search results (if continue)
[assistant] Round 2: Turn0 + Turn2 + Turn3
[user]      "Please synthesize findings"
[assistant] Turn4: Final Report
```

---

## Loss Weight 变化

| Turn | v1 weight | v2 weight | 说明 |
|------|-----------|-----------|------|
| turn0 | N/A | 1.0–2.0 | 新增查询生成 |
| turn1 | 1.0 | 0.5–3.0 | 维度规划 |
| turn2 | 1.0–2.0 | 1.0–2.0 | 分类（per-round） |
| turn3 | 1.5–3.0 | 1.5–3.0 | 停止决策 |
| turn4 | 1.0 | 0.5–1.5 | 最终报告 |

---

## step04 v2 验证规则清单

| 检查函数 | 触发条件 | 等级 |
|---------|---------|------|
| `check_multi_round_structure` | 无 `rounds` 或字段缺失 | CRITICAL / WARNING |
| `check_turn0_query_present` | 每轮 output 缺少 query 叙述 | WARNING |
| `check_turn3_stopping_logic` | 中间轮 decision=stop / knowledge_gap 无边界标记 | WARNING |
| `check_output_completeness_v2` | Turn1 < 50 chars, Turn4 < 100 chars, 每轮 < 100 chars | WARNING |
| `check_entity_blur_v2` | 无 resolution 提及 / entity 仍在问题中 | WARNING |

> **自动降级**：当样本无 `rounds` 字段时，`run_rule_checks()` 自动委派给
> `step04_quality_validator_legacy.run_rule_checks()` 执行 v1 校验。

---

## SearchSimulator 参数调优指南

| 参数 | 默认值 | 说明 | 调整建议 |
|------|--------|------|---------|
| `use_llm` | `True` | 是否用 LLM 精化搜索 | 调试时设 `False` 加速 |
| `llm_threshold` | `0.3` | 触发 LLM 的关键词分数阈值 | 越低越多 LLM 调用 |
| `noise_injection_rate` | `0.25` | 每轮注入噪声比例 | 0.15–0.35 |
| `top_k_per_query` | `8` | 每个 query 最多返回数 | 5–12 |
| `MAX_ROUNDS` | `3` | 最大搜索轮次 | 不建议超过 4 |

---

## 已知限制

- 搜索模拟基于关键词匹配 + LLM 判断，不是真实搜索引擎
  → 对于专业术语丰富的领域效果好，通俗描述的领域效果弱

- 每篇 anchor 生成轨迹需要 **6–12 次 LLM 调用**（vs v1 的 4–6 次）
  → 通过缓存机制（`llm_cache/`）避免重复调用

- `noise_injection_rate` 影响 Turn2 难度
  → 太低：模型学到的是"干净"搜索结果，不够真实
  → 太高：Turn2 噪声排除任务过于困难，影响样本质量

- `entity_blur` 的 `blur_map` 质量依赖 LLM
  → 如果 anchor 标题中实体名很少，blur 效果有限

---

## 快速验证：运行流程

```bash
# Step 1: 测试搜索模拟器（独立测试）
cd d:\science\github\Deep-Research-Analysis-Agent\sft_pipeline
python -c "
from step06_search_simulator import SearchSimulator, SearchablePaper, keyword_search
papers = [
    SearchablePaper('r1','Microbial keratitis UK epidemiology',
                    'Analysis of corneal infections in England',True,'contrast',''),
    SearchablePaper('r2','Antibiotic resistance patterns',
                    'MIC values for ocular pathogens',True,'evidence',''),
    SearchablePaper('r3','Unrelated paper','Cell biology study',False,'','tier1'),
]
results = keyword_search('microbial keratitis antimicrobial', papers)
for p, s in results:
    print(f'  {p.ref_id}: {p.title} (score={s:.2f}, gt={p.is_gt})')
"

# Step 2: 完整多轮轨迹测试
python test_multi_round.py

# Step 3: 单 anchor 完整 pipeline
python main.py --mode single --anchor-id "Kent microbial keratitis" --log-level DEBUG
```
