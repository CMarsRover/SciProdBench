"""种子去重与合并逻辑。"""

from __future__ import annotations


class SeedDeduplicator:
    """基于 EU 节点集合的 Jaccard 相似度去重合并。"""

    def __init__(self, threshold: float = 0.8):
        self.threshold = threshold

    def deduplicate(self, seeds: list[dict]) -> list[dict]:
        """对原始种子列表执行去重合并，返回去重后的列表。"""
        if len(seeds) <= 1:
            return list(seeds)

        merged: list[dict] = []
        used: set[int] = set()

        for i in range(len(seeds)):
            if i in used:
                continue

            # 当前种子作为主种子
            current = _deep_copy_seed(seeds[i])
            current_eu_set = set(current["eu_node_ids"])

            for j in range(i + 1, len(seeds)):
                if j in used:
                    continue

                other_eu_set = set(seeds[j]["eu_node_ids"])
                sim = self.jaccard_similarity(current_eu_set, other_eu_set)

                if sim >= self.threshold:
                    # 合并到主种子
                    current = _merge_two_seeds(current, seeds[j])
                    current_eu_set = set(current["eu_node_ids"])
                    used.add(j)

            merged.append(current)
            used.add(i)

        return merged

    @staticmethod
    def jaccard_similarity(set_a: set, set_b: set) -> float:
        """计算两个集合的 Jaccard 相似度。"""
        if not set_a and not set_b:
            return 1.0
        union = set_a | set_b
        if not union:
            return 0.0
        return len(set_a & set_b) / len(union)


def _deep_copy_seed(seed: dict) -> dict:
    """浅层深拷贝种子 dict（仅拷贝列表和 dict 字段）。"""
    return {
        "strategy_tags": list(seed.get("strategy_tags", [])),
        "eu_node_ids": list(seed.get("eu_node_ids", [])),
        "ref_ids": list(seed.get("ref_ids", [])),
        "roles": dict(seed.get("roles", {})),
        "chain_path": list(seed["chain_path"]) if seed.get("chain_path") else None,
        "focus_dimension": seed.get("focus_dimension"),
        "boundary_signals": list(seed.get("boundary_signals", [])),
    }


def _merge_two_seeds(main: dict, other: dict) -> dict:
    """将 other 合并到 main，返回合并后的 main。"""
    # 合并 strategy_tags
    for tag in other.get("strategy_tags", []):
        if tag not in main["strategy_tags"]:
            main["strategy_tags"].append(tag)

    # 合并 EU IDs（保序）
    existing_eus = set(main["eu_node_ids"])
    for eid in other.get("eu_node_ids", []):
        if eid not in existing_eus:
            main["eu_node_ids"].append(eid)
            existing_eus.add(eid)

    # 合并 ref IDs（保序）
    existing_refs = set(main["ref_ids"])
    for rid in other.get("ref_ids", []):
        if rid not in existing_refs:
            main["ref_ids"].append(rid)
            existing_refs.add(rid)

    # 合并 roles（other 的 role 不覆盖 main 已有的）
    for eid, role in other.get("roles", {}).items():
        if eid not in main["roles"]:
            main["roles"][eid] = role

    # 合并 chain_path（取更长的）
    other_chain = other.get("chain_path")
    if other_chain and (not main.get("chain_path") or len(other_chain) > len(main["chain_path"])):
        main["chain_path"] = list(other_chain)

    # 合并 focus_dimension（保留 main 的）
    if not main.get("focus_dimension") and other.get("focus_dimension"):
        main["focus_dimension"] = other["focus_dimension"]

    # 合并 boundary_signals
    for sig in other.get("boundary_signals", []):
        if sig not in main["boundary_signals"]:
            main["boundary_signals"].append(sig)

    return main
