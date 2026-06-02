"""Task bundle loading and visible context construction."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

from .contracts import GraphNode, Reference, TaskBundle, VisibleContext


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    return [value]


def _normalize_ref_id(ref_id: Any) -> str:
    text = str(ref_id)
    if text.startswith("ref_"):
        return text
    return f"ref_{text}" if text.isdigit() else text


def _normalize_expert_rubrics(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, str):
        parts = [part.strip() for part in value.split(";") if part.strip()]
        return [{"id": f"R{index}", "criterion": part} for index, part in enumerate(parts, start=1)]
    return [dict(item) if isinstance(item, Mapping) else {"text": str(item)} for item in _as_list(value)]


def parse_references(raw_refs: Any) -> Dict[str, Reference]:
    """Parse refs from refs.json or embedded citation metadata."""

    refs: Dict[str, Reference] = {}
    if isinstance(raw_refs, Mapping) and isinstance(raw_refs.get("references"), list):
        items = []
        for item in raw_refs["references"]:
            if not isinstance(item, Mapping):
                continue
            paper = item.get("paper") if isinstance(item.get("paper"), Mapping) else {}
            ref_id = paper.get("paper_id") or item.get("paper_id") or item.get("ref_id") or item.get("ref_num")
            metadata = {**dict(item), "paper": dict(paper)}
            if ref_id is not None:
                items.append((ref_id, metadata))
    elif isinstance(raw_refs, Mapping):
        items = raw_refs.items()
    else:
        items = [(item.get("id") or item.get("ref_id"), item) for item in _as_list(raw_refs) if isinstance(item, Mapping)]

    for key, value in items:
        if key is None:
            continue
        metadata = dict(value) if isinstance(value, Mapping) else {"value": value}
        paper = metadata.get("paper") if isinstance(metadata.get("paper"), Mapping) else {}
        ref_id = _normalize_ref_id(
            metadata.get("ref_id")
            or metadata.get("id")
            or metadata.get("paper_id")
            or paper.get("paper_id")
            or key
        )
        visible = bool(metadata.get("visible_to_agent", True))
        refs[ref_id] = Reference(ref_id=ref_id, metadata=metadata, visible_to_agent=visible)
    return refs


def parse_graph_nodes(raw_graph: Any) -> tuple[Dict[str, GraphNode], List[dict]]:
    """Parse graph nodes/edges while preserving unknown metadata."""

    if not isinstance(raw_graph, Mapping):
        return {}, []

    raw_nodes = raw_graph.get("nodes", {})
    raw_edges = _as_list(raw_graph.get("edges", [])) + _as_list(raw_graph.get("citation_edges", []))
    nodes: Dict[str, GraphNode] = {}
    if isinstance(raw_nodes, Mapping):
        node_items = raw_nodes.items()
    else:
        node_items = [(item.get("id") or item.get("node_id"), item) for item in _as_list(raw_nodes) if isinstance(item, Mapping)]

    for key, value in node_items:
        if key is None:
            continue
        metadata = dict(value) if isinstance(value, Mapping) else {}
        node_id = str(metadata.get("node_id") or metadata.get("id") or key)
        nodes[node_id] = GraphNode(
            node_id=node_id,
            text=str(metadata.get("text", "")),
            dimension=str(metadata.get("dimension", "")),
            metadata=metadata,
            visible_to_agent=bool(metadata.get("visible_to_agent", True)),
        )

    return nodes, [dict(edge) for edge in raw_edges if isinstance(edge, Mapping)]


def _embedded_records(raw: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    for value in raw.values():
        if isinstance(value, Mapping):
            if "original_text" in value or "source_subgraph" in value:
                yield value
            yield from _embedded_records(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, Mapping):
                    yield from _embedded_records(item)


def _select_query_record(raw: Mapping[str, Any], record_index: int = 0) -> Mapping[str, Any] | None:
    records = raw.get("records")
    if isinstance(records, list) and records:
        if record_index < 0 or record_index >= len(records):
            raise IndexError(f"record_index {record_index} out of range for {len(records)} records")
        record = records[record_index]
        return record if isinstance(record, Mapping) else None
    return None


def load_task_bundle(path: str | Path, *, record_index: int = 0, citation_path: str | Path | None = None) -> TaskBundle:
    """Load either a manifest-style task directory or a combined JSON artifact."""

    bundle_path = Path(path)
    if bundle_path.is_dir():
        task = _read_json(bundle_path / "task.json", {})
        expert_rubrics = _read_json(bundle_path / "expert_rubrics.json", [])
        raw_graph = _read_json(bundle_path / "graph.json", {})
        raw_refs = _read_json(bundle_path / "refs.json", {})
        search_config = _read_json(bundle_path / "search_config.json", {})
        task_id = str(task.get("task_id") or bundle_path.name)
        query = str(task.get("query") or task.get("prompt") or task.get("original_text") or "")
        raw = {
            "task": task,
            "expert_rubrics": expert_rubrics,
            "graph": raw_graph,
            "refs": raw_refs,
            "search_config": search_config,
        }
    else:
        raw = _read_json(bundle_path, {})
        selected_record = _select_query_record(raw, record_index) if isinstance(raw, Mapping) else None
        source = selected_record or raw

        expert_rubrics = source.get("expert_rubrics") or source.get("rubrics") or source.get("initial_points") or []
        search_config = raw.get("search_config", {})
        record_id = source.get("question_id") if isinstance(source, Mapping) else None
        base_task_id = str(raw.get("task_id") or raw.get("paper_id") or bundle_path.stem)
        task_id = f"{base_task_id}:{record_id}" if record_id else base_task_id
        query = str(source.get("query") or source.get("prompt") or source.get("original_text") or "")
        raw_graph = source.get("graph") or source.get("source_subgraph") or {}
        raw_refs = source.get("refs") or source.get("references") or raw.get("refs") or raw.get("references") or {}

        if not query:
            for record in _embedded_records(raw):
                if record.get("query") or record.get("original_text"):
                    query = str(record.get("query") or record["original_text"])
                    raw_graph = record.get("source_subgraph", raw_graph)
                    raw_refs = record.get("refs") or record.get("references") or raw_refs
                    break

        if citation_path is not None:
            raw_refs = _read_json(Path(citation_path), raw_refs)

    graph_nodes, graph_edges = parse_graph_nodes(raw_graph)
    references = parse_references(raw_refs)
    return TaskBundle(
        task_id=task_id,
        query=query,
        expert_rubrics=_normalize_expert_rubrics(expert_rubrics),
        graph_nodes=graph_nodes,
        graph_edges=graph_edges,
        references=references,
        search_config=dict(search_config) if isinstance(search_config, Mapping) else {},
        raw=dict(raw) if isinstance(raw, Mapping) else {},
    )


def load_task_bundle_pair(query_path: str | Path, citation_path: str | Path, *, record_index: int = 0) -> TaskBundle:
    """Load the current taskbundle/query_rubrics + taskbundle/citation pair."""

    return load_task_bundle(query_path, record_index=record_index, citation_path=citation_path)


def build_visible_context(bundle: TaskBundle) -> VisibleContext:
    """Apply visibility rules before handing context to an agent."""

    visible_nodes = {
        node_id: {
            "id": node.node_id,
            "dimension": node.dimension,
            "text": node.text,
            **{k: v for k, v in node.metadata.items() if k not in {"visible_to_agent"}},
        }
        for node_id, node in bundle.graph_nodes.items()
        if node.visible_to_agent
    }
    visible_refs = {
        ref_id: {k: v for k, v in ref.metadata.items() if k != "visible_to_agent"}
        for ref_id, ref in bundle.references.items()
        if ref.visible_to_agent
    }
    return VisibleContext(
        task_id=bundle.task_id,
        query=bundle.query,
        expert_rubrics=bundle.expert_rubrics,
        graph_nodes=visible_nodes,
        graph_edges=bundle.graph_edges,
        references=visible_refs,
        search_config=bundle.search_config,
        policy_notes=[
            "Graph nodes are soft evidence, not answer boundaries.",
            "Named refs may appear in rubrics only when visible_to_agent is true.",
            "Reasonable graph-external methods must remain eligible for credit.",
        ],
    )
