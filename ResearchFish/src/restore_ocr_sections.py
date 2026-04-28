from __future__ import annotations

import argparse
import os
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

TARGET_SECTIONS = [
    "ABSTRACT",
    "INTRODUCTION",
    "EXPERIMENTS",
    "RESULTS",
    "DISCUSSION",
    "MATERIAL AND METHODS",
    "DATA AVAILABILITY",
    "ACKNOWLEDGEMENTS",
    "AUTHOR CONTRIBUTIONS",
]

NOISE_UPPERCASE = {"F", "812 FIGURES"}
SECTION_ALIASES = {
    "ABSTRACT": {"ABSTRACT", "SUMMARY"},
    "INTRODUCTION": {"INTRODUCTION", "BACKGROUND"},
    "RESULTS": {"RESULTS", "FINDINGS", "RESULTS AND DISCUSSION"},
    "DISCUSSION": {
        "DISCUSSION",
        "CONCLUSION",
        "CONCLUSIONS",
        "DISCUSSION AND CONCLUSION",
        "DISCUSSION AND CONCLUSIONS",
    },
    "MATERIAL AND METHODS": {
        "MATERIAL AND METHODS",
        "MATERIALS AND METHODS",
        "MATERIALS & METHODS",
        "METHODS",
        "METHODOLOGY",
        "EXPERIMENTAL PROCEDURES",
        "PATIENTS AND METHODS",
    },
    "ACKNOWLEDGEMENTS": {
        "ACKNOWLEDGEMENTS",
        "ACKNOWLEDGMENTS",
        "FUNDING",
    },
    "AUTHOR CONTRIBUTIONS": {
        "AUTHOR CONTRIBUTIONS",
        "AUTHOR CONTRIBUTION",
        "AUTHORS CONTRIBUTION",
        "AUTHORS CONTRIBUTIONS",
        "CONTRIBUTIONS",
        "CREDIT AUTHORSHIP CONTRIBUTION STATEMENT",
    },
    "DATA AVAILABILITY": {
        "DATA AVAILABILITY",
        "DATA AVAILABILITY STATEMENT",
        "DATA AND CODE AVAILABILITY",
        "CODE AVAILABILITY",
        "DATA ACCESSIBILITY",
        "AVAILABILITY OF DATA",
        "AVAILABILITY OF DATA AND MATERIALS",
        "DATA DEPOSITION",
        "ACCESSION NUMBERS",
        "ACCESSION CODES",
        "DATA ACCESS",
        "SUPPLEMENTARY DATA",
        "SUPPLEMENTARY INFORMATION",
        "SUPPORTING INFORMATION",
    },
}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def norm_heading(text: str) -> str:
    t = norm(text).upper()
    t = t.replace("&", " AND ")
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    # 去掉常见编号前缀：1 / 2.1 / III / IV 等
    t = re.sub(r"^(?:\d+(?:\s+\d+)*|[IVXLCM]+)\s+", "", t)
    return t


def is_text(item: dict[str, Any]) -> bool:
    return item.get("type") == "text"


def is_upper_heading_text(text: str) -> bool:
    t = norm(text)
    if not t or t in NOISE_UPPERCASE or len(t) > 60:
        return False
    letters = [c for c in t if c.isalpha()]
    if len(letters) < 4:
        return False
    ratio = sum(c.isupper() for c in letters) / len(letters)
    return ratio >= 0.9


def section_of(text: str) -> str | None:
    t = norm_heading(text)
    for sec in TARGET_SECTIONS:
        aliases = SECTION_ALIASES.get(sec, {sec})
        if t in aliases:
            return sec
    return None


def build_consensus_md() -> str:
    return """## 抽取共识（Markdown）

- **主章节识别公式**：`section_title = (type == "text") AND (norm_heading(text) 命中 TARGET_SECTIONS 或别名)`
- **章节边界公式**：`section_i = [start_i, start_{i+1})`（最后一章到文件末尾）
- **小节识别公式**：`subsection = (type == "text") AND (text_level == 1) AND (not 主章节标题)`
- **正文归并公式**：`body = (type == "text") AND (text_level not exists)`，按原始顺序拼接
- **噪声过滤**：忽略 `header / footer / aside_text / page_number` 以及 `F / 812 FIGURES` 等伪标题
"""


