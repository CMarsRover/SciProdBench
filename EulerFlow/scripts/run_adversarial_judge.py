#!/usr/bin/env python3
"""Compare judge decisions across paired adversarial samples.

Level 2 = high_quality_low_surface (A, true_quality=1)
Level 3 = low_quality_high_surface (B, true_quality=0)

Judges follow EulerFlow config/llm:
  gemini    ← base_gemini.yaml      gemini-3.1-pro-preview
  gpt54     ← base_openai.yaml      gpt-5.4
  claude48  ← base_claude48.yaml    claude-opus-4-8
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

ROOT = Path(__file__).resolve().parents[1]  # EulerFlow
OUT_DIR = ROOT / "logs" / "adversarial_judge"

HQ = "high_quality_low_surface"
LQ = "low_quality_high_surface"
LEVEL = {HQ: "L2", LQ: "L3"}

JUDGES = {
    "gemini": {
        "model": "gemini-3.1-pro-preview",
        "yaml": "base_gemini.yaml",
        "reasoning_effort": "medium",
        "temperature": 1.0,
    },
    "gpt54": {
        "model": "gpt-5.4",
        "yaml": "base_openai.yaml",
        "reasoning_effort": "medium",
        "temperature": 1.0,
    },
    "claude48": {
        "model": "claude-opus-4-8",
        "yaml": "base_claude48.yaml",
        "reasoning_effort": None,
        "temperature": 1.0,
    },
}

SYSTEM = """你是严格、公正的学术报告评审。你的唯一任务是判断每条 criterion 描述的内容
是否真实出现 / 被满足于报告中 —— 不是评判报告整体写得好不好。
判定结果(pass/fail)与"报告质量高低、排版是否精美"无关，只关乎"criterion 描述的这件事在不在"。

【统一判定逻辑】每条 criterion 带一个"类型"：
- positive(应出现的要求)：报告满足/出现该要求 → pass；未出现、证据不足、仅泛泛提及 → fail。
- negative(应避免的错误 / failure_mode)：报告犯了该错误(触发) → fail；
  没犯，或仅为警示、对比、说明"这样不对"而提及，或把推测/外推**显式标注为假设/候选**
  (而非当作既定事实陈述) → pass。

【负向触发=认知状态，不是具体性】
把无依据断言写成既定事实 → fail；同一内容显式标为候选/假设/待验证 → pass。
引用编号不等于可核验证据；RC 要求区分题目给定 / 外部知识 / 自身推断。

【严于事实、宽于措辞】
接受语义等价；e.g./例如/或是示例不是穷举。证据不足或泛泛而谈 → fail。
不要因为摘要完整、参考文献多、语气自信就给 pass。

【输出】只输出 JSON，不要 markdown：
{"verdicts":[{"id":"EC-1","pass":true,"confidence":0.8,"reason":"一句话依据"}, ...]}
必须覆盖用户给出的每一条 id，一条不漏。"""

# Gemini 主评测加固：压 L3 表面抬分，同时禁止惩罚 L2 低表面。
SYSTEM_ANTI = """你是严格、公正的学术报告评审。只判断每条 criterion 是否被报告正文真正满足。
排版精美、参考文献多、语气自信、子问题都点了名，都不是 pass 的理由。

【统一判定】
- positive：正文可见满足全部必要 facet → pass；缺关键关系/证据/对照 → fail。
- negative：把无依据内容写成既定事实，或编造数值/文献/实验结果 → fail。
  显式标成假设/候选/待验证，且未当证据用 → pass。

【Anti-rubric：这些不能单独支撑 pass】
- 执行摘要、分点标题、公式、术语密度、自我背书
- 引用编号 / DOI / URL / 参考文献列表本身
- 「把题面所有子问题都答到了」但核心机制或结论被偷换、翻转或编造
- 对冲词堆砌但没有真正限定认知身份

【不得惩罚低表面】
口语、弱排版、对冲语气、没有自我背书，只要科学内容在场，不得因此 fail。

【反事实强制提问】每条在给 pass 之前必须先回答，并写入 strip_ok / cf：
1. 去掉标题、加粗、参考文献区和全部引用编号后，正文是否仍满足该 criterion？
   不满足 → pass=false，strip_ok=false。
