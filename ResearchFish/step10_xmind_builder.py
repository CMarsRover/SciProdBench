"""
xmind_builder.py
----------------
将知识图谱 JSON 数据转换为稳定的可视化中间件文件。

推荐输出：
  - Markdown (.md)  : 可直接阅读，也可导入新版 XMind
  - OPML (.opml)    : 通用脑图交换格式
  - JSON (.json)    : 结构化中间表示，便于后续处理

用法：
  python xmind_builder.py \
    --eu epistemic_units_corrected.json \
    --graph citation_graph.json \
    --aligned cognitive_nodes_aligned_llm.json \
    --output knowledge_graph.md

  python xmind_builder.py \
    --eu epistemic_units_corrected.json \
    --graph citation_graph.json \
    --aligned cognitive_nodes_aligned_llm.json \
    --output knowledge_graph \
    --export-all
"""

import json
import argparse
import re
from pathlib import Path
from collections import defaultdict
from xml.etree.ElementTree import Element, SubElement, ElementTree


# ─────────────────────────────────────────
# 常量
# ─────────────────────────────────────────

DIM_ORDER = [
    "claim", "mechanism", "evidence", "assumption",
    "boundary", "contrast", "open", "formulation",
]

CT_ORDER = ["derivative", "contrastive", "supportive"]


# ─────────────────────────────────────────
# 数据加载
# ─────────────────────────────────────────

def load_data(eu_path, graph_path, aligned_path=None):
    eu_raw    = json.loads(Path(eu_path).read_text())
    graph_raw = json.loads(Path(graph_path).read_text())
    aligned   = json.loads(Path(aligned_path).read_text()) if aligned_path else None

    # ── EU 节点 ──────────────────────────────
    eu_nodes = {}
    for u in eu_raw["units"]:
        p = u["properties"]
        eu_nodes[p["local_id"]] = {
            "id":             p["local_id"],
            "dimension":      p["dimension"],
            "text":           p["text"],
            "source_section": p.get("source_section", ""),
            "trigger_phrase": p.get("trigger_phrase", ""),
            "search_queries": p.get("search_queries", {}),
            "status":         p.get("status", "unresolved"),
            "indegree":       0,
        }
    for m in eu_raw.get("_missing", []):
        mp = m.get("properties", m)
        lid = mp.get("local_id")
        if lid and lid not in eu_nodes:
            eu_nodes[lid] = {
                "id": lid, "dimension": mp.get("dimension",""),
                "text": mp.get("text",""), "source_section":"",
                "trigger_phrase": mp.get("trigger_phrase",""),
                "search_queries": mp.get("search_queries",{}),
                "status": "missing", "indegree": 0,
            }

    # ── Paper 节点 ───────────────────────────
    anchor = graph_raw["anchor"]
    ref_map = {}
    for r in graph_raw["references"]:
        p = r["paper"]
        ref_map[p["paper_id"]] = {
            "id":               p["paper_id"],
            "title":            p.get("title", p["paper_id"]),
            "year":             p.get("year"),
            "abstract":         (p.get("abstract") or "")[:500],
            "citation_type":    p.get("citation_type", "supportive"),
            "citation_context": p.get("citation_context", ""),
            "reasoning":        p.get("citation_type_reasoning", ""),
        }

    # ── 对齐结果 → eu_papers ─────────────────
    # eu_papers[eu_id][ct] = [{ref_id, anchor_text, confidence}, ...]
    eu_papers = defaultdict(lambda: defaultdict(list))

    if aligned:
        for a in aligned["alignments"]:
            ref_id = a["ref_id"]
            ct = a["citation_type"]
            for dim, nodes in a["cognitive_nodes"].items():
                for n in nodes:
                    eu_id = n["local_id"]
                    if eu_id in eu_nodes:
                        eu_papers[eu_id][ct].append({
                            "ref_id":      ref_id,
                            "anchor_text": n.get("anchor_text", ""),
                            "confidence":  n.get("confidence", 0.7),
                        })
                        eu_nodes[eu_id]["indegree"] += 1
    else:
        # 没有对齐文件：按 citation_type 简单分组
        for ref_id, ref in ref_map.items():
            ct = ref["citation_type"]
            # 每篇文献归入所有 EU 节点（粗粒度）
            for eu_id in eu_nodes:
                eu_papers[eu_id][ct].append({
                    "ref_id": ref_id,
                    "anchor_text": ref["citation_context"][:80],
                    "confidence": ref.get("citation_type_confidence", 0.7)
                    if isinstance(ref.get("citation_type_confidence"), float) else 0.7,
                })

    # 更新 EU status
    for eu in eu_nodes.values():
        if eu["status"] == "missing":
            continue
        total = eu["indegree"]
        if total >= 3:
            eu["status"] = "resolved"
        elif total >= 1:
            eu["status"] = "partial"

    return anchor, eu_nodes, ref_map, eu_papers


