from __future__ import annotations

import argparse
import json
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI

from step03_extract_epistemic_units_gemini import (
    Config,
    build_index,
    get_context,
    list_context,
    load_config,
    load_yaml,
    pre_scan_candidates,
    search_triggers,
    DIMENSIONS,
)

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
SKILL_PROMPT_PATH = _PROJECT_ROOT / "prompts" / "Skill_claude_reviewer.md"

TOOLS = [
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
            "description": "按上下文ID读取正文分块，供审查验证使用。",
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


def load_skill_prompt(path: Path | None = None) -> str:
    p = path or SKILL_PROMPT_PATH
    if not p.exists():
        raise FileNotFoundError(f"Skill prompt not found: {p}")
    return p.read_text(encoding="utf-8")


def _dispatch_tool(index: dict[str, Any], fn_name: str, args: dict[str, Any]) -> dict[str, Any]:
    if fn_name == "list_context":
        return list_context(index, args.get("section_filter"))
    if fn_name == "get_context":
        return get_context(
            index=index,
            ctx_id=args.get("ctx_id", ""),
            chunk_start=int(args.get("chunk_start", 0)),
            chunk_count=int(args.get("chunk_count", 2)),
        )
    if fn_name == "search_triggers":
        return search_triggers(
            index=index,
            pattern=args.get("pattern", ""),
            max_hits=int(args.get("max_hits", 20)),
        )
    return {"error": f"unknown tool: {fn_name}"}


def _call_with_retry(
    client: OpenAI,
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    *,
    max_tokens: int = 16384,
    max_retries: int = 6,
    base_delay: float = 10.0,
    max_delay: float = 120.0,
) -> Any:
    for attempt in range(max_retries):
        try:
            return client.chat.completions.create(
                model=model,
                messages=messages,
                tools=tools,
                max_tokens=max_tokens,
            )
        except Exception as e:
            err_str = str(e)
            is_retryable = "429" in err_str or "rate" in err_str.lower() or "throttl" in err_str.lower()
            if not is_retryable or attempt == max_retries - 1:
                raise
            delay = min(base_delay * (2 ** attempt) + random.uniform(0, 5), max_delay)
            print(f"  [retry {attempt + 1}/{max_retries}] 429 throttled, waiting {delay:.0f}s...")
            time.sleep(delay)
    raise RuntimeError("unreachable")


def run_review(
    cfg: Config,
    skill_prompt: str,
    index: dict[str, Any],
    paper_id: str,
    units_data: dict[str, Any],
    candidate_pool: dict[str, Any],
    sys_prompt: str = "",
    max_turns: int = 30,
) -> str:
    client_kwargs: dict[str, Any] = {"api_key": cfg.api_key}
    if cfg.api_base_url:
        client_kwargs["base_url"] = cfg.api_base_url
    client = OpenAI(**client_kwargs)

    inventory_preview = {
        "paper_id": paper_id,
        "inventory_count": len(index["inventory"]),
        "inventory": index["inventory"][:120],
    }

    dim_stats: dict[str, int] = {d: 0 for d in DIMENSIONS}
    for u in units_data.get("units", []):
        dim = u.get("properties", {}).get("dimension", "")
        if dim in dim_stats:
            dim_stats[dim] += 1

    user_parts = [
        f"paper_id: {paper_id}\n",
        f"维度统计: {json.dumps(dim_stats, ensure_ascii=False)}\n",
        f"论文结构索引预览：\n{json.dumps(inventory_preview, ensure_ascii=False)}\n",
        f"候选池（pre-scan 触发词匹配）：\n{json.dumps(candidate_pool, ensure_ascii=False)}\n",
        f"待审查的 EpistemicUnit JSON：\n{json.dumps(units_data, ensure_ascii=False)}\n",
    ]
    if sys_prompt:
        user_parts.insert(1, f"领域指南（bioinformatics system prompt）：\n{sys_prompt}\n")
    user_parts.append(
        "请严格执行 Phase 0 → Phase 1 → Phase 2 → Phase 3 的流程，"
        "每项判断必须先调用工具取证。最后输出完整审稿意见（含执行指令）。"
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": skill_prompt},
        {"role": "user", "content": "\n".join(user_parts)},
    ]

    final_text = ""
    for turn in range(max_turns):
        resp = _call_with_retry(
            client, cfg.model_name, messages, TOOLS, max_tokens=16384,
        )
        msg = resp.choices[0].message
        msg_dict = msg.model_dump()
        if msg_dict.get("tool_calls") and not msg_dict.get("content"):
            msg_dict.pop("content", None)
        messages.append(msg_dict)

        if not msg.tool_calls:
            final_text = msg.content or ""
            break

        tool_names = [tc.function.name for tc in msg.tool_calls]
        print(f"  [turn {turn + 1}] tools: {tool_names}")

        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _dispatch_tool(index, tc.function.name, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    return final_text


def _parse_review_sections(review_text: str) -> dict[str, Any]:
    """Parse the structured review text into categorized issues."""
    issues: list[dict[str, Any]] = []

    for m in re.finditer(
        r"\[([A-E]类)\]\s*(\S+)(.*?)(?=\n\[|### Part|\n---|\Z)",
        review_text,
        flags=re.DOTALL,
    ):
        issues.append({
            "criterion": m.group(1),
            "local_id": m.group(2).strip(),
            "detail": m.group(3).strip(),
        })

    pass_match = re.search(r"PASS:\s*(.+?)(?:\n|$)", review_text)
    pass_ids = []
    if pass_match:
        pass_ids = [x.strip() for x in pass_match.group(1).split(",") if x.strip()]

    gemini_instructions = ""
    instr_match = re.search(r"=== 执行指令.*?===\s*([\s\S]*)", review_text)
    if instr_match:
        gemini_instructions = instr_match.group(1).strip()

    return {
        "issues": issues,
        "pass_ids": pass_ids,
        "gemini_instructions": gemini_instructions,
    }


def validate_one(
    *,
    units_path: Path,
    restored_path: Path,
    report_path: Path,
    cfg: Config,
    skill_prompt: str,
    sys_prompt: str = "",
) -> None:
    units_data = json.loads(units_path.read_text(encoding="utf-8"))
    restored_data = json.loads(restored_path.read_text(encoding="utf-8"))
    paper_id = units_data.get("paper_id") or units_path.stem.replace("_epistemic_units", "")

    index = build_index(restored_data)
    candidate_pool = pre_scan_candidates(restored_data)

    print(f"[INFO] reviewing: {units_path.name} (paper_id={paper_id})")

    review_text = run_review(
        cfg=cfg,
        skill_prompt=skill_prompt,
        index=index,
        paper_id=paper_id,
        units_data=units_data,
        candidate_pool=candidate_pool,
        sys_prompt=sys_prompt,
    )

    parsed = _parse_review_sections(review_text)

    report = {
        "paper_id": paper_id,
        "review_version": "2.0",
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "reviewer_model": cfg.model_name,
        "unit_count": len(units_data.get("units", [])),
        "issue_count": len(parsed["issues"]),
        "pass_count": len(parsed["pass_ids"]),
        "issues": parsed["issues"],
        "pass_ids": parsed["pass_ids"],
        "gemini_instructions": parsed["gemini_instructions"],
        "review_text": review_text,
    }

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] report: {report_path}")
    print(f"[INFO] issues={len(parsed['issues'])} pass={len(parsed['pass_ids'])} review_len={len(review_text)}")


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Claude reviewer: tool-augmented peer review for Gemini epistemic extraction"
    )
    ap.add_argument("--config", required=True, type=Path, help="Claude config yaml (model_name, api_key, api_base_url)")
    ap.add_argument("--skill-prompt", type=Path, default=None, help="Skill prompt .md (default: prompts/Skill_claude_reviewer.md)")
    ap.add_argument("--sys-prompt", type=Path, default=None, help="bioinformatics_sys.yaml (optional domain context)")
    ap.add_argument("--units", type=Path, help="单文件模式：*_epistemic_units.json")
    ap.add_argument("--restored", type=Path, help="单文件模式：*_restored_sections.json")
    ap.add_argument("--report", type=Path, help="单文件模式：输出 review report json")
    ap.add_argument("--batch-root", type=Path, default=Path("."), help="批处理模式：根目录")
    ap.add_argument("--batch-glob", default="", help="批处理模式：匹配 *_epistemic_units.json 的 glob")
    ap.add_argument("--restored-suffix", default="_restored_sections.json", help="批处理模式：restored 文件后缀")
    ap.add_argument("--report-suffix", default="_review_claude.json", help="批处理模式：report 文件后缀")
    ap.add_argument("--batch-report-dir", type=Path, default=None, help="批处理模式：report 输出目录")
    ap.add_argument("--skip-existing", action="store_true", help="批处理模式：跳过已存在的 report")
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    skill_prompt = load_skill_prompt(args.skill_prompt)

    sys_prompt = ""
    if args.sys_prompt:
        sys_yaml = load_yaml(args.sys_prompt)
        sys_prompt = str(sys_yaml.get("content", "")).strip()

    if args.batch_glob:
        files = sorted(args.batch_root.glob(args.batch_glob))
        if not files:
            raise ValueError(f"batch 模式未匹配到文件: root={args.batch_root}, glob={args.batch_glob}")
        print(f"[INFO] batch files: {len(files)}")
        skipped = 0
        done = 0
        for units_path in files:
            restored_name = units_path.name.replace("_epistemic_units.json", args.restored_suffix)
            restored_path = units_path.parent / restored_name
            if not restored_path.exists():
                print(f"[WARN] skip (no restored): {units_path}")
                continue
            out_dir = args.batch_report_dir or units_path.parent
            report_name = units_path.name.replace("_epistemic_units.json", args.report_suffix)
            report_path = out_dir / report_name
            if args.skip_existing and report_path.exists():
                skipped += 1
                print(f"[SKIP] exists: {report_path}")
                continue
            validate_one(
                units_path=units_path,
                restored_path=restored_path,
                report_path=report_path,
                cfg=cfg,
                skill_prompt=skill_prompt,
                sys_prompt=sys_prompt,
            )
            done += 1
        print(f"[INFO] batch done={done} skipped={skipped} total={len(files)}")
        return

    if not args.units or not args.restored or not args.report:
        raise ValueError("单文件模式需要 --units --restored --report")
    validate_one(
        units_path=args.units,
        restored_path=args.restored,
        report_path=args.report,
        cfg=cfg,
        skill_prompt=skill_prompt,
        sys_prompt=sys_prompt,
    )


if __name__ == "__main__":
    main()
