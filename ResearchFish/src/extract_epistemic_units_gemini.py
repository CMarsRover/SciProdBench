from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from openai import OpenAI


DIMENSIONS = [
    "formulation",
    "claim",
    "experiment",
    "mechanism",
    "evidence",
    "assumption",
    "boundary",
    "contrast",
    "open",
]

# DIMENSION_SECTION_TARGETS: dict[str, list[str]] = {
#     "formulation": ["ABSTRACT", "INTRODUCTION", "MATERIAL AND METHODS"],
#     "claim": ["ABSTRACT", "INTRODUCTION", "DISCUSSION"],
#     "mechanism": ["MATERIAL AND METHODS", "RESULTS", "DISCUSSION"],
#     "evidence": ["RESULTS", "ABSTRACT"],
#     "assumption": ["INTRODUCTION", "MATERIAL AND METHODS", "DISCUSSION","RESULTS"],
#     "boundary": ["INTRODUCTION", "MATERIAL AND METHODS", "DISCUSSION","RESULTS"],
#     "contrast": ["INTRODUCTION", "MATERIAL AND METHODS", "DISCUSSION","RESULTS"],
#     "open": ["DISCUSSION", "INTRODUCTION"],
# }
DIMENSION_SECTION_TARGETS: dict[str, list[str]] = {
    "experiment":  ["MATERIAL AND METHODS", "RESULTS"],
    "formulation": ["ABSTRACT", "INTRODUCTION", "MATERIAL AND METHODS"],
    "claim":       ["ABSTRACT", "INTRODUCTION", "DISCUSSION"],
    "mechanism":   ["RESULTS", "DISCUSSION"],
    "evidence":    ["ABSTRACT", "RESULTS"],
    "assumption":  ["INTRODUCTION", "MATERIAL AND METHODS", "DISCUSSION"],
    "boundary":    ["MATERIAL AND METHODS", "DISCUSSION"],
    "contrast":    ["INTRODUCTION", "DISCUSSION"],
    "open":        ["INTRODUCTION", "DISCUSSION", "CONCLUSION"],
}

TRIGGER_PATTERNS: dict[str, str] = {
    "experiment": r"\b(we performed|we used|we tested|we implemented|we evaluated|we compared|we analyzed|we measured|we observed|we quantified|we calculated|we simulated|we modeled|we estimated|we predicted|we derived|we inferred|we concluded|we verified|we validated|we confirmed|we demonstrated|we proved|we showed|we found|we obtained|we achieved|we obtained|we achieved|we obtained|we achieved)\b",
    "formulation": r"\b(we formulate|can be modeled as|defined as|the problem is to find|formally[, ]+given|we frame this as|treated as)\b",
    "claim": r"\b(we demonstrate|we show that|our method achieves|outperforms|we present|results indicate that|significantly improves|proof-of-concept)\b",
    "mechanism": r"\b(because|due to|mediated by|achieved through|mechanism involves|this is explained by|enabled by|driven by|relies on)\b",
    "evidence": r"\b(showed|measured|observed|p\s*[<=>]|fold change|as compared to|increased|decreased)\b",
    "assumption": r"\b(we assume|assuming that|under the premise|requires that|is valid when|provided that|presupposes|conditioned on|is based on)\b",
    "boundary": r"\b(limitation|does not|cannot|fails when|is not applicable|restricted to|may not generalize|only valid for|caveat|with exception of)\b",
    "contrast": r"\b(unlike|in contrast to|compared to|whereas|previous methods|existing approaches fail|superior to|differs from|in contrast)\b",
    "open": r"\b(remains unclear|open question|future work|remains to be|it would be interesting|warrants further investigation|not yet addressed|important direction|unknown)\b",
}


@dataclass
class Config:
    model_name: str
    api_key: str
    api_base_url: str | None


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_config(path: Path) -> Config:
    cfg = load_yaml(path)
    for k in ("model_name", "api_key"):
        if k not in cfg:
            raise ValueError(f"配置缺少字段: {k}")
    return Config(
        model_name=cfg["model_name"],
        api_key=cfg["api_key"],
        api_base_url=cfg.get("api_base_url"),
    )


def normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def split_chunks(text: str, chunk_size: int = 2600, overlap: int = 250) -> list[str]:
    t = normalize_ws(text)
    if not t:
        return []
    out: list[str] = []
    i = 0
    n = len(t)
    while i < n:
        j = min(i + chunk_size, n)
        out.append(t[i:j])
        if j >= n:
            break
        i = max(j - overlap, i + 1)
    return out


def split_sentences(text: str) -> list[str]:
    t = normalize_ws(text)
    if not t:
        return []
    parts = re.split(r"(?<=[\.\?!;])\s+", t)
    return [p.strip() for p in parts if p.strip()]


def build_index(restored: dict[str, Any]) -> dict[str, Any]:
    sections = restored.get("sections", [])
    section_map: dict[str, dict[str, Any]] = {}
    subsection_map: dict[str, dict[str, Any]] = {}
    inventory: list[dict[str, Any]] = []

    for sec in sections:
        s_name = sec.get("section", "")
        s_text = sec.get("content", "")
        s_chunks = split_chunks(s_text)
        sid = f"sec::{s_name}"
        section_map[sid] = {
            "section": s_name,
            "chunks": s_chunks,
            "page_idx_start": sec.get("page_idx_start"),
            "page_idx_end": sec.get("page_idx_end"),
        }
        inventory.append(
            {
                "id": sid,
                "type": "section",
                "title": s_name,
                "chunk_count": len(s_chunks),
                "page_idx_start": sec.get("page_idx_start"),
                "page_idx_end": sec.get("page_idx_end"),
            }
        )

        for i, sub in enumerate(sec.get("subsections", []), start=1):
            sub_title = sub.get("title", f"sub_{i}")
            sub_text = sub.get("content", "")
            sub_chunks = split_chunks(sub_text)
            subid = f"sub::{s_name}::{i}"
            subsection_map[subid] = {
                "section": s_name,
                "title": sub_title,
                "chunks": sub_chunks,
                "page_idx_start": sub.get("page_idx_start"),
                "page_idx_end": sub.get("page_idx_end"),
            }
            inventory.append(
                {
                    "id": subid,
                    "type": "subsection",
                    "section": s_name,
                    "title": sub_title,
                    "chunk_count": len(sub_chunks),
                    "page_idx_start": sub.get("page_idx_start"),
                    "page_idx_end": sub.get("page_idx_end"),
                }
            )

    return {
        "inventory": inventory,
        "sections": section_map,
        "subsections": subsection_map,
    }


def pre_scan_candidates(restored: dict[str, Any], max_per_dim: int = 30) -> dict[str, Any]:
    section_text: dict[str, str] = {}
    for sec in restored.get("sections", []):
        name = str(sec.get("section", "")).strip()
        if name:
            section_text[name] = normalize_ws(str(sec.get("content", "")))

    out: dict[str, Any] = {}
    for dim in DIMENSIONS:
        sections = DIMENSION_SECTION_TARGETS.get(dim, [])
        rgx = re.compile(TRIGGER_PATTERNS[dim], re.IGNORECASE)
        hits: list[dict[str, Any]] = []
        for sec_name in sections:
            text = section_text.get(sec_name, "")
            if not text:
                continue
            for sent in split_sentences(text):
                m = rgx.search(sent)
                if not m:
                    continue
                hits.append(
                    {
                        "section": sec_name,
                        "trigger": m.group(0),
                        "sentence": sent[:700],
                    }
                )
                if len(hits) >= max_per_dim:
                    break
            if len(hits) >= max_per_dim:
                break
        out[dim] = {"candidate_count": len(hits), "candidates": hits}
    return out


def list_context(index: dict[str, Any], section_filter: str | None = None) -> dict[str, Any]:
    rows = index["inventory"]
    if section_filter:
        rows = [r for r in rows if r.get("section") == section_filter or r.get("title") == section_filter]
    return {"items": rows, "count": len(rows)}


