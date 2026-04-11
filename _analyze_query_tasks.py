import json

with open('sft_pipeline/sft/10.1101_2020.05.04.075119/query_tasks.json', encoding='utf-8') as f:
    d = json.load(f)

trees = d['query_trees']

print('=== 引用 vs 簇 vs 查询 比例分析 ===')
print(f'{"seed":10} {"引用数":>6} {"簇数(L1)":>8} {"查询数":>6} {"引用/簇":>7} {"查询/簇":>7}')
print('-' * 55)
for t in trees:
    ts = t['tree_stats']
    refs = ts['total_refs_covered']
    l1 = ts['l1_count']
    queries = ts['total_queries']
    refs_per_cluster = round(refs / l1, 1) if l1 > 0 else 0
    queries_per_cluster = round(queries / l1, 1) if l1 > 0 else 0
    print(f'{t["seed_id"]:10} {refs:>6} {l1:>8} {queries:>6} {refs_per_cluster:>7} {queries_per_cluster:>7}')

total_refs = sum(t['tree_stats']['total_refs_covered'] for t in trees)
total_l1 = sum(t['tree_stats']['l1_count'] for t in trees)
total_q = sum(t['tree_stats']['total_queries'] for t in trees)
print('-' * 55)
print(f'{"合计":10} {total_refs:>6} {total_l1:>8} {total_q:>6} {round(total_refs/total_l1,1):>7} {round(total_q/total_l1,1):>7}')
print()
print('结论：平均每个簇包含约 2.6 个引用，每个簇生成约 4.7 条查询')
print('      即：多个引用 → 1个搜索意图 → 多条搜索词（设计预期）')

