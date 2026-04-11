"""分析 sample_plan.json 的快速脚本。"""
import json
import sys
from pathlib import Path

p = Path("sft_pipeline/sft/10.1101_2020.05.04.075119/sample_plan.json")
plan = json.loads(p.read_text("utf-8"))

meta = plan["sampling_meta"]
stats = meta["stats"]

print("=" * 60)
print("Sample Plan 分析报告")
print("=" * 60)
print(f"论文: {plan['paper_id']}")
print(
    f"总种子数: {stats['total_seeds']} (去重前: {stats['pre_dedup_count']}, 合并: {stats['dedup_merged_count']})")
print(f"平均 EU/种子: {stats['avg_eu_per_seed']}")
print(f"平均 引用/种子: {stats['avg_ref_per_seed']}")
print()
print("--- 按策略分布 ---")
for k, v in stats["seeds_by_strategy"].items():
    print(f"  {k:25s} {v:3d}")
print()
print("--- 按粒度分布 ---")
g_counts = {}
for s in plan["seeds"]:
    g = s["granularity"]
    g_counts[g] = g_counts.get(g, 0) + 1
for g, c in sorted(g_counts.items()):
    print(f"  {g:10s} {c:3d}")
print()
print("--- 质量标记 ---")
q_counts = {}
for s in plan["seeds"]:
    q = s["quality_flag"]
    q_counts[q] = q_counts.get(q, 0) + 1
for q, c in sorted(q_counts.items()):
    print(f"  {q:10s} {c:3d}")
print()
print("--- 每个种子详情 ---")
for s in plan["seeds"]:
    st = s["seed_stats"]
    eu_names = [e["node_id"] for e in s["eu_nodes"]]
    tags = ", ".join(s["strategy_tags"])
    chain = " -> ".join(s["chain_path"]) if s.get("chain_path") else "-"
    focus = s.get("focus_dimension") or "-"
    bsigs = ", ".join(s.get("boundary_signals", [])) or "-"
    print(f"\n  {s['seed_id']} [{s['granularity']}] [{s['quality_flag']}]")
    print(f"    策略: {tags}")
    print(f"    EU({st['eu_count']}): {eu_names}")
    print(f"    维度: {st['dimension_coverage']}")
    print(
        f"    引用: {st['ref_count']} (Core={st['core_ref_count']}, Opt={st['optional_ref_count']})")
    print(f"    链路: {chain}")
    print(f"    聚焦: {focus} | 边界信号: {bsigs}")

print()
print("--- 维度覆盖热力图 ---")
dim_seed_map = {}
for s in plan["seeds"]:
    for d in s["seed_stats"]["dimension_coverage"]:
        dim_seed_map.setdefault(d, []).append(s["seed_id"])
for d, sids in sorted(dim_seed_map.items()):
    print(f"  {d:15s} 出现在 {len(sids):2d} 个种子中")