def get_context(index: dict[str, Any], ctx_id: str, chunk_start: int = 0, chunk_count: int = 2) -> dict[str, Any]:
    if ctx_id in index["sections"]:
        info = index["sections"][ctx_id]
        chunks = info["chunks"]
        sl = chunks[chunk_start: chunk_start + chunk_count]
        return {
            "id": ctx_id,
            "type": "section",
            "section": info["section"],
            "chunk_start": chunk_start,
            "chunk_count": len(sl),
            "chunks": sl,
        }
    if ctx_id in index["subsections"]:
        info = index["subsections"][ctx_id]
        chunks = info["chunks"]
        sl = chunks[chunk_start: chunk_start + chunk_count]
        return {
            "id": ctx_id,
            "type": "subsection",
            "section": info["section"],
            "title": info["title"],
            "chunk_start": chunk_start,
            "chunk_count": len(sl),
            "chunks": sl,
        }
    return {"error": f"unknown context id: {ctx_id}"}


def search_triggers(index: dict[str, Any], pattern: str, max_hits: int = 20) -> dict[str, Any]:
    rgx = re.compile(pattern, re.IGNORECASE)
    hits: list[dict[str, Any]] = []
    for item in index["inventory"]:
        cid = item["id"]
        source = index["sections"].get(cid) or index["subsections"].get(cid)
        if not source:
            continue
        text = " ".join(source.get("chunks", []))
        if not text:
            continue
        for m in rgx.finditer(text):
            s = max(0, m.start() - 120)
            e = min(len(text), m.end() + 120)
            hits.append(
                {
                    "id": cid,
                    "match": m.group(0),
                    "snippet": text[s:e],
                }
            )
            if len(hits) >= max_hits:
                return {"hits": hits, "count": len(hits)}
    return {"hits": hits, "count": len(hits)}


def normalize_citations(raw_citations: Any) -> list[str]:
    """
    规范化引用编号：
    - 拆分 "40, 84" -> "40", "84"
    - 展开区间 "80-82" -> "80", "81", "82"
    - 去重并按数字升序排序
    """
    if not isinstance(raw_citations, list):
        return []

    numeric_values: set[int] = set()
    other_tokens: set[str] = set()

    for item in raw_citations:
        text = str(item or "").strip()
        if not text:
            continue
        parts = re.split(r"[;,/]\s*", text)
        for part in parts:
            token = part.strip()
            token = token.strip("()[]{}")
            if not token:
                continue
            # 只接受“纯数字”或“纯区间”，避免把 S1 误抽成 1
            if re.fullmatch(r"\d+", token):
                numeric_values.add(int(token))
                continue
            if re.fullmatch(r"\d+\s*-\s*\d+", token):
                s_raw, e_raw = re.split(r"\s*-\s*", token)
                start, end = int(s_raw), int(e_raw)
                if start <= end and (end - start) <= 200:
                    for x in range(start, end + 1):
                        numeric_values.add(x)
                else:
                    other_tokens.add(f"{start}-{end}")
                continue
            # 其余按非标准 token 保留
            other_tokens.add(token)

    ordered = [str(x) for x in sorted(numeric_values)]
    ordered.extend(sorted(other_tokens))
    return ordered


def validate_and_fix_units(units: Any, paper_id: str) -> list[dict[str, Any]]:
    if not isinstance(units, list):
        return []
    fixed: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()
    counters: dict[str, int] = {d: 0 for d in DIMENSIONS}

    for u in units:
        if not isinstance(u, dict):
            continue
        props = u.get("properties", {})
        if not isinstance(props, dict):
            props = {}
        dim = str(props.get("dimension", "")).strip().lower()
        if dim not in DIMENSIONS:
            continue
        counters[dim] += 1
        local_id = props.get("local_id") or f"{dim}_{counters[dim]}"
        labels = u.get("labels")
        if not isinstance(labels, list):
            labels = ["EpistemicUnit", dim]
        else:
            if "EpistemicUnit" not in labels:
                labels.insert(0, "EpistemicUnit")
            if dim not in labels:
                labels.append(dim)
        dataset_ref = props.get("dataset_ref")
        if not isinstance(dataset_ref, dict):
            dataset_ref = {}
        sq = props.get("search_queries", {})
        if not isinstance(sq, dict):
            sq = {}

        fixed.append(
            {
                "labels": labels,
                "properties": {
                    "paper_id": paper_id,
                    "local_id": str(local_id),
                    "dimension": dim,
                    "text": str(props.get("text", "")).strip(),
                    "source_section": str(props.get("source_section", "")).strip(),
                    "source_sent_ids": props.get("source_sent_ids") if isinstance(props.get("source_sent_ids"), list) else [],
                    "trigger_phrase": str(props.get("trigger_phrase", "")).strip(),
                    "dataset_ref": {
                        "has_public_data": str(dataset_ref.get("has_public_data", False)).strip(),
                        "repository": dataset_ref.get("repository", None),
                        "accession_id": str(dataset_ref.get("accession_id", None)).strip(),
                        "url_hint": str(dataset_ref.get("url_hint", None)).strip(),
                        "computable_type": str(dataset_ref.get("computable_type", None)).strip(),
                        },
                    "search_queries": {
                        "local_db": str(sq.get("local_db", "")).strip(),
                        "web_search": str(sq.get("web_search", "")).strip(),
                        "web_browse": None,
                    },
                    "status": "unresolved",
                    "citations": normalize_citations(props.get("citations")),
                    "confidence": 0.0,
                    "reproducibility_note": props.get("reproducibility_note", None),
                    "created_by": "LLM",
                    "created_at": str(props.get("created_at") or now),
                },
            }
        )
    return fixed


