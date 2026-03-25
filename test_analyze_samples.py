"""
深度分析 SFT 样本：检查每种类型的具体内容质量
"""
import json, sys, re

SAMPLES_F   = r"sft_pipeline\outputs\10.1101_2020.05.04.075119_samples.json"
FORMATTED_F = r"sft_pipeline\outputs\10.1101_2020.05.04.075119_formatted.jsonl"

samples   = json.loads(open(SAMPLES_F, encoding="utf-8").read())
formatted = [json.loads(l) for l in open(FORMATTED_F, encoding="utf-8")]

SEP = "=" * 70

def trunc(s, n=200):
    s = s.replace("\n", " ").strip()
    return s[:n] + " …" if len(s) > n else s

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("0. 总体概览")
print(SEP)
print(f"样本数量: {len(samples)}")
for s in samples:
    print(f"  [{s['sample_type']:15s}] sample_id={s['sample_id']}")
    print(f"                     pool_stats={s['pool_stats']}")
    if "blur_entities" in s:
        print(f"                     blur_entities={s['blur_entities']}")
    if "focus_dimension" in s:
        print(f"                     focus_dimension={s['focus_dimension']}")
    if "gap_dimensions" in s:
        print(f"                     gap_dimensions={s['gap_dimensions']}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("1. FULL_COVERAGE — 完整对话结构")
print(SEP)
fc = next(s for s in samples if s["sample_type"] == "full_coverage")
print(f"Research Question:\n  {trunc(fc['input_research_question'], 150)}\n")
print(f"Turn1 (维度规划，前300字):\n  {trunc(fc['output_turn1'], 300)}\n")
for rd in fc["rounds"]:
    rid   = rd["round_id"]
    n_q   = len(rd["input_turn0"])
    n_r   = len(rd["search_results"])
    n_cls = len(rd["turn2_classifications"])
    n_rel = sum(1 for c in rd["turn2_classifications"] if c.get("is_relevant"))
    dec   = rd.get("turn3_stopping_decision", {}).get("decision", "?")
    w3    = rd["loss_weights"]["turn3"]
    print(f"  Round {rid}: {n_q} queries → {n_r} results → {n_rel}/{n_cls} classified relevant → {dec.upper()} | turn3_w={w3}")
    # Show first query
    q0 = rd["input_turn0"][0]
    print(f"    Query[0]: [{q0['target_dimension']}] {q0['query_text']}")
    # Show key finding from turn2
    t2_snip = rd["output_turn2"][:200].replace("\n"," ")
    print(f"    Turn2 snippet: {t2_snip} …")
    print()
print(f"Turn4 (最终报告，前400字):\n  {trunc(fc['output_turn4'], 400)}\n")
print(f"Loss weights:\n  turn1={fc['loss_weights']['turn1']}, turn4={fc['loss_weights']['turn4']}")
print(f"  Per-round turn3: {[rd['loss_weights']['turn3'] for rd in fc['rounds']]}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("2. FOCAL_DIM — 聚焦维度")
print(SEP)
fd = next(s for s in samples if s["sample_type"] == "focal_dim")
print(f"Focus dimension: [{fd['focus_dimension']}]")
print(f"Focal RQ:\n  {trunc(fd['input_research_question'], 180)}\n")
# Check how many refs in each round after filtering
for rd in fd["rounds"]:
    n_r = len(rd["search_results"])
    n_rel = sum(1 for c in rd["turn2_classifications"] if c.get("is_relevant"))
    w0 = rd["loss_weights"]["turn0"]
    print(f"  Round {rd['round_id']}: {n_r} results (filtered), {n_rel} relevant  | turn0_w={w0:.1f}")
    # Are all results matching focused dimension?
    dims_found = [r.get("_dimension","") for r in rd["search_results"]]
    from collections import Counter
    dim_cnt = Counter(d for d in dims_found if d)
    print(f"    Result dimensions: {dict(dim_cnt)}")

# Check pool stats vs full_coverage
print(f"\nPool stats (this): {fd['pool_stats']}")
print(f"Pool stats (full): {fc['pool_stats']}")
print(f"[focal_dim 保留了所有 pool refs，因为过滤只在 rounds 中生效，base pool 不变]")
print(f"Loss weights: turn1={fd['loss_weights']['turn1']:.1f}, turn4={fd['loss_weights']['turn4']:.1f}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("3. KNOWLEDGE_GAP — 知识缺口")
print(SEP)
kg = next(s for s in samples if s["sample_type"] == "knowledge_gap")
print(f"Gap dimensions: {kg['gap_dimensions']}")
print(f"Turn3 loss weight per round: {[rd['loss_weights']['turn3'] for rd in kg['rounds']]}")
print(f"Turn4 loss weight: {kg['loss_weights']['turn4']}")
print(f"\nRound 最终停止决策 (Turn3 文本片段):")
last_rd = kg["rounds"][-1]
t3 = last_rd["output_turn3"]
# Find the decision line
for line in t3.split("\n"):
    if "Decision" in line or "STOP" in line or "CONTINUE" in line:
        print(f"  {line.strip()}")
print(f"\nTurn4 gap analysis snippet:")
# Find gap content in turn4
t4 = kg["output_turn4"]
gap_lines = [l for l in t4.split("\n") if "gap" in l.lower() or "missing" in l.lower() or "unresolved" in l.lower()]
for l in gap_lines[:5]:
    print(f"  {l.strip()}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("4. ENTITY_BLUR — 实体模糊")
print(SEP)
eb = next(s for s in samples if s["sample_type"] == "entity_blur")
print(f"Blurred entity: {eb['blur_entities']}")
print(f"\nOriginal RQ:\n  {trunc(fc['input_research_question'], 200)}")
print(f"\nBlurred  RQ:\n  {trunc(eb['input_research_question'], 200)}")

# Count replacements across all text
all_text = (
    eb["input_research_question"] + " " +
    eb["output_turn1"] + " " +
    eb["output_turn4"] + " " +
    " ".join(rd["output_turn0"] + " " + rd["output_turn2"] + " " + rd["output_turn3"]
             for rd in eb["rounds"])
)
occ = all_text.count("[CONCEPT/SYSTEM]")
print(f"\n[CONCEPT/SYSTEM] occurrences across all fields: {occ}")

# Check R1 query blurring
for ri, rd in enumerate(eb["rounds"]):
    q_blurred = sum(1 for q in rd["input_turn0"] if "[CONCEPT/SYSTEM]" in q["query_text"])
    q_total   = len(rd["input_turn0"])
    t0_occ    = rd["output_turn0"].count("[CONCEPT/SYSTEM]")
    t2_occ    = rd["output_turn2"].count("[CONCEPT/SYSTEM]")
    t3_occ    = rd["output_turn3"].count("[CONCEPT/SYSTEM]")
    w0 = rd["loss_weights"]["turn0"]
    print(f"  Round {ri+1}: {q_blurred}/{q_total} queries blurred | Turn0_occ={t0_occ} | Turn2_occ={t2_occ} | Turn3_occ={t3_occ} | turn0_w={w0:.1f}")

# Show one blurred query
print(f"\nBlurred Turn0 queries (Round 1):")
for q in eb["rounds"][0]["input_turn0"]:
    print(f"  [{q['target_dimension']}] {q['query_text']}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("5. FORMATTED JSONL — 对话格式分析")
print(SEP)

for fmt in formatted:
    stype = fmt.get("_sample_type", "?")
    msgs  = fmt["messages"]
    roles = [m["role"] for m in msgs]
    ws    = [m.get("weight", 1.0) for m in msgs]
    n_trainable = sum(1 for m in msgs if m.get("weight", 0) > 0 and m["role"] == "assistant")
    total_chars  = sum(len(m["content"]) for m in msgs)
    train_chars  = sum(len(m["content"]) for m in msgs if m.get("weight", 0) > 0)
    print(f"\n  [{stype}]")
    print(f"    Total messages : {len(msgs)}")
    print(f"    Trainable asst : {n_trainable} assistant turns")
    print(f"    Total chars    : {total_chars:,}")
    print(f"    Trainable chars: {train_chars:,} ({100*train_chars//total_chars}%)")
    print(f"    Weight profile : {ws}")
    # Show roles sequence
    role_seq = [r[0].upper() for r in roles]  # S=system, U=user, A=assistant
    print(f"    Role sequence  : {' '.join(role_seq)}")

# ──────────────────────────────────────────────────────────────────
print(f"\n{SEP}")
print("6. 数据质量问题检查")
print(SEP)

issues = []

# Check 1: Entity blur effectiveness
eb_occ_rq = eb["input_research_question"].count("[CONCEPT/SYSTEM]")
if eb_occ_rq == 0:
    issues.append("❌ entity_blur: RQ 中没有出现 [CONCEPT/SYSTEM]")
else:
    print(f"✅ entity_blur RQ: {eb_occ_rq} 次模糊替换")

# Check 2: All relevance scores
all_scores = set()
for s in samples:
    for rd in s.get("rounds", []):
        for r in rd.get("search_results", []):
            all_scores.add(r.get("relevance_score"))
if all_scores == {0.8}:
    issues.append("⚠️  所有 relevance_score 固定为 0.8（缺乏差异化）")
else:
    print(f"✅ relevance_score 有差异: {sorted(all_scores)}")

# Check 3: focal_dim filter effectiveness
fd_r1_refs = set(r["ref_id"] for r in fd["rounds"][0]["search_results"])
fc_r1_refs = set(r["ref_id"] for r in fc["rounds"][0]["search_results"])
if fd_r1_refs == fc_r1_refs:
    issues.append(f"⚠️  focal_dim Round1 未过滤: 与 full_coverage 结果集完全相同")
else:
    filtered_out = len(fc_r1_refs - fd_r1_refs)
    print(f"✅ focal_dim Round1: 过滤掉 {filtered_out} 篇非目标维度文献")

# Check 4: loss weight correctness
for s in samples:
    for rd in s["rounds"]:
        if s["sample_type"] == "knowledge_gap":
            w3 = rd["loss_weights"]["turn3"]
            if abs(w3 - 4.5) > 0.01:
                issues.append(f"❌ knowledge_gap turn3 weight={w3}, expected 4.5")
            else:
                print(f"✅ knowledge_gap turn3_w={w3} (= 1.5 × 3.0)")
                break
        break  # only check first round

# Check 5: knowledge_gap gap_dimensions populated
if not kg.get("gap_dimensions"):
    issues.append("❌ knowledge_gap gap_dimensions 为空")
else:
    print(f"✅ knowledge_gap gap_dimensions={kg['gap_dimensions']}")

if issues:
    print("\n发现的问题:")
    for iss in issues:
        print(f"  {iss}")
else:
    print("\n✅ 未发现严重质量问题")

print(f"\n{SEP}")
print("DONE")
print(SEP)
