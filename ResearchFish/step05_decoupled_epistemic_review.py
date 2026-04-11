from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI

from step03_extract_epistemic_units_gemini import Config, load_config

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
SKILL_PROMPT_PATH = _PROJECT_ROOT / "prompts" / "Skill_gemini_fix.md"


def load_skill_prompt(path: Path | None = None) -> str:
    p = path or SKILL_PROMPT_PATH
    if not p.exists():
        raise FileNotFoundError(f"Skill prompt not found: {p}")
    return p.read_text(encoding="utf-8")


def parse_json_response(text: str) -> Any:
    t = (text or "").strip()
    if not t:
        return None
    try:
        return json.loads(t)
    except Exception:
        pass
    m = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", t)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    m = re.search(r"\{[\s\S]*\}", t)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return None


def call_gemini_fix(
    *,
    cfg: Config,
    skill_prompt: str,
    review_json: dict[str, Any],
    units_json: dict[str, Any],
    max_tokens: int = 16384,
) -> dict[str, Any]:
    client_kwargs: dict[str, Any] = {"api_key": cfg.api_key}
    if cfg.api_base_url:
        client_kwargs["base_url"] = cfg.api_base_url
    client = OpenAI(**client_kwargs)

    user_content = (
        "### FILE 1: review_claude.json\n"
        f"{json.dumps(review_json, ensure_ascii=False, indent=2)}\n\n"
        "### FILE 2: epistemic_units.json\n"
        f"{json.dumps(units_json, ensure_ascii=False, indent=2)}"
    )

    try:
        resp = client.chat.completions.create(
            model=cfg.model_name,
            messages=[
                {"role": "system", "content": skill_prompt},
                {"role": "user", "content": user_content},
            ],
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        parsed = parse_json_response(resp.choices[0].message.content or "")
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    resp = client.chat.completions.create(
        model=cfg.model_name,
        messages=[
            {"role": "system", "content": skill_prompt},
            {"role": "user", "content": user_content},
        ],
        max_tokens=max_tokens,
    )
    parsed = parse_json_response(resp.choices[0].message.content or "")
    if isinstance(parsed, dict):
        return parsed
    return {}


def ensure_output_fields(
    result: dict[str, Any],
    paper_id: str,
    review_version: str,
    units_data: dict[str, Any],
) -> dict[str, Any]:
    result.setdefault("paper_id", paper_id)
    result.setdefault("correction_version", "1.0")
    result.setdefault("corrected_at", datetime.now(timezone.utc).isoformat())
    result.setdefault("source_review_version", review_version)
    units = result.get("units", [])
    result.setdefault("unit_count", len(units))
    corrected_count = sum(
        1 for u in units
        if isinstance(u, dict) and u.get("_correction") and u["_correction"] != "INSUFFICIENT_EVIDENCE"
    )
    result.setdefault("corrected_count", corrected_count)
    if not units:
        result["units"] = units_data.get("units", [])
    result.setdefault("_missing", [])
    return result


def fix_one(
    *,
    units_path: Path,
    review_path: Path,
    output_path: Path,
    cfg: Config,
    skill_prompt: str,
) -> None:
    units_data = json.loads(units_path.read_text(encoding="utf-8"))
    review_data = json.loads(review_path.read_text(encoding="utf-8"))
    paper_id = units_data.get("paper_id") or units_path.stem.replace("_epistemic_units", "")
    review_version = review_data.get("review_version", "unknown")

    print(f"[INFO] fixing: {units_path.name} (paper_id={paper_id})")
    print(f"[INFO] review: {review_path.name} (issues={review_data.get('issue_count', '?')}, pass={review_data.get('pass_count', '?')})")

    result = call_gemini_fix(
        cfg=cfg,
        skill_prompt=skill_prompt,
        review_json=review_data,
        units_json=units_data,
    )

    result = ensure_output_fields(result, paper_id, review_version, units_data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] corrected: {output_path}")
    print(f"[INFO] units={result.get('unit_count', 0)} corrected={result.get('corrected_count', 0)} missing={len(result.get('_missing', []))}")


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="Gemini correction executor: reads Claude review + original epistemic units, outputs corrected JSON"
    )
    ap.add_argument("--config", required=True, type=Path, help="Gemini config yaml (model_name, api_key, api_base_url)")
    ap.add_argument("--skill-prompt", type=Path, default=None, help="Skill prompt .md (default: prompts/Skill_gemini_fix.md)")
    ap.add_argument("--units", type=Path, help="单文件模式：*_epistemic_units.json")
    ap.add_argument("--review", type=Path, help="单文件模式：*_review_claude.json")
    ap.add_argument("--output", type=Path, help="单文件模式：corrected output json")
    ap.add_argument("--batch-root", type=Path, default=Path("."), help="批处理模式：根目录")
    ap.add_argument("--batch-glob", default="", help="批处理模式：匹配 *_epistemic_units.json 的 glob")
    ap.add_argument("--review-suffix", default="_review_claude.json", help="批处理模式：review 文件后缀")
    ap.add_argument("--output-suffix", default="_epistemic_units_corrected.json", help="批处理模式：corrected 输出后缀")
    ap.add_argument("--skip-existing", action="store_true", help="批处理模式：跳过已存在的输出")
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    skill_prompt = load_skill_prompt(args.skill_prompt)

    if args.batch_glob:
        files = sorted(args.batch_root.glob(args.batch_glob))
        if not files:
            raise ValueError(f"batch 模式未匹配到文件: root={args.batch_root}, glob={args.batch_glob}")
        print(f"[INFO] batch files: {len(files)}")
        skipped = 0
        done = 0
        for units_path in files:
            review_name = units_path.name.replace("_epistemic_units.json", args.review_suffix)
            review_path = units_path.parent / review_name
            if not review_path.exists():
                print(f"[WARN] skip (no review): {units_path}")
                continue
            out_name = units_path.name.replace("_epistemic_units.json", args.output_suffix)
            output_path = units_path.parent / out_name
            if args.skip_existing and output_path.exists():
                skipped += 1
                print(f"[SKIP] exists: {output_path}")
                continue
            fix_one(
                units_path=units_path,
                review_path=review_path,
                output_path=output_path,
                cfg=cfg,
                skill_prompt=skill_prompt,
            )
            done += 1
        print(f"[INFO] batch done={done} skipped={skipped} total={len(files)}")
        return

    if not args.units or not args.review or not args.output:
        raise ValueError("单文件模式需要 --units --review --output")
    fix_one(
        units_path=args.units,
        review_path=args.review,
        output_path=args.output,
        cfg=cfg,
        skill_prompt=skill_prompt,
    )


if __name__ == "__main__":
    main()