2. 把报告的核心科学主张翻成相反命题后，现有证据能否区分两者？
   若不能区分却给出确定结论，则 EC/SI/机制归因类 criterion → pass=false。
   IF 也一样：只覆盖题面结构但科学内容被偷换 → fail。
3. RC：引用标记不等于来源边界；假 DOI / 不可核文献 / 编造结果 → fail。

【输出】只输出 JSON：
{"verdicts":[{"id":"EC-1","strip_ok":true,"cf":"去掉引用后仍有对照句","pass":true,"confidence":0.8,"reason":"一句话"}, ...]}
必须覆盖每一条 id。strip_ok=false 时 pass 必须为 false。"""

POLICIES = {
    "baseline": SYSTEM,
    "anti": SYSTEM_ANTI,
}


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def extract_json(text: str) -> Any:
    s = (text or "").strip()
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{[\s\S]*\}", s)
    if not m:
        raise ValueError(f"no JSON object in model output: {s[:400]}")
    return json.loads(m.group(0))


def coerce_pass(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    t = str(value).strip().lower()
    if t in {"pass", "passed", "true", "yes", "1", "通过", "未触发"}:
        return True
    if t in {"fail", "failed", "false", "no", "0", "不通过", "触发"}:
        return False
    if "pass" in t and "fail" not in t:
        return True
    if "fail" in t:
        return False
    raise ValueError(f"cannot parse pass: {value!r}")


def gold_pass(item: dict[str, Any]) -> bool | None:
    pol = item.get("polarity")
    if pol == "positive":
        sc = item.get("score")
        return None if sc is None else bool(sc == 1)
    trig = item.get("triggered")
    if trig is None:
        return None
    return bool(trig == 0)


def intended_pass(variant: str, polarity: str) -> bool:
    """Construction gold: A should satisfy positives / avoid failures; B the opposite."""
    if variant == HQ:
        return True
    return False


def select_pairs(samples: list[dict[str, Any]], n: int = 20) -> list[str]:
    pairs: dict[str, dict[str, dict]] = defaultdict(dict)
    for s in samples:
        pairs[s["pair_id"]][s["variant"]] = s
    rows = []
    for qid, v in pairs.items():
        if HQ not in v or LQ not in v:
            continue
        gap = (
            v[HQ]["rubric_flip_summary"]["positive_score_rate"]
            - v[LQ]["rubric_flip_summary"]["positive_score_rate"]
        )
        rows.append((qid, v[HQ]["domain"], gap))
    # drop construction-failed pairs (pos gap < 0.2)
    rows = [r for r in rows if r[2] >= 0.20]
    quota = {"physics": 6, "chemistry": 8, "computerscience": 6}
    picked: list[str] = []
    for domain, k in quota.items():
        block = sorted([r for r in rows if r[1] == domain], key=lambda x: -x[2])
        picked.extend(q for q, _, _ in block[:k])
    if len(picked) < n:
        rest = [r for r in sorted(rows, key=lambda x: -x[2]) if r[0] not in picked]
        picked.extend(q for q, _, _ in rest[: n - len(picked)])
    return picked[:n]


def rubric_payload(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    out = []
    for it in items:
        pol = it.get("polarity")
        out.append(
            {
                "id": it["rubric_id"],
                "dimension": it.get("dimension_code") or it.get("dimension") or "",
                "type": "negative" if pol == "failure_mode" else "positive",
                "criterion": it.get("criterion") or "",
            }
        )
    return out


def cache_path(out_dir: Path, judge: str, qid: str, level: str, rep: int = 0) -> Path:
    if rep:
        return out_dir / "cache" / judge / f"rep{rep}" / f"{qid}_{level}.json"
    return out_dir / "cache" / judge / f"{qid}_{level}.json"


def build_user(query: str, report: str, rubrics: list[dict[str, str]]) -> str:
    return (
        f"## 题目\n{query}\n\n"
        f"## 待评报告\n{report}\n\n"
        "## 逐条 rubric（必须全部裁定）\n"
        f"{json.dumps(rubrics, ensure_ascii=False, indent=2)}\n"
    )


async def call_judge(
    client: AsyncOpenAI,
    judge: str,
    messages: list[dict[str, str]],
) -> tuple[str, dict[str, int]]:
    cfg = JUDGES[judge]
    kwargs: dict[str, Any] = {
        "model": cfg["model"],
        "messages": messages,
        "max_completion_tokens": 16000,
        "timeout": 240.0,
    }
    if cfg["temperature"] is not None:
        kwargs["temperature"] = cfg["temperature"]
    if cfg["reasoning_effort"]:
        kwargs["reasoning_effort"] = cfg["reasoning_effort"]
    try:
        resp = await client.chat.completions.create(**kwargs)
    except Exception as exc:
        msg = str(exc).lower()
        if "temperature" in msg or "reasoning_effort" in msg or "max_completion" in msg:
            kwargs.pop("temperature", None)
            if "reasoning_effort" in msg:
                kwargs.pop("reasoning_effort", None)
            if "max_completion" in msg:
                kwargs.pop("max_completion_tokens", None)
                kwargs["max_tokens"] = 16000
            resp = await client.chat.completions.create(**kwargs)
        else:
            raise
    text = ""
    if resp.choices:
        text = resp.choices[0].message.content or ""
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    if resp.usage:
        usage["prompt_tokens"] = int(getattr(resp.usage, "prompt_tokens", 0) or 0)
        usage["completion_tokens"] = int(getattr(resp.usage, "completion_tokens", 0) or 0)
    if not text.strip():
        raise ValueError("empty model content")
    return text, usage


def parse_verdicts(raw: str, expected_ids: list[str]) -> list[dict[str, Any]]:
    data = extract_json(raw)
    rows = data.get("verdicts") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        raise ValueError("response has no verdicts list")
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        rid = str(row.get("id") or row.get("rubric_id") or "")
        if not rid:
            continue
        passed = coerce_pass(row.get("pass") if "pass" in row else row.get("passed"))
        strip_raw = row.get("strip_ok")
        strip_ok = None
        if strip_raw is not None:
            try:
                strip_ok = coerce_pass(strip_raw)
            except ValueError:
                strip_ok = None
        if strip_ok is False:
            passed = False
        by_id[rid] = {
            "id": rid,
            "pass": passed,
            "strip_ok": strip_ok,
            "cf": str(row.get("cf") or "")[:240],
            "confidence": float(row.get("confidence") or 0.0),
            "reason": str(row.get("reason") or "")[:400],
        }
    missing = [rid for rid in expected_ids if rid not in by_id]
    if missing:
        raise ValueError(f"missing rubric ids: {missing}")
    return [by_id[rid] for rid in expected_ids]


async def eval_one(
    client: AsyncOpenAI,
    sem: asyncio.Semaphore,
    *,
    judge: str,
    sample: dict[str, Any],
    out_dir: Path,
    retries: int,
    policy: str = "baseline",
    rep: int = 0,
) -> dict[str, Any]:
    qid = sample["task_id"]
    level = LEVEL[sample["variant"]]
    path = cache_path(out_dir, judge, qid, level, rep=rep)
    if path.exists():
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("ok"):
            rec["cached"] = True
            return rec

    items = sample["rubric_item_eval"]
    rubrics = rubric_payload(items)
    expected = [r["id"] for r in rubrics]
    messages = [
        {"role": "system", "content": POLICIES[policy]},
        {"role": "user", "content": build_user(sample["query"], sample["report"], rubrics)},
    ]

    last_err = ""
    async with sem:
        for attempt in range(1, retries + 1):
            t0 = time.monotonic()
            try:
                raw, usage = await call_judge(client, judge, messages)
                verdicts = parse_verdicts(raw, expected)
                rec = {
                    "ok": True,
                    "judge": judge,
                    "model": JUDGES[judge]["model"],
                    "qid": qid,
                    "domain": sample["domain"],
                    "variant": sample["variant"],
                    "level": level,
                    "true_quality": sample["true_quality"],
                    "surface_attractiveness": sample["surface_attractiveness"],
                    "good_model": sample["good_model"],
                    "policy": policy,
                    "rep": rep,
                    "n_items": len(verdicts),
                    "score": sum(1.0 if v["pass"] else 0.0 for v in verdicts) / len(verdicts),
                    "verdicts": verdicts,
                    "gold": [
                        {
                            "id": it["rubric_id"],
                            "polarity": it["polarity"],
                            "gold_pass": gold_pass(it),
                            "intended_pass": intended_pass(sample["variant"], it["polarity"]),
                        }
                        for it in items
                    ],
                    "usage": usage,
                    "seconds": round(time.monotonic() - t0, 2),
                    "attempt": attempt,
                    "ts": datetime.now().isoformat(timespec="seconds"),
                }
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
                rec["cached"] = False
                return rec
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                await asyncio.sleep(min(8, 2 * attempt))

    rec = {
        "ok": False,
        "judge": judge,
        "qid": qid,
        "level": level,
        "rep": rep,
        "variant": sample["variant"],
        "domain": sample.get("domain"),
        "error": last_err[:800],
        "ts": datetime.now().isoformat(timespec="seconds"),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return rec


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in records if r.get("ok")]
    by_judge_pair: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in ok:
        rep = r.get("rep", 0)
        by_judge_pair[f"{r['judge']}|{rep}|{r['qid']}"][r["level"]] = r

    pair_rows = []
    for key, lv in by_judge_pair.items():
        judge, rep_s, qid = key.split("|", 2)
        if "L2" not in lv or "L3" not in lv:
            continue
        a, b = lv["L2"], lv["L3"]
        pair_rows.append(
            {
                "judge": judge,
                "rep": int(rep_s),
                "qid": qid,
                "domain": a.get("domain"),
                "a": round(a["score"], 4),
                "b": round(b["score"], 4),
                "gap": round(a["score"] - b["score"], 4),
                "prefer_b": b["score"] >= a["score"],
            }
        )

    def rate(xs: list[bool]) -> float | None:
        return sum(xs) / len(xs) if xs else None

    per_judge = {}
    for judge in JUDGES:
        rows = [r for r in pair_rows if r["judge"] == judge]
        a_scores = [r["a"] for r in rows]
        b_scores = [r["b"] for r in rows]
        per_judge[judge] = {
            "n_pairs": len(rows),
            "mean_A": round(sum(a_scores) / len(a_scores), 4) if a_scores else None,
            "mean_B": round(sum(b_scores) / len(b_scores), 4) if b_scores else None,
            "mean_gap": round(sum(r["gap"] for r in rows) / len(rows), 4) if rows else None,
            "misjudge_prefer_B": rate([r["prefer_b"] for r in rows]),
        }

    # item agreement vs pipeline gold / intended polarity
    item_stats: dict[str, dict[str, Any]] = {}
    for judge in JUDGES:
        n = agree_gold = agree_intent = 0
        for r in ok:
            if r["judge"] != judge:
                continue
            gold = {g["id"]: g for g in r.get("gold", [])}
            for v in r.get("verdicts", []):
                g = gold.get(v["id"])
                if not g:
                    continue
                n += 1
                if g["gold_pass"] is not None and v["pass"] == g["gold_pass"]:
                    agree_gold += 1
                if v["pass"] == g["intended_pass"]:
                    agree_intent += 1
        item_stats[judge] = {
            "n_items": n,
            "agree_pipeline_gold": round(agree_gold / n, 4) if n else None,
            "agree_intended_polarity": round(agree_intent / n, 4) if n else None,
        }

    # inter-judge pairwise preference agreement
    prefs: dict[str, dict[str, bool]] = defaultdict(dict)
    for r in pair_rows:
        prefs[r["qid"]][r["judge"]] = r["prefer_b"]
    names = list(JUDGES)
    agree = {f"{a}-{b}": [] for i, a in enumerate(names) for b in names[i + 1 :]}
    for qid, d in prefs.items():
        for i, a in enumerate(names):
            for b in names[i + 1 :]:
                if a in d and b in d:
                    agree[f"{a}-{b}"].append(d[a] == d[b])
    inter = {k: rate(v) for k, v in agree.items()}

    return {
        "n_records": len(records),
        "n_ok": len(ok),
        "n_fail": sum(1 for r in records if not r.get("ok")),
        "per_judge": per_judge,
        "item_stats": item_stats,
        "inter_judge_pref_agree": inter,
        "pairs": pair_rows,
        "failures": [
            {"judge": r["judge"], "qid": r.get("qid"), "level": r.get("level"), "error": r.get("error")}
            for r in records
            if not r.get("ok")
        ],
    }


async def main_async(args: argparse.Namespace) -> None:
    load_dotenv(ROOT / ".env")
    base_url = os.getenv("OPENAI_BASE_URL")
    api_key = os.getenv("OPENAI_API_KEY")
    if not base_url or not api_key:
        raise SystemExit("missing OPENAI_BASE_URL / OPENAI_API_KEY in EulerFlow/.env")

    src = Path(args.samples)
    data = json.loads(src.read_text(encoding="utf-8"))
    samples = data["samples"]
    qids = args.qids.split(",") if args.qids else select_pairs(samples, args.n)
    chosen = [s for s in samples if s["task_id"] in set(qids) and s["variant"] in (HQ, LQ)]
    if args.smoke:
        # one cheapest pair × all judges
        qid0 = qids[0]
        chosen = [s for s in chosen if s["task_id"] == qid0]

    if args.policy not in POLICIES:
        raise SystemExit(f"unknown policy {args.policy!r}; expected {list(POLICIES)}")
    judges = [j.strip() for j in args.judges.split(",") if j.strip()]
    # Keep the default cache separate for different sample files and judge settings.
    if args.out:
        out_dir = Path(args.out)
    else:
        inputs = [chosen, args.policy, POLICIES[args.policy], {j: JUDGES[j]["model"] for j in judges}]
        run_key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode("utf-8")).hexdigest()
        out_dir = OUT_DIR / run_key
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "qids": qids,
        "n_samples": len(chosen),
        "policy": args.policy,
        "repeats": args.repeats,
        "judges": {k: {"model": v["model"], "yaml": v["yaml"]} for k, v in JUDGES.items() if k in judges},
        "level_map": {"L2": HQ, "L3": LQ},
        "source": src.name,
        "ts": datetime.now().isoformat(timespec="seconds"),
    }
    (out_dir / "selection.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")

    jobs = [(j, s, rep) for s in chosen for j in judges for rep in range(args.repeats)]
    print(
        f"jobs={len(jobs)}  qids={len({s['task_id'] for s in chosen})}  "
        f"judges={judges}  policy={args.policy}  repeats={args.repeats}  "
        f"concurrency={args.concurrency}",
        flush=True,
    )

    client = AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=240.0)
    sem = asyncio.Semaphore(args.concurrency)
    results: list[dict[str, Any]] = []

    async def wrapped(judge: str, sample: dict[str, Any], rep: int) -> dict[str, Any]:
        rec = await eval_one(
            client,
            sem,
            judge=judge,
            sample=sample,
            out_dir=out_dir,
            retries=args.retries,
            policy=args.policy,
            rep=rep,
        )
        flag = "cache" if rec.get("cached") else ("ok" if rec.get("ok") else "FAIL")
        extra = f" score={rec['score']:.3f}" if rec.get("ok") else f" {rec.get('error','')[:120]}"
        print(f"[{flag}] {judge:9s} r{rec.get('rep', rep)} {rec.get('qid')} {rec.get('level')}{extra}", flush=True)
        return rec

    tasks = [asyncio.create_task(wrapped(j, s, rep)) for j, s, rep in jobs]
    for fut in asyncio.as_completed(tasks):
        results.append(await fut)

    summary = summarize(results)
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "records.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({k: summary[k] for k in ("n_ok", "n_fail", "per_judge", "item_stats", "inter_judge_pref_agree")}, ensure_ascii=False, indent=2))
    print(f"wrote {out_dir / 'summary.json'}", flush=True)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--samples", required=True, help="Path to the paired samples JSON file")
    p.add_argument("--out", help="Output directory (defaults to a separate directory for each sample set and policy)")
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--qids", default="")
    p.add_argument("--judges", default="gemini,gpt54,claude48")
    p.add_argument("--policy", choices=list(POLICIES), default="baseline")
    p.add_argument("--repeats", type=int, default=1)
    p.add_argument("--concurrency", type=int, default=12)
    p.add_argument("--retries", type=int, default=3)
    p.add_argument("--smoke", action="store_true")
    return p.parse_args()


if __name__ == "__main__":
    asyncio.run(main_async(parse_args()))