def _extract_first_json_array_block(text: str) -> str | None:
    """从文本中提取第一个完整的 JSON 数组块（支持跨行）。"""
    start = text.find("[")
    while start != -1:
        depth = 0
        in_str = False
        escaped = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
                continue
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
        start = text.find("[", start + 1)
    return None


def _escape_invalid_backslashes(text: str) -> str:
    """
    修复 JSON 字符串中的非法反斜杠转义：
    将 \\x 形式（x 非 JSON 合法转义）改为 \\\\x，避免 Invalid \\escape。
    """
    return re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", text)


def _coerce_parsed_root_to_unit_list(parsed: Any) -> list[Any] | None:
    """
    将 json.loads 的根值规范为 EpistemicUnit 对象列表。
    兼容：数组、[{\"units\": [...]}]、单对象（system 示例常为单个 {...}）、常见包装键。
    """
    if isinstance(parsed, list):
        return parsed
    if not isinstance(parsed, dict):
        return None
    nested = parsed.get("units")
    if isinstance(nested, list):
        return nested
    for key in ("epistemic_units", "items", "data", "results"):
        v = parsed.get(key)
        if isinstance(v, list):
            return v
    props = parsed.get("properties")
    if isinstance(props, dict) and (
        str(props.get("dimension", "")).strip()
        or str(props.get("text", "")).strip()
    ):
        return [parsed]
    return None