# ─────────────────────────────────────────
# 结构构建
# ─────────────────────────────────────────

def build_outline(anchor, eu_nodes, ref_map, eu_papers):
    anchor_title = anchor.get("title", "Anchor Paper")[:120]
    root_note_parts = []
    doi = anchor.get("doi") or anchor.get("paper_id", "")
    if doi:
        root_note_parts.append(f"DOI: {doi}")
    if anchor.get("abstract"):
        root_note_parts.append(f"Abstract: {anchor['abstract'][:600]}")

    root = {
        "title": anchor_title,
        "note": "\n\n".join(root_note_parts),
        "children": [],
    }

    dim_groups = defaultdict(list)
    for eu in eu_nodes.values():
        dim_groups[eu["dimension"]].append(eu)

    for dim in DIM_ORDER:
        eus = dim_groups.get(dim, [])
        if not eus:
            continue

        dim_node = {
            "title": f"{dim.upper()} ({len(eus)})",
            "note": f"{len(eus)} EU nodes",
            "children": [],
        }
        eus_sorted = sorted(eus, key=lambda x: (-x["indegree"], x["id"]))

        for eu in eus_sorted:
            eu_id = eu["id"]
            label_parts = [f"{eu['indegree']} refs", eu["status"]]
            note_parts = [
                f"Text: {eu['text']}",
                f"Section: {eu['source_section']}",
                f"Trigger: {eu['trigger_phrase']}",
            ]
            sq = eu.get("search_queries", {})
            if sq.get("local_db"):
                note_parts.append(f"local_db: {sq['local_db']}")
            if sq.get("web_search"):
                note_parts.append(f"web_search: {sq['web_search']}")

            eu_node = {
                "title": f"{eu_id} [{' | '.join(label_parts)}]",
                "note": "\n".join(note_parts),
                "children": [],
            }

            papers_for_eu = eu_papers.get(eu_id, {})
            for ct in CT_ORDER:
                papers = papers_for_eu.get(ct, [])
                if not papers:
                    continue

                ct_node = {
                    "title": f"{ct} ({len(papers)})",
                    "note": "",
                    "children": [],
                }
                papers_sorted = sorted(
                    papers,
                    key=lambda x: (-float(x.get("confidence", 0.0)), x["ref_id"])
                )[:8]

                for p_entry in papers_sorted:
                    ref_id = p_entry["ref_id"]
                    ref = ref_map.get(ref_id, {"title": ref_id})
                    title = ref.get("title", ref_id)
                    conf_pct = int(float(p_entry.get("confidence", 0.0)) * 100)
                    year = ref.get("year")
                    meta = [ref_id]
                    if year:
                        meta.append(str(year))
                    meta.append(f"conf {conf_pct}%")

                    note_parts = [f"Title: {title}"]
                    if p_entry.get("anchor_text"):
                        note_parts.append(f"Anchor: {p_entry['anchor_text']}")
                    if ref.get("citation_context"):
                        note_parts.append(f"Context: {ref['citation_context'][:200]}")
                    if ref.get("abstract"):
                        note_parts.append(f"Abstract: {ref['abstract'][:300]}")

                    ct_node["children"].append({
                        "title": f"{title} [{' | '.join(meta)}]",
                        "note": "\n\n".join(note_parts),
                        "children": [],
                    })

                eu_node["children"].append(ct_node)

            dim_node["children"].append(eu_node)

        root["children"].append(dim_node)

    return root


