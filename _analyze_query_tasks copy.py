import json

with open('sft_pipeline/sft/10.1101_2020.05.04.075119/query_tasks.json', encoding='utf-8') as f:
    d = json.load(f)

meta = d['generation_meta']
stats = meta['stats']
trees = d['query_trees']

print('=== 全局统计 ===')
print(f'  查询树数量:    {stats["total_query_trees"]}')
print(f'  子任务总数:    {stats["total_subtasks"]} (L1={stats["l1_subtasks"]}, L2={stats["l2_subtasks"]})')
print(f'  查询总数:      {stats["total_queries"]}')
print(f'  LLM 调用:      {stats["llm_calls"]}')
print(f'  平均查询/种子: {stats["avg_queries_per_seed"]}')
print()

print('=== 各种子查询树详情 ===')
for t in trees:
    ts = t['tree_stats']
    mq = t['main_query']
    mq_short = mq[:90] + '...' if len(mq) > 90 else mq
    print(f'  [{t["seed_id"]}] style={t["query_style"]}')
    print(f'    主查询: {mq_short}')
    print(f'    子任务: {ts["total_subtasks"]} (L1={ts["l1_count"]}, L2={ts["l2_count"]}) | 查询: {ts["total_queries"]} (kw={ts["keyword_queries"]}, sem={ts["semantic_queries"]})')
    print(f'    引用覆盖: total={ts["total_refs_covered"]} L1={ts["refs_in_l1"]} L2={ts["refs_in_l2"]}')
    print()

print('=== 第一棵树第一个子任务示例 ===')
first_tree = trees[0]
first_subtask = first_tree['subtasks'][0]
print(f'  subtask_id:        {first_subtask["subtask_id"]}')
print(f'  level:             {first_subtask["level"]}')
print(f'  eu_alignment:      {first_subtask["eu_alignment"]}')
desc = first_subtask["description"]
print(f'  description:       {desc[:150]}')
print(f'  cluster_certainty: {first_subtask["cluster_certainty"]}')
print(f'  queries ({len(first_subtask["queries"])} 条):')
for q in first_subtask['queries']:
    qt = q["query_text"]
    qt_short = qt[:90] + '...' if len(qt) > 90 else qt
    print(f'    [{q["query_type"]:8s}|{q["generator"]:9s}] {qt_short}')

# L2 子任务示例
l2_list = [s for t in trees for s in t['subtasks'] if s['level'] == 2]
if l2_list:
    print()
    print('=== L2 子任务示例（第一条）===')
    l2 = l2_list[0]
    print(f'  subtask_id: {l2["subtask_id"]}')
    print(f'  parent_id:  {l2["parent_id"]}')
    print(f'  ref_ids:    {l2["ref_ids"]}')
    print(f'  queries ({len(l2["queries"])} 条):')
    for q in l2['queries']:
        qt = q["query_text"]
        qt_short = qt[:90] + '...' if len(qt) > 90 else qt
        print(f'    [{q["query_type"]:8s}|{q["generator"]:9s}] {qt_short}')
else:
    print('\n（无 L2 子任务）')
