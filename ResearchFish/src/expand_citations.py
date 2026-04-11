"""
expand_citations.py
-------------------
对已完成的 paper_graph.json 中"明确用到的"引用论文，
进行递归下载、解析、抽取、构建，扩展引用子节点的知识图谱。

分阶段执行（适配 MinerU 离线/有限额场景）:

  Phase 1 - select:   筛选有意义的引用 → 查 OpenAlex 可下载性 → 输出 manifest
  Phase 2 - download:  根据 manifest 下载 PDF
  Phase 3 - restore:   对 MinerU 输出执行 restore_ocr_sections
  Phase 4 - pipeline:  复用已有 pipeline 跑 Step 2→6
  Phase 5 - merge:     将子论文图谱合并到母图谱，生成 expanded_graph.json

用法:
  # 1) 筛选 + 查可下载性（不需要 MinerU）
  python src/expand_citations.py select \\
    --paper-graph output/xxx/vlm/xxx_paper_graph.json \\
    --output-root output/ \\
    --max-expand 20 --min-confidence 0.7

  # 2) 下载 PDF
  python src/expand_citations.py download \\
    --manifest output/xxx/vlm/xxx_expand_manifest.json \\
    --output-root output/

  # ---- 用户在此处手动跑 MinerU（离线机器或云服务） ----
  # MinerU 输出放入 output/{doi_stem}/vlm/{doi_stem}_content_list.json

  # 3) 批量 restore
  python src/expand_citations.py restore \\
    --manifest output/xxx/vlm/xxx_expand_manifest.json \\
    --output-root output/

  # 4) 跑 pipeline (Step 2→6)
  python src/expand_citations.py pipeline \\
    --manifest output/xxx/vlm/xxx_expand_manifest.json \\
    --output-root output/ --workers 3

  # 5) 合并到母图谱
  python src/expand_citations.py merge \\
    --paper-graph output/xxx/vlm/xxx_paper_graph.json \\
    --manifest output/xxx/vlm/xxx_expand_manifest.json \\
    --output-root output/ \\
    --output output/xxx/vlm/xxx_expanded_graph.json
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Optional

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

sys.path.insert(0, str(SCRIPT_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("ExpandCitations")


# ============================================================
# 工具函数
# ============================================================

def doi_to_stem(doi: str) -> str:
    """DOI → 文件名安全的 stem，与现有体系一致。"""
    return doi.strip().replace("/", "_").replace("\\", "_")


def _file_ok(p: Path) -> bool:
    return p.exists() and p.stat().st_size > 10


# ============================================================
# Phase 1: SELECT — 筛选引用 + 查 OpenAlex 可下载性
# ============================================================

def _load_paper_graph(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_meaningful_citations(
    graph: dict,
    min_confidence: float = 0.0,
    citation_types: Optional[set[str]] = None,
) -> list[dict]:
    """从 paper_graph.json 提取有 citation_context 的引用。

    返回按 citation_type_confidence 降序排列的引用列表。
    """
    node_map: dict[str, dict] = {}
    for node in graph.get("nodes", []):
        node_map[node["id"]] = node

    results = []
    for rel in graph.get("relationships", []):
        if rel["type"] != "CITES":
            continue

        props = rel.get("properties", {})
        ctx = props.get("citation_context", "")
        ctype = props.get("citation_type", "")
        conf = props.get("citation_type_confidence", 0.0) or 0.0

        if not ctx or not ctx.strip():
            continue

        if conf < min_confidence:
            continue

        if citation_types and ctype not in citation_types:
            continue

        cited_node_id = rel["end"]
        cited_node = node_map.get(cited_node_id, {})
        cited_props = cited_node.get("properties", {})

        doi = cited_props.get("doi", "")
        if not doi:
            continue

        results.append({
            "ref_id": cited_props.get("paper_id", ""),
            "ref_num": props.get("ref_num"),
            "doi": doi,
            "title": cited_props.get("title", ""),
            "year": cited_props.get("year"),
            "venue": cited_props.get("venue", ""),
            "citation_type": ctype,
            "citation_type_confidence": conf,
            "citation_context": ctx[:500],
            "abstract": cited_props.get("abstract", "")[:300],
        })

    results.sort(key=lambda x: x.get("citation_type_confidence", 0), reverse=True)
    return results


def _query_openalex_pdf(doi: str, mailto: str = "") -> dict:
    """通过 DOI 查询 OpenAlex，返回 open_access PDF URL 信息。"""
    did = doi.strip().lower()
    params: dict[str, str] = {}
    if mailto:
        params["mailto"] = mailto

    try:
        resp = requests.get(
            f"https://api.openalex.org/works/https://doi.org/{did}",
            params=params,
            headers={"User-Agent": "expand-citations/1.0"},
            timeout=20,
        )
        if resp.status_code == 200:
            work = resp.json()
            oa = work.get("open_access", {})
            oa_url = oa.get("oa_url") or ""
            is_oa = oa.get("is_oa", False)

            best_loc = work.get("best_oa_location") or {}
            pdf_url = best_loc.get("pdf_url") or ""

            return {
                "found": True,
                "is_oa": is_oa,
                "oa_url": oa_url,
                "pdf_url": pdf_url,
                "openalex_id": work.get("id", ""),
            }
        elif resp.status_code == 404:
            return {"found": False, "is_oa": False, "oa_url": "", "pdf_url": ""}
        else:
            log.warning("OpenAlex API 返回 %d (DOI: %s)", resp.status_code, doi)
            return {"found": False, "is_oa": False, "oa_url": "", "pdf_url": ""}
    except Exception as e:
        log.warning("OpenAlex 查询失败 (DOI: %s): %s", doi, e)
        return {"found": False, "is_oa": False, "oa_url": "", "pdf_url": ""}


def run_select(args: argparse.Namespace) -> None:
    """Phase 1: 筛选引用，查询 OpenAlex，生成 manifest。"""
    graph_path = Path(args.paper_graph)
    graph = _load_paper_graph(graph_path)

    parent_paper_id = graph.get("paper_id", graph_path.stem)
    log.info("母论文: %s", parent_paper_id)

    citation_types = None
    if args.citation_types:
        citation_types = set(args.citation_types.split(","))

    citations = _extract_meaningful_citations(
        graph,
        min_confidence=args.min_confidence,
        citation_types=citation_types,
    )

    log.info("有 citation_context 且 confidence >= %.2f 的引用: %d 篇",
             args.min_confidence, len(citations))

    if args.max_expand > 0:
        citations = citations[:args.max_expand]
        log.info("限制扩展上限: %d 篇", len(citations))

    output_root = Path(args.output_root)
    manifest_entries = []
    downloadable = 0
    not_oa = 0

    for i, cite in enumerate(citations):
        doi = cite["doi"]
        stem = doi_to_stem(doi)
        paper_dir = output_root / stem / "vlm"

        if _file_ok(paper_dir / f"{stem}_paper_graph.json"):
            log.info("  [%d/%d] %s — 已有完整图谱，跳过", i + 1, len(citations), doi)
            continue

        log.info("  [%d/%d] 查询 OpenAlex: %s ...", i + 1, len(citations), doi)
        oa_info = _query_openalex_pdf(doi, mailto=args.openalex_mailto)

        pdf_url = oa_info.get("pdf_url") or oa_info.get("oa_url") or ""

        entry = {
            **cite,
            "doi_stem": stem,
            "openalex": oa_info,
            "pdf_url": pdf_url,
            "downloadable": bool(pdf_url),
            "status": "pending",
        }
        manifest_entries.append(entry)

        if pdf_url:
            downloadable += 1
        else:
            not_oa += 1

        if i < len(citations) - 1:
            time.sleep(0.15)

    manifest = {
        "parent_paper_id": parent_paper_id,
        "parent_paper_graph": str(graph_path),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_citations_in_graph": len(graph.get("nodes", [])) - 1,
        "selected_count": len(manifest_entries),
        "downloadable_count": downloadable,
        "not_oa_count": not_oa,
        "settings": {
            "min_confidence": args.min_confidence,
            "max_expand": args.max_expand,
            "citation_types": args.citation_types,
        },
        "entries": manifest_entries,
    }

    manifest_path = graph_path.with_name(
        graph_path.stem.replace("_paper_graph", "") + "_expand_manifest.json"
    )
    if args.manifest_output:
        manifest_path = Path(args.manifest_output)

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    log.info("")
    log.info("=" * 60)
    log.info("  Manifest 已生成: %s", manifest_path)
    log.info("  筛选引用:       %d 篇", len(manifest_entries))
    log.info("  可下载 (OA):    %d 篇", downloadable)
    log.info("  不可下载:       %d 篇", not_oa)
    log.info("=" * 60)

    if not_oa > 0:
        log.info("")
        log.info("以下论文无开放获取 PDF:")
        for e in manifest_entries:
            if not e["downloadable"]:
                log.info("  - [%s] %s", e["doi"], e["title"][:60])


# ============================================================
# Phase 2: DOWNLOAD — 根据 manifest 下载 PDF
# ============================================================

def _download_pdf(url: str, save_path: Path, timeout: int = 60) -> bool:
    """下载 PDF 到本地。"""
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": "expand-citations/1.0"},
            timeout=timeout,
            stream=True,
        )
        if resp.status_code == 200:
            content_type = resp.headers.get("content-type", "")
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            if save_path.stat().st_size < 1000:
                log.warning("  文件过小 (%d bytes)，可能不是有效 PDF", save_path.stat().st_size)
                return False
            return True
        else:
            log.warning("  下载失败: HTTP %d", resp.status_code)
            return False
    except Exception as e:
        log.warning("  下载异常: %s", e)
        return False


def run_download(args: argparse.Namespace) -> None:
    """Phase 2: 下载 PDF。"""
    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_root = Path(args.output_root)

    entries = manifest["entries"]
    downloadable = [e for e in entries if e.get("downloadable") and e["status"] == "pending"]

    log.info("Manifest: %s", manifest_path)
    log.info("待下载: %d / %d 篇", len(downloadable), len(entries))

    ok = 0
    fail = 0

    for i, entry in enumerate(downloadable):
        doi = entry["doi"]
        stem = entry["doi_stem"]
        pdf_url = entry["pdf_url"]
        pdf_dir = output_root / stem
        pdf_path = pdf_dir / f"{stem}_origin.pdf"

        if pdf_path.exists() and pdf_path.stat().st_size > 1000:
            log.info("  [%d/%d] %s — PDF 已存在，跳过", i + 1, len(downloadable), doi)
            entry["status"] = "downloaded"
            ok += 1
            continue

        log.info("  [%d/%d] 下载: %s", i + 1, len(downloadable), doi)
        log.info("    URL: %s", pdf_url)

        if _download_pdf(pdf_url, pdf_path):
            entry["status"] = "downloaded"
            ok += 1
            log.info("    OK (%d bytes)", pdf_path.stat().st_size)
        else:
            entry["status"] = "download_failed"
            fail += 1

        if i < len(downloadable) - 1:
            time.sleep(0.5)

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    log.info("")
    log.info("=" * 60)
    log.info("  下载完成: OK=%d, 失败=%d", ok, fail)
    log.info("  Manifest 已更新: %s", manifest_path)
    log.info("=" * 60)
    log.info("")
    log.info("下一步: 将 PDF 放到 MinerU 处理（离线/云服务）")
    log.info("MinerU 输出应放入:")
    log.info("  output/{doi_stem}/vlm/{doi_stem}_content_list.json")
    log.info("  或")
    log.info("  output/{doi_stem}/vlm/{doi_stem}_content_list_v2.json")


# ============================================================
# Phase 3: RESTORE — 对 MinerU 输出批量 restore_ocr_sections
# ============================================================

def run_restore(args: argparse.Namespace) -> None:
    """Phase 3: 对已有 MinerU 输出跑 restore。"""
    from restore_ocr_sections import restore_file, infer_output_path, discover_inputs

    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_root = Path(args.output_root)

    entries = manifest["entries"]
    ok = 0
    fail = 0
    skip = 0

    for i, entry in enumerate(entries):
        stem = entry["doi_stem"]
        vlm_dir = output_root / stem / "vlm"

        restored_path = vlm_dir / f"{stem}_restored_sections.json"
        if _file_ok(restored_path) and not args.force:
            skip += 1
            continue

        content_v2 = vlm_dir / f"{stem}_content_list_v2.json"
        content_v1 = vlm_dir / f"{stem}_content_list.json"

        input_path = None
        if content_v2.exists():
            input_path = content_v2
        elif content_v1.exists():
            input_path = content_v1

        if not input_path:
            if entry.get("status") in ("downloaded", "pending"):
                log.info("  [%d] %s — 未找到 MinerU 输出，等待处理",
                         i + 1, entry["doi"])
            continue

        log.info("  [%d/%d] restore: %s", i + 1, len(entries), stem)
        success, msg = restore_file(input_path, restored_path)
        if success:
            ok += 1
            entry["status"] = "restored"
            log.info("    OK: %s", msg)
        else:
            fail += 1
            entry["status"] = "restore_failed"
            log.warning("    FAIL: %s", msg)

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    log.info("")
    log.info("restore 完成: OK=%d, 失败=%d, 跳过=%d", ok, fail, skip)


# ============================================================
# Phase 4: PIPELINE — 复用现有 pipeline 跑 Step 2→6
# ============================================================

def _process_one_paper_steps2to5(
    paper: dict[str, Any],
    configs: dict[str, Any],
    from_step: int,
    to_step: int,
) -> tuple[bool, str]:
    """对单篇论文执行 Step 2→to_step（默认 5，不需要 citation_graph）。

    返回 (success, error_msg)。
    """
    from extract_epistemic_units_gemini import run_one_file as extract_one
    from validate_epistemic_units_claude import validate_one
    from decoupled_epistemic_review import fix_one
    from build_epistemic_hierarchy import process_single_paper

    stem = paper["stem"]
    try:
        if paper["need"].get(2) and from_step <= 2:
            extract_one(
                restored_path=paper["restored"],
                output_path=paper["eu_file"],
                cfg=configs["gemini_cfg"],
                system_prompt=configs["sys_prompt"],
            )

        eu_file = paper["eu_file"]
        if paper["need"].get(3) and from_step <= 3 and to_step >= 3:
            if not _file_ok(eu_file):
                return False, f"Step 3 需要 EU 文件: {eu_file}"
            validate_one(
                units_path=eu_file,
                restored_path=paper["restored"],
                report_path=paper["review_file"],
                cfg=configs["claude_cfg"],
                skill_prompt=configs["claude_skill"],
                sys_prompt=configs["sys_prompt"],
            )

        if paper["need"].get(4) and from_step <= 4 and to_step >= 4:
            if not _file_ok(paper["review_file"]):
                return False, f"Step 4 需要 review 文件: {paper['review_file']}"
            fix_one(
                units_path=eu_file,
                review_path=paper["review_file"],
                output_path=paper["corrected_file"],
                cfg=configs["gpt_cfg"],
                skill_prompt=configs["fix_skill"],
            )

        if paper["need"].get(5) and from_step <= 5 and to_step >= 5:
            corrected = paper["corrected_file"]
            if not _file_ok(corrected):
                return False, f"Step 5 需要 corrected 文件: {corrected}"
            process_single_paper(
                input_path=corrected,
                output_path=paper["hierarchy_file"],
                cfg=configs["hier_cfg"],
                system_prompt=configs["hier_sys_prompt"],
            )

        return True, ""
    except Exception as e:
        import traceback
        traceback.print_exc()
        return False, f"{type(e).__name__}: {e}"


def run_pipeline_phase(args: argparse.Namespace) -> None:
    """Phase 4: 对 restore 完成的论文跑 Step 2→5（不需要 citation_graph）。"""
    from run_pipeline import (
        discover_papers,
        load_all_configs,
        ProgressTracker,
    )
    from concurrent.futures import ThreadPoolExecutor, as_completed

    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    output_root = Path(args.output_root)
    to_step = args.to_step

    ready_stems = []
    for entry in manifest["entries"]:
        stem = entry["doi_stem"]
        vlm_dir = output_root / stem / "vlm"
        restored = vlm_dir / f"{stem}_restored_sections.json"
        if _file_ok(restored):
            ready_stems.append(stem)

    if not ready_stems:
        log.info("没有可以跑 pipeline 的论文（需先完成 MinerU + restore）")
        return

    log.info("发现 %d 篇已 restore 的论文，准备跑 pipeline (Step %d→%d)",
             len(ready_stems), args.from_step, to_step)

    papers = discover_papers(
        output_root=output_root,
        from_step=args.from_step,
        force=args.force,
    )

    ready_set = set(ready_stems)
    papers = [p for p in papers if p["stem"] in ready_set]

    if not papers:
        log.info("所有论文已处理完毕，无需操作")
        return

    log.info("实际需要处理: %d 篇", len(papers))

    configs = load_all_configs(args)
    tracker = ProgressTracker(len(papers))

    def _worker(paper: dict) -> None:
        ok, err = _process_one_paper_steps2to5(
            paper, configs, args.from_step, to_step)
        if ok:
            tracker.mark_ok(paper["stem"])
        else:
            failed_step = 2
            for s, f in [(2, paper["eu_file"]), (3, paper["review_file"]),
                         (4, paper["corrected_file"]), (5, paper["hierarchy_file"])]:
                if not _file_ok(f):
                    failed_step = s
                    break
            tracker.mark_fail(paper["stem"], failed_step, err)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(_worker, p): p for p in papers}
        try:
            for fut in as_completed(futures):
                fut.result()
        except KeyboardInterrupt:
            log.warning("中断，等待运行中的任务完成...")
            pool.shutdown(wait=True, cancel_futures=True)

    log.info(tracker.summary())

    for entry in manifest["entries"]:
        stem = entry["doi_stem"]
        hierarchy_path = output_root / stem / "vlm" / f"{stem}_hierarchy.json"
        if _file_ok(hierarchy_path):
            entry["status"] = "completed"

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


# ============================================================
# Phase 5: MERGE — 将子图谱合并到母图谱
# ============================================================

def _find_hierarchy_file(vlm_dir: Path, stem: str) -> Optional[Path]:
    """按优先级查找 hierarchy 文件。"""
    for suffix in ("_hierarchy_NEW3.json", "_hierarchy.json"):
        p = vlm_dir / f"{stem}{suffix}"
        if _file_ok(p):
            return p
    return None


def _load_hierarchy_for_merge(path: Path) -> dict:
    """加载 hierarchy JSON，返回 {paper_id, units, edges, layers}。"""
    raw = json.loads(path.read_text(encoding="utf-8"))
    paper_id = raw.get("paper_id", path.stem)

    units = []
    for u in raw.get("units", []):
        props = u.get("properties") or u
        units.append({
            "local_id":        props.get("local_id", ""),
            "dimension":       props.get("dimension", ""),
            "text":            props.get("text", ""),
            "source_section":  props.get("source_section", ""),
            "trigger_phrase":  props.get("trigger_phrase", ""),
            "citations":       props.get("citations", []),
            "confidence":      props.get("confidence", 0.0),
        })

    hierarchy = raw.get("hierarchy", {})
    edges = hierarchy.get("edges", [])
    layers = hierarchy.get("layers", {})

    return {
        "paper_id": paper_id,
        "units": units,
        "edges": edges,
        "layers": layers,
    }


def run_merge(args: argparse.Namespace) -> None:
    """Phase 5: 从子论文的 hierarchy.json 读取 EU 节点和层级边，
    合并到母图谱，生成 expanded_graph。

    不依赖子论文的 paper_graph.json（因为子论文只跑到 Step 5）。
    """
    parent_graph_path = Path(args.paper_graph)
    manifest_path = Path(args.manifest)
    output_root = Path(args.output_root)

    parent = _load_paper_graph(parent_graph_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    parent_paper_id = parent["paper_id"]
    parent_nodes = list(parent.get("nodes", []))
    parent_rels = list(parent.get("relationships", []))

    child_count = 0
    child_eu_total = 0
    child_hier_edges_total = 0

    existing_node_ids = {n["id"] for n in parent_nodes}
    existing_rel_ids = {r["id"] for r in parent_rels}

    for entry in manifest["entries"]:
        if entry.get("status") != "completed":
            continue

        stem = entry["doi_stem"]
        doi = entry["doi"]
        ref_id = entry.get("ref_id", "")
        vlm_dir = output_root / stem / "vlm"

        hier_path = _find_hierarchy_file(vlm_dir, stem)
        if not hier_path:
            log.warning("  %s — 未找到 hierarchy 文件，跳过", stem)
            continue

        try:
            child_data = _load_hierarchy_for_merge(hier_path)
        except Exception as e:
            log.warning("  无法加载 hierarchy %s: %s", hier_path, e)
            continue

        child_paper_id = child_data["paper_id"]
        units = child_data["units"]
        edges = child_data["edges"]
        child_count += 1

        # 将母图中该引用的 CitedPaper 节点升级，添加 "ExpandedPaper" 标签
        parent_cited_node_id = f"paper:{ref_id}" if ref_id else None
        for node in parent_nodes:
            if node["id"] == parent_cited_node_id:
                if "ExpandedPaper" not in node.get("labels", []):
                    node["labels"].append("ExpandedPaper")
                node["properties"]["expanded"] = True
                node["properties"]["child_hierarchy"] = str(hier_path)
                node["properties"]["child_eu_count"] = len(units)
                break

        # 添加子论文的 EU 节点
        from build_paper_graph import DIMENSION_LABEL
        for u in units:
            local_id = u["local_id"]
            dim = u["dimension"]
            eu_node_id = f"child:{stem}:eu:{child_paper_id}:{local_id}"
            dim_label = DIMENSION_LABEL.get(dim, dim.capitalize())

            if eu_node_id in existing_node_ids:
                continue

            parent_nodes.append({
                "id": eu_node_id,
                "labels": ["EpistemicUnit", dim_label],
                "properties": {
                    "local_id": local_id,
                    "dimension": dim,
                    "text": u["text"],
                    "source_section": u.get("source_section", ""),
                    "trigger_phrase": u.get("trigger_phrase", ""),
                    "confidence": u.get("confidence", 0.0),
                    "source_paper_doi": doi,
                    "source_paper_id": child_paper_id,
                },
            })
            existing_node_ids.add(eu_node_id)
            child_eu_total += 1

        # 添加子论文的层级关系边
        for edge in edges:
            src_local = edge.get("source", "")
            tgt_local = edge.get("target", "")
            rel_type = edge.get("relation", "supports")

            src_id = f"child:{stem}:eu:{child_paper_id}:{src_local}"
            tgt_id = f"child:{stem}:eu:{child_paper_id}:{tgt_local}"
            rel_id = f"child:{stem}:hier:{src_local}:{rel_type}:{tgt_local}"

            if rel_id in existing_rel_ids:
                continue
            if src_id not in existing_node_ids or tgt_id not in existing_node_ids:
                continue

            parent_rels.append({
                "id": rel_id,
                "type": rel_type.upper(),
                "start": src_id,
                "end": tgt_id,
                "properties": {
                    "source": "expand_citations",
                    "source_paper_doi": doi,
                    "confidence": edge.get("confidence", 0.0),
                    "reasoning": edge.get("reasoning", ""),
                },
            })
            existing_rel_ids.add(rel_id)
            child_hier_edges_total += 1

        # 添加 EXPANDS_TO 边: CitedPaper → child EU nodes
        if parent_cited_node_id and parent_cited_node_id in existing_node_ids:
            for u in units:
                local_id = u["local_id"]
                child_eu_id = f"child:{stem}:eu:{child_paper_id}:{local_id}"
                expand_rel_id = f"rel:{parent_cited_node_id}:EXPANDS_TO:{child_eu_id}"

                if expand_rel_id in existing_rel_ids:
                    continue

                parent_rels.append({
                    "id": expand_rel_id,
                    "type": "EXPANDS_TO",
                    "start": parent_cited_node_id,
                    "end": child_eu_id,
                    "properties": {
                        "source": "expand_citations",
                        "child_paper_doi": doi,
                        "dimension": u["dimension"],
                    },
                })
                existing_rel_ids.add(expand_rel_id)

    parent_stats = parent.get("statistics", {})
    expanded_output = {
        "paper_id": parent_paper_id,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "expanded": True,
        "sources": {
            "parent_graph": str(parent_graph_path),
            "manifest": str(manifest_path),
        },
        "statistics": {
            "total_nodes": len(parent_nodes),
            "total_relationships": len(parent_rels),
            "parent_eu_nodes": parent_stats.get("eu_nodes", 0),
            "parent_cited_papers": parent_stats.get("cited_papers", 0),
            "child_papers_merged": child_count,
            "child_eu_nodes_added": child_eu_total,
            "child_hierarchy_edges_added": child_hier_edges_total,
        },
        "layers": parent.get("layers", {}),
        "nodes": parent_nodes,
        "relationships": parent_rels,
        "alignment_details": parent.get("alignment_details", []),
    }

    output_path = Path(args.output) if args.output else parent_graph_path.with_name(
        parent_graph_path.stem.replace("_paper_graph", "") + "_expanded_graph.json"
    )
    output_path.write_text(
        json.dumps(expanded_output, ensure_ascii=False, indent=2), encoding="utf-8")

    log.info("")
    log.info("=" * 60)
    log.info("  Expanded graph 已生成: %s", output_path)
    log.info("  合并子论文:    %d 篇", child_count)
    log.info("  新增 EU 节点:  %d 个", child_eu_total)
    log.info("  新增层级边:    %d 条", child_hier_edges_total)
    log.info("  总节点数:      %d", len(parent_nodes))
    log.info("  总关系数:      %d", len(parent_rels))
    log.info("=" * 60)


# ============================================================
# CLI
# ============================================================

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="引用论文递归扩展 — 分阶段执行",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="phase", help="执行阶段")

    # ---- select ----
    p_sel = sub.add_parser("select", help="筛选引用 + 查 OpenAlex 可下载性")
    p_sel.add_argument("--paper-graph", required=True,
                       help="母论文的 paper_graph.json")
    p_sel.add_argument("--output-root", type=Path,
                       default=PROJECT_ROOT / "output",
                       help="output 根目录")
    p_sel.add_argument("--max-expand", type=int, default=0,
                       help="最多扩展 N 篇 (0=不限)")
    p_sel.add_argument("--min-confidence", type=float, default=0.0,
                       help="最小 citation_type_confidence 阈值")
    p_sel.add_argument("--citation-types", default=None,
                       help="逗号分隔的 citation_type 过滤 "
                            "(如 derivative,supportive)")
    p_sel.add_argument("--openalex-mailto", default="",
                       help="OpenAlex polite pool 邮箱")
    p_sel.add_argument("--manifest-output", default=None,
                       help="manifest 输出路径（可选，默认与 paper_graph 同目录）")

    # ---- download ----
    p_dl = sub.add_parser("download", help="根据 manifest 下载 PDF")
    p_dl.add_argument("--manifest", required=True,
                      help="manifest JSON 路径")
    p_dl.add_argument("--output-root", type=Path,
                      default=PROJECT_ROOT / "output",
                      help="output 根目录")

    # ---- restore ----
    p_rst = sub.add_parser("restore",
                           help="对 MinerU 输出批量 restore_ocr_sections")
    p_rst.add_argument("--manifest", required=True,
                       help="manifest JSON 路径")
    p_rst.add_argument("--output-root", type=Path,
                       default=PROJECT_ROOT / "output",
                       help="output 根目录")
    p_rst.add_argument("--force", action="store_true",
                       help="覆盖已有的 restored_sections")

    # ---- pipeline ----
    p_pipe = sub.add_parser("pipeline",
                            help="对已 restore 的论文跑 Step 2→5"
                                 "（默认不跑 Step 6，因子论文无需 citation_graph）")
    p_pipe.add_argument("--manifest", required=True,
                        help="manifest JSON 路径")
    p_pipe.add_argument("--output-root", type=Path,
                        default=PROJECT_ROOT / "output",
                        help="output 根目录")
    p_pipe.add_argument("--workers", type=int, default=3,
                        help="并发论文数")
    p_pipe.add_argument("--from-step", type=int, default=2,
                        choices=[2, 3, 4, 5],
                        help="从第几步开始 (default: 2)")
    p_pipe.add_argument("--to-step", type=int, default=5,
                        choices=[2, 3, 4, 5],
                        help="到第几步结束 (default: 5，即只跑到 hierarchy)")
    p_pipe.add_argument("--force", action="store_true",
                        help="强制重跑")
    grp = p_pipe.add_argument_group("模型配置 (与 run_pipeline.py 一致)")
    grp.add_argument("--config-gemini", type=Path, default=None)
    grp.add_argument("--config-claude", type=Path, default=None)
    grp.add_argument("--config-gpt", type=Path, default=None)
    grp.add_argument("--config-hierarchy", type=Path, default=None)
    grp.add_argument("--config-graph", type=Path, default=None)

    # ---- merge ----
    p_mrg = sub.add_parser("merge", help="将子图谱合并到母图谱")
    p_mrg.add_argument("--paper-graph", required=True,
                       help="母论文的 paper_graph.json")
    p_mrg.add_argument("--manifest", required=True,
                       help="manifest JSON 路径")
    p_mrg.add_argument("--output-root", type=Path,
                       default=PROJECT_ROOT / "output",
                       help="output 根目录")
    p_mrg.add_argument("--output", default=None,
                       help="输出路径（默认: *_expanded_graph.json）")

    return ap


def main() -> None:
    ap = build_parser()
    args = ap.parse_args()

    if not args.phase:
        ap.print_help()
        return

    dispatch = {
        "select":   run_select,
        "download": run_download,
        "restore":  run_restore,
        "pipeline": run_pipeline_phase,
        "merge":    run_merge,
    }

    dispatch[args.phase](args)


if __name__ == "__main__":
    main()