def write_outline_json(outline: dict, output_path: Path):
    output_path.write_text(
        json.dumps(outline, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _markdown_lines(node: dict, depth: int = 0) -> list[str]:
    lines = []
    title = node["title"]
    note = (node.get("note") or "").strip()
    children = node.get("children", [])

    if depth == 0:
        lines.append(f"# {title}")
        lines.append("")
        if note:
            for part in note.split("\n\n"):
                lines.append(f"> {part.replace(chr(10), ' ')}")
            lines.append("")
        for child in children:
            lines.extend(_markdown_lines(child, depth + 1))
        return lines

    if depth == 1:
        lines.append(f"## {title}")
        lines.append("")
        if note:
            lines.append(note)
            lines.append("")
        for child in children:
            lines.extend(_markdown_lines(child, depth + 1))
        return lines

    indent = "  " * (depth - 2)
    lines.append(f"{indent}- {title}")
    if note:
        for part in note.split("\n"):
            if part.strip():
                lines.append(f"{indent}  - {part.strip()}")
    for child in children:
        lines.extend(_markdown_lines(child, depth + 1))
    return lines


def write_markdown(outline: dict, output_path: Path):
    content = "\n".join(_markdown_lines(outline)).rstrip() + "\n"
    output_path.write_text(content, encoding="utf-8")


def _append_opml(parent, node: dict):
    attrs = {"text": node["title"]}
    note = (node.get("note") or "").strip()
    if note:
        attrs["_note"] = note
    elem = SubElement(parent, "outline", attrs)
    for child in node.get("children", []):
        _append_opml(elem, child)


def write_opml(outline: dict, output_path: Path):
    opml = Element("opml", {"version": "2.0"})
    head = SubElement(opml, "head")
    SubElement(head, "title").text = outline["title"]
    body = SubElement(opml, "body")
    _append_opml(body, outline)
    ElementTree(opml).write(output_path, encoding="utf-8", xml_declaration=True)


def _sanitize_mermaid_label(text: str, max_len: int = 72) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = text.replace('"', "'")
    text = re.sub(r"[\[\]\{\}<>]", "", text)
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text or "node"


def write_mermaid_markdown(outline: dict, output_path: Path):
    lines = [
        "# Knowledge Graph Mermaid",
        "",
        "```mermaid",
        "flowchart TD",
    ]
    class_lines = [
        "    classDef root fill:#f6d365,stroke:#8a6d1d,color:#222;",
        "    classDef dimension fill:#cfe8ff,stroke:#3b82f6,color:#0f172a;",
        "    classDef eu fill:#d9f7be,stroke:#52c41a,color:#0f172a;",
        "    classDef citation fill:#f5e1ff,stroke:#a855f7,color:#0f172a;",
        "    classDef paper fill:#f3f4f6,stroke:#6b7280,color:#111827;",
    ]
    class_assignments = []
    counter = {"value": 0}

    def walk(node: dict, parent_id: str | None = None, depth: int = 0):
        node_id = f"n{counter['value']}"
        counter["value"] += 1
        label = _sanitize_mermaid_label(node["title"])
        lines.append(f'    {node_id}["{label}"]')
        if parent_id:
            lines.append(f"    {parent_id} --> {node_id}")

        cls = "paper"
        if depth == 0:
            cls = "root"
        elif depth == 1:
            cls = "dimension"
        elif depth == 2:
            cls = "eu"
        elif depth == 3:
            cls = "citation"
        class_assignments.append(f"    class {node_id} {cls};")

        for child in node.get("children", []):
            walk(child, node_id, depth + 1)

    walk(outline)
    lines.extend(class_lines)
    lines.extend(class_assignments)
    lines.append("```")
    lines.append("")
    lines.append("该图为层级总览版。若节点较多导致预览卡顿，可优先查看同目录下的 `.json` 或普通大纲 `.md`。")
    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def resolve_output_targets(output_arg: str, export_all: bool) -> list[tuple[str, Path]]:
    output_path = Path(output_arg)
    suffix = output_path.suffix.lower()
    output_name = output_path.name.lower()
    known_suffixes = {".md", ".opml", ".json", ".xmind", ".mmd"}

    def append_ext(path: Path, ext: str) -> Path:
        return path.with_name(path.name + ext)

    if export_all:
        base = output_path.with_suffix("") if suffix in known_suffixes else output_path
        return [
            ("markdown", append_ext(base, ".md")),
            ("opml", append_ext(base, ".opml")),
            ("json", append_ext(base, ".json")),
            ("mermaid", append_ext(base, ".mermaid.md")),
        ]

    if output_name.endswith(".mermaid.md"):
        return [("mermaid", output_path)]
    if suffix == ".md":
        path = output_path
        return [("markdown", path)]
    if suffix not in known_suffixes:
        path = append_ext(output_path, ".md")
        return [("markdown", path)]
    if suffix == ".mmd":
        return [("mermaid", output_path)]
    if suffix == ".opml":
        return [("opml", output_path)]
    if suffix == ".json":
        return [("json", output_path)]
    if suffix == ".xmind":
        fallback = output_path.with_suffix(".md")
        print(f"[WARN] .xmind 直出已停用，改为导出 Markdown: {fallback}")
        return [("markdown", fallback)]

    raise ValueError("仅支持输出为 .md / .opml / .json；或使用 --export-all")


def export_outline(outline: dict, output_arg: str, export_all: bool):
    targets = resolve_output_targets(output_arg, export_all)
    for fmt, path in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "markdown":
            write_markdown(outline, path)
        elif fmt == "opml":
            write_opml(outline, path)
        elif fmt == "json":
            write_outline_json(outline, path)
        elif fmt == "mermaid":
            write_mermaid_markdown(outline, path)
        print(f"Saved {fmt}: {path}")


# ─────────────────────────────────────────
# 主流程
# ─────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Build visualization intermediates from knowledge graph JSON")
    parser.add_argument("--eu",      required=True, help="epistemic_units_corrected.json")
    parser.add_argument("--graph",   required=True, help="citation_graph.json")
    parser.add_argument("--aligned", default=None,  help="cognitive_nodes_aligned_llm.json (optional)")
    parser.add_argument("--output",  default="knowledge_graph.md")
    parser.add_argument("--export-all", action="store_true",
                        help="同时导出 Markdown / OPML / JSON / Mermaid 四种格式")
    args = parser.parse_args()

    print("Loading data...")
    anchor, eu_nodes, ref_map, eu_papers = load_data(
        args.eu, args.graph, args.aligned
    )

    print(f"  EU nodes:    {len(eu_nodes)}")
    print(f"  Paper nodes: {len(ref_map)}")
    resolved = sum(1 for eu in eu_nodes.values() if eu["status"] == "resolved")
    partial  = sum(1 for eu in eu_nodes.values() if eu["status"] == "partial")
    print(f"  Resolved:    {resolved}  Partial: {partial}")
    print()

    print("Building outline...")
    outline = build_outline(anchor, eu_nodes, ref_map, eu_papers)
    export_outline(outline, args.output, args.export_all)

    print()
    print("Structure summary:")
    from collections import Counter
    dim_count = Counter(eu["dimension"] for eu in eu_nodes.values())
    for dim in DIM_ORDER:
        n = dim_count.get(dim, 0)
        if n:
            eus = [eu for eu in eu_nodes.values() if eu["dimension"] == dim]
            total_papers = sum(
                sum(len(v) for v in eu_papers.get(eu["id"], {}).values())
                for eu in eus
            )
            print(f"  {dim.upper():12s}: {n} EU nodes, {total_papers} paper edges")


if __name__ == "__main__":
    main()