def extract(blocks: list[dict[str, Any]]) -> dict[str, Any]:
    starts: list[tuple[int, str]] = []
    for i, item in enumerate(blocks):
        if not is_text(item):
            continue
        sec = section_of(item.get("text", ""))
        if sec:
            starts.append((i, sec))

    if not starts:
        raise ValueError("未找到目标章节标题，请检查输入文件。")

    extracted_by_name: dict[str, dict[str, Any]] = {}
    for i, (start, sec_name) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(blocks)
        window = blocks[start + 1 : end]

        section_text: list[str] = []
        subsections: list[dict[str, Any]] = []
        current_subsection: dict[str, Any] | None = None
        pages: list[int] = []

        for item in window:
            if not is_text(item):
                continue
            p = item.get("page_idx")
            if isinstance(p, int):
                pages.append(p)

            text = norm(item.get("text", ""))
            if not text:
                continue

            if "text_level" in item and item.get("text_level") == 1:
                # text_level=1 可能是主标题或小标题，这里主标题已由边界切分规避。
                if section_of(text) is None and not is_upper_heading_text(text):
                    current_subsection = {
                        "title": text,
                        "content": "",
                        "page_idx_start": p,
                        "page_idx_end": p,
                    }
                    subsections.append(current_subsection)
                continue

            section_text.append(text)
            if current_subsection is not None:
                if current_subsection["content"]:
                    current_subsection["content"] += " " + text
                else:
                    current_subsection["content"] = text
                if isinstance(p, int):
                    current_subsection["page_idx_end"] = p

        extracted_by_name[sec_name] = {
            "section": sec_name,
            "page_idx_start": blocks[start].get("page_idx"),
            "page_idx_end": max(pages) if pages else blocks[start].get("page_idx"),
            "content": " ".join(section_text),
            "subsections": subsections,
        }

    sections = [extracted_by_name[s] for s in TARGET_SECTIONS if s in extracted_by_name]
    missing = [s for s in TARGET_SECTIONS if s not in extracted_by_name]
    return {
        "consensus_md": build_consensus_md(),
        "targets": TARGET_SECTIONS,
        "found_count": len(sections),
        "missing_sections": missing,
        "sections": sections,
    }


def infer_output_path(input_path: Path) -> Path:
    name = input_path.name
    if name.endswith("_content_list_v2.json"):
        out_name = name[: -len("_content_list_v2.json")] + "_restored_sections.json"
    elif name.endswith("_content_list.json"):
        out_name = name[: -len("_content_list.json")] + "_restored_sections.json"
    else:
        out_name = f"{input_path.stem}_restored_sections.json"
    return input_path.with_name(out_name)


def _join_inline_content(items: Any) -> str:
    if not isinstance(items, list):
        return ""
    parts: list[str] = []
    for item in items:
        if isinstance(item, dict):
            value = item.get("content")
            if isinstance(value, str):
                parts.append(value)
    return "".join(parts)


def normalize_blocks(raw: Any) -> list[dict[str, Any]]:
    """
    兼容两类输入：
    1) v1: list[dict]，元素含 type/text/page_idx/text_level
    2) v2: list[list[dict]]，按页分组，块内 type 为 title/paragraph 等
    """
    if not isinstance(raw, list):
        raise ValueError("输入文件不是列表结构，无法按块抽取。")
    if not raw:
        return []

    if isinstance(raw[0], dict):
        return raw

    normalized: list[dict[str, Any]] = []
    for page_idx, page in enumerate(raw):
        if not isinstance(page, list):
            continue
        for item in page:
            if not isinstance(item, dict):
                continue
            item_type = item.get("type")
            content = item.get("content")
            text = ""
            text_level: int | None = None

            if item_type == "title" and isinstance(content, dict):
                text = _join_inline_content(content.get("title_content"))
                level = content.get("level")
                if isinstance(level, int):
                    text_level = level
            elif item_type == "paragraph" and isinstance(content, dict):
                text = _join_inline_content(content.get("paragraph_content"))
            elif item_type == "text":
                if isinstance(item.get("text"), str):
                    text = item["text"]
                elif isinstance(content, str):
                    text = content

            text = norm(text)
            if not text:
                continue

            block: dict[str, Any] = {
                "type": "text",
                "text": text,
                "page_idx": page_idx,
            }
            if text_level is not None:
                block["text_level"] = text_level
            normalized.append(block)

    return normalized