def _parse_units_from_final_text(final_text: str, paper_id: str) -> list[dict[str, Any]]:
    candidates: list[str] = []
    txt = final_text.strip()
    if not txt:
        print("[WARN] 模型最终回复为空，无法解析 units。")
        return []

    # 1) 直接尝试整段解析
    candidates.append(txt)

    # 2) 优先提取 ```json ... ``` 代码块
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)\s*```", txt, flags=re.IGNORECASE):
        block = m.group(1).strip()
        if block:
            candidates.append(block)

    # 3) 提取第一个平衡 JSON 数组
    arr = _extract_first_json_array_block(txt)
    if arr:
        candidates.append(arr.strip())

    seen: set[str] = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        for payload in (cand, _escape_invalid_backslashes(cand)):
            try:
                parsed = json.loads(payload)
                units_list = _coerce_parsed_root_to_unit_list(parsed)
                if units_list is not None:
                    return validate_and_fix_units(units_list, paper_id=paper_id)
            except Exception:
                continue

    print("[WARN] LLM 输出无法解析为 JSON，已跳过该文件。")
    return []


def run_agent(
    cfg: Config,
    system_prompt: str,
    index: dict[str, Any],
    paper_id: str,
    candidate_pool: dict[str, Any],
    max_turns: int = 20,
) -> list[dict[str, Any]]:
    client_kwargs: dict[str, Any] = {"api_key": cfg.api_key}
    if cfg.api_base_url:
        client_kwargs["base_url"] = cfg.api_base_url
    client = OpenAI(**client_kwargs)

    tools = [
        {
            "type": "function",
            "function": {
                "name": "list_context",
                "description": "列出可用 section/subsection 上下文清单，支持按 section 过滤。",
                "parameters": {
                    "type": "object",
                    "properties": {"section_filter": {"type": "string"}},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_context",
                "description": "按上下文ID读取正文分块，供抽取节点使用。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "ctx_id": {"type": "string"},
                        "chunk_start": {"type": "integer"},
                        "chunk_count": {"type": "integer"},
                    },
                    "required": ["ctx_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_triggers",
                "description": "在已索引内容中按正则匹配触发词，返回命中片段。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string"},
                        "max_hits": {"type": "integer"},
                    },
                    "required": ["pattern"],
                },
            },
        },
    ]

    inventory_preview = {
        "paper_id": paper_id,
        "inventory_count": len(index["inventory"]),
        "inventory": index["inventory"][:120],
    }
    user_prompt = (
        "你需要从给定论文中抽取 EpistemicUnits。\n"
        "必须遵守 system 指令里的 section 约束、trigger phrase 约束、JSON schema。\n"
        "你现在只能通过工具按需读取上下文，不允许假设未读取内容。\n"
        f"目标维度为: {', '.join(DIMENSIONS)}。\n"
        "抽取策略必须是 EXHAUSTIVE：在目标 section 范围内尽可能穷举，不要每个维度只给1条。\n"
        "如果某维度存在多个独立触发句/证据句，必须输出多条节点（每条节点只对应一个最小可验证命题）。\n"
        "禁止为了凑数量而重复改写同一句；也禁止把多个命题合并成一条。\n"
        "优先覆盖 candidate_pool 中的候选句，并可继续工具检索补充。\n"
        "当 candidate_count > extracted_count 时，说明仍有漏项，请继续抽取直到基本覆盖。\n"
        "若某维度在目标 section 中确实没有有效候选，可输出0条。\n"
        f"候选池：{json.dumps(candidate_pool, ensure_ascii=False)}\n"
        f"先看索引：{json.dumps(inventory_preview, ensure_ascii=False)}\n"
        "最后只输出 JSON 数组（每个元素是一个 EpistemicUnit）。即使只有一条也必须是数组，例如 [{...}]；"
        "禁止只输出单个对象（无外层方括号）。不要输出解释文本或 markdown。"
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    def _extract_text_content(content: Any) -> str:
        """兼容 content 为 str 或 list 的情况"""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict):
                    parts.append(part.get("text", "") or part.get("content", ""))
                elif isinstance(part, str):
                    parts.append(part)
            return "".join(parts)
        return str(content) if content else ""

    final_text = ""
    for _ in range(max_turns):
        resp = client.chat.completions.create(
            model=cfg.model_name,
            messages=messages,
            tools=tools,
            max_tokens=16384,  # 增加 token 限制
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump())

        if not msg.tool_calls:
            final_text = _extract_text_content(msg.content)
            break

        for tc in msg.tool_calls:
            fn_name = tc.function.name
            args = json.loads(tc.function.arguments or "{}")
            if fn_name == "list_context":
                result = list_context(index, args.get("section_filter"))
            elif fn_name == "get_context":
                result = get_context(
                    index=index,
                    ctx_id=args.get("ctx_id", ""),
                    chunk_start=int(args.get("chunk_start", 0)),
                    chunk_count=int(args.get("chunk_count", 2)),
                )
            elif fn_name == "search_triggers":
                result = search_triggers(
                    index=index,
                    pattern=args.get("pattern", ""),
                    max_hits=int(args.get("max_hits", 20)),
                )
            else:
                result = {"error": f"unknown tool: {fn_name}"}

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    if not (final_text or "").strip():
        print(
            f"[WARN] 在 {max_turns} 轮内模型仍在调用工具或未返回正文，尝试无工具补充一轮以输出 JSON…"
        )
        messages.append(
            {
                "role": "user",
                "content": (
                    "请停止调用工具。直接输出最终 JSON：一个数组，元素为 EpistemicUnit（与 system 中 schema 一致），"
                    "即使只有一条也用 [...] 包裹。不要其它说明文字。"
                ),
            }
        )
        try:
            extra = client.chat.completions.create(
                model=cfg.model_name,
                messages=messages,
                max_tokens=16384,
                tool_choice="none",
            )
            final_text = _extract_text_content(extra.choices[0].message.content)
        except Exception as e:
            print(f"[WARN] 无工具补充轮失败（可忽略 tool_choice 不支持）: {e}")
            try:
                extra = client.chat.completions.create(
                    model=cfg.model_name,
                    messages=messages,
                    max_tokens=16384,
                )
                final_text = _extract_text_content(extra.choices[0].message.content)
            except Exception as e2:
                print(f"[WARN] 补充轮再次失败: {e2}")

    return _parse_units_from_final_text(final_text, paper_id=paper_id)


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Gemini 自动抽取 bioinformatics epistemic units")
    ap.add_argument("--input", type=Path, help="单文件模式：restore_ocr_sections 输出 JSON")
    ap.add_argument("--sys-prompt", required=True, type=Path, help="bioinformatics_sys.yaml")
    ap.add_argument("--config", required=True, type=Path, help="Gemini/OpenAI 兼容配置 YAML")
    ap.add_argument("--paper-id", default="", help="论文 ID（默认从输入文件名推断）")
    ap.add_argument("--output", type=Path, help="单文件模式：输出 units JSON")
    ap.add_argument("--batch-glob", default="", help="批处理模式：匹配 *_restored_sections.json 的 glob")
    ap.add_argument("--batch-root", type=Path, default=Path("."), help="批处理模式：glob 根目录")
    ap.add_argument("--batch-output-dir", type=Path, default=None, help="批处理模式：输出目录（默认与输入同目录）")
    ap.add_argument(
        "--batch-output-suffix",
        default="_epistemic_units.json",
        help="批处理模式：输出后缀，默认 _epistemic_units.json",
    )
    ap.add_argument(
        "--skip-existing",
        action="store_true",
        help="批处理模式：若输出文件已存在则跳过，避免重复调用 LLM",
    )
    return ap.parse_args()


def run_one_file(
    *,
    restored_path: Path,
    output_path: Path,
    cfg: Config,
    system_prompt: str,
    paper_id_override: str = "",
) -> dict[str, Any]:
    restored = json.loads(restored_path.read_text(encoding="utf-8"))
    paper_id = paper_id_override or restored_path.stem.replace("_restored_sections", "")
    index = build_index(restored)
    candidate_pool = pre_scan_candidates(restored)

    units = run_agent(
        cfg=cfg,
        system_prompt=system_prompt,
        index=index,
        paper_id=paper_id,
        candidate_pool=candidate_pool,
        max_turns=20,
    )

    payload = {
        "paper_id": paper_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "unit_count": len(units),
        "units": units,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] output: {output_path}")
    print(f"[INFO] units: {len(units)}")
    return payload


def main() -> None:
    args = parse_args()
    sys_yaml = load_yaml(args.sys_prompt)
    system_prompt = str(sys_yaml.get("content", "")).strip()
    if not system_prompt:
        raise ValueError("system prompt 为空，请检查 bioinformatics_sys.yaml")

    cfg = load_config(args.config)

    if args.batch_glob:
        files = sorted(args.batch_root.glob(args.batch_glob))
        if not files:
            raise ValueError(f"batch 模式未匹配到文件: root={args.batch_root}, glob={args.batch_glob}")
        print(f"[INFO] batch files: {len(files)}")
        skipped = 0
        done = 0
        for f in files:
            out_dir = args.batch_output_dir or f.parent
            base = f.name
            if base.endswith("_restored_sections.json"):
                out_name = base.replace("_restored_sections.json", args.batch_output_suffix)
            else:
                out_name = f"{f.stem}{args.batch_output_suffix}"
            out_path = out_dir / out_name
            if args.skip_existing and out_path.exists():
                skipped += 1
                print(f"[SKIP] exists: {out_path}")
                continue
            run_one_file(
                restored_path=f,
                output_path=out_path,
                cfg=cfg,
                system_prompt=system_prompt,
            )
            done += 1
        print(f"[INFO] batch done={done} skipped={skipped} total={len(files)}")
        return

    if not args.input or not args.output:
        raise ValueError("单文件模式需要同时提供 --input 与 --output；或使用 --batch-glob")

    run_one_file(
        restored_path=args.input,
        output_path=args.output,
        cfg=cfg,
        system_prompt=system_prompt,
        paper_id_override=args.paper_id,
    )


if __name__ == "__main__":
    main()