def discover_inputs(input_dir: Path) -> list[Path]:
    """优先使用 *_content_list_v2.json；若缺失则回退 *_content_list.json。"""
    candidates = sorted(input_dir.rglob("*_content_list*.json"))
    chosen: dict[tuple[Path, str], Path] = {}
    for path in candidates:
        name = path.name
        key_name: str | None = None
        priority = 0
        if name.endswith("_content_list_v2.json"):
            key_name = name[: -len("_content_list_v2.json")]
            priority = 2
        elif name.endswith("_content_list.json"):
            key_name = name[: -len("_content_list.json")]
            priority = 1
        if key_name is None:
            continue
        key = (path.parent, key_name)
        prev = chosen.get(key)
        if prev is None:
            chosen[key] = path
            continue
        prev_name = prev.name
        prev_priority = 2 if prev_name.endswith("_content_list_v2.json") else 1
        if priority > prev_priority:
            chosen[key] = path
    return sorted(chosen.values())


def restore_file(input_path: Path, output_path: Path) -> tuple[bool, str]:
    try:
        with input_path.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        blocks = normalize_blocks(raw)
        if not blocks:
            return False, "输入文件内容为空或无法归一化为文本块。"

        restored = extract(blocks)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(restored, f, ensure_ascii=False, indent=2)
        return True, (
            f"找到章节: {restored['found_count']}, 缺失: {restored['missing_sections']}"
        )
    except Exception as e:
        return False, str(e)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="从 OCR content_list.json 自动还原目标章节")
    parser.add_argument("--input", type=Path, help="输入 OCR JSON 路径（单文件模式）")
    parser.add_argument("--output", type=Path, help="输出还原结果 JSON 路径（单文件模式）")
    parser.add_argument(
        "--input-dir",
        type=Path,
        help="批处理根目录（会递归查找 *_content_list*.json）",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=max(1, min(32, (os.cpu_count() or 1) * 2)),
        help="批处理线程数（默认: min(32, CPU*2)）",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="批处理时覆盖已存在的输出文件",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    single_mode = args.input is not None or args.output is not None
    batch_mode = args.input_dir is not None
    if single_mode and batch_mode:
        raise ValueError("不能同时使用单文件模式和批处理模式。")
    if not single_mode and not batch_mode:
        raise ValueError("请使用 --input/--output 或 --input-dir。")

    if single_mode:
        if args.input is None or args.output is None:
            raise ValueError("单文件模式下必须同时提供 --input 和 --output。")
        ok, msg = restore_file(args.input, args.output)
        if not ok:
            raise ValueError(msg)
        print(f"[OK] 已输出: {args.output}")
        print(f"[INFO] {msg}")
        return

    assert args.input_dir is not None
    inputs = discover_inputs(args.input_dir)
    if not inputs:
        raise ValueError(f"在目录中未找到 *_content_list*.json: {args.input_dir}")

    pending: list[tuple[Path, Path]] = []
    skipped = 0
    for in_path in inputs:
        out_path = infer_output_path(in_path)
        if out_path.exists() and not args.overwrite:
            skipped += 1
            continue
        pending.append((in_path, out_path))

    if not pending:
        print(f"[INFO] 共发现 {len(inputs)} 个输入，全部已存在输出（skipped={skipped}）。")
        return

    workers = max(1, args.workers)
    print(
        f"[INFO] 批处理开始: total={len(inputs)}, pending={len(pending)}, "
        f"skipped={skipped}, workers={workers}"
    )
    ok_count = 0
    fail_count = 0
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(restore_file, in_path, out_path): (in_path, out_path)
            for in_path, out_path in pending
        }
        for idx, future in enumerate(as_completed(futures), start=1):
            in_path, out_path = futures[future]
            ok, msg = future.result()
            if ok:
                ok_count += 1
                print(f"[OK][{idx}/{len(pending)}] {in_path} -> {out_path}")
            else:
                fail_count += 1
                print(f"[FAIL][{idx}/{len(pending)}] {in_path}: {msg}")

    print(
        f"[DONE] success={ok_count}, fail={fail_count}, "
        f"skipped={skipped}, total_inputs={len(inputs)}"
    )


if __name__ == "__main__":
    main()
