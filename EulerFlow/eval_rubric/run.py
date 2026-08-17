#!/usr/bin/env python3
"""EulerBench 逐-rubric 评测 CLI。

典型用法（从 repo 根运行，需用带 litellm 的解释器，如 researchrubrics 所用的系统 python）：

    # 1) 先估成本，不打 API
    python -m EulerFlow.eval_rubric.run --subjects physics \
        --models claude47 qwen deepseek --judges claude gemini gpt deepseek --dry-run

    # 2) 小批真跑（结果累积进 eval_rubric/results/）
    python -m EulerFlow.eval_rubric.run --subjects physics \
        --models claude47 qwen deepseek --judges claude gemini gpt deepseek --limit-tasks 5

    # 3) 续跑 / 加模型 / 加题目：同一命令再跑，已完成的自动跳过

    # 4) 稳定性分析（纯本地、零 API）：
    python researchrubrics/scripts/stability_pipeline.py \
        --input EulerFlow/eval_rubric/results/physics --output <out>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from pathlib import Path

from . import billing
from . import config
from . import index as idx
from . import judge as jdg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("eval_rubric")
for noisy in ("LiteLLM", "httpx", "openai"):
    logging.getLogger(noisy).setLevel(logging.ERROR)

# 粗估常数（中英混排报告）：1 token ≈ 2 字符；单次输出约 200 token。仅供量级参考。
CHARS_PER_TOKEN = 2.0
EST_OUTPUT_TOKENS = 200

# 分级判定（0/0.5/1 部分分）实验：只对这些维度启用三档评分，其余维度仍二值 pass/fail。
GRADED_DIMS = {"EC", "SI"}


def _ensure_litellm_available() -> bool:
    """Fail early with an actionable message when the active Python lacks litellm."""
    try:
        import litellm  # noqa: F401
    except ModuleNotFoundError:
        log.error("当前 Python 没有安装 litellm：%s", sys.executable)
        log.error("本项目已知可用的是系统 Python 3.10，可用下面命令重跑：")
        log.error("  py -3.10 -m EulerFlow.eval_rubric.run <原参数>")
        log.error("或显式使用：")
        log.error(r"  C:\Users\LENOVO\AppData\Local\Programs\Python\Python310\python.exe -m EulerFlow.eval_rubric.run <原参数>")
        return False
    return True


def _result_dir(subject: str, base: Path) -> Path:
    return base / subject


def _rebuild_verdicts(subject: str, result_base: Path) -> int:
    """从全量 cache 重建该 subject 的扁平 verdicts.jsonl。

    cache/ 是单元粒度的真数据源；本文件只是便于 grep 的汇总。必须从全量 cache
    重建而非只写本次结果，否则部分跑（如只补一个 judge）会把历史汇总覆盖掉。
    """
    rdir = _result_dir(subject, result_base)
    out = rdir / "verdicts.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with out.open("w", encoding="utf-8") as f:
        for fp in sorted((rdir / "cache").glob("*/*/*.json")):
            try:
                rec = json.loads(fp.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
    return n


_BAR_WIDTH = 30


class _Progress:
    """单行刷新进度条（tty 用 \\r 原地刷新；重定向到文件时每 5% 打一行）。"""

    def __init__(self, total: int) -> None:
        self.total = total
        self.done = self.ok = self.fail = self.cache = self.fresh = 0
        self.start = time.monotonic()
        self._last_draw = 0.0
        self._last_pct = -1
        self.tty = sys.stdout.isatty()

    def update(self, rec: dict, was_fresh: bool) -> None:
        self.done += 1
        if was_fresh:
            self.fresh += 1
        else:
            self.cache += 1
        if rec.get("success"):
            self.ok += 1
        else:
            self.fail += 1
        now = time.monotonic()
        if self.tty:
            if now - self._last_draw >= 0.15 or self.done == self.total:
                self._draw(now, newline=False)
                self._last_draw = now
        else:
            pct = int(self.done * 100 / self.total) if self.total else 100
            if (pct != self._last_pct and pct % 5 == 0) or self.done == self.total:
                self._draw(now, newline=True)
                self._last_pct = pct

    def _draw(self, now: float, newline: bool) -> None:
        frac = self.done / self.total if self.total else 1.0
        filled = int(_BAR_WIDTH * frac)
        bar = "#" * filled + "-" * (_BAR_WIDTH - filled)
        elapsed = now - self.start
        rate = self.done / elapsed if elapsed > 0 else 0.0
        eta = (self.total - self.done) / rate if rate > 0 else 0.0
        line = (f"[{bar}] {self.done}/{self.total} {frac * 100:3.0f}%  "
                f"ok={self.ok} fail={self.fail} cache={self.cache}  "
                f"{rate:4.1f}/s eta={eta:4.0f}s")
        sys.stdout.write((line + "\n") if newline else ("\r" + line))
        sys.stdout.flush()

    def close(self) -> None:
        if self.tty:
            sys.stdout.write("\n")
            sys.stdout.flush()


def _build_jobs(units, judges, repeats):
    """逐条路径（legacy）：展开 (judge, unit, rubric_item, idx, rep)。"""
    rubric_cache: dict[Path, list] = {}
    report_cache: dict[Path, str] = {}
    jobs = []
    for unit in units:
        if unit.rubric_path not in rubric_cache:
            rubric_cache[unit.rubric_path] = jdg.load_rubrics(unit.rubric_path)
        if unit.report_path not in report_cache:
            report_cache[unit.report_path] = unit.report_path.read_text(encoding="utf-8")
        items = rubric_cache[unit.rubric_path]
        for judge in judges:
            for rep in range(repeats):
                for i, item in enumerate(items):
                    jobs.append((judge, unit, item, i, rep))
    return jobs, report_cache


def _dim_of(item) -> str:
    return str(item.get("dimension_code") or item.get("dimension") or "?")


def _build_dim_jobs(units, judges, repeats):
    """按维度路径（默认）：展开 (judge, unit, dimension, [(idx,item)...], rep)。

    把同一报告的 rubric 按 dimension_code 聚组，每组一次 API 调用（报告只发一次）。
    保留原始 idx（cache 文件名 {idx:03d}_{rid}.json）以与逐条路径产物完全对齐。
    """
    rubric_cache: dict[Path, list] = {}
    report_cache: dict[Path, str] = {}
    jobs = []
    for unit in units:
        if unit.rubric_path not in rubric_cache:
            rubric_cache[unit.rubric_path] = jdg.load_rubrics(unit.rubric_path)
        if unit.report_path not in report_cache:
            report_cache[unit.report_path] = unit.report_path.read_text(encoding="utf-8")
        items = rubric_cache[unit.rubric_path]
        groups: dict[str, list[tuple[int, dict]]] = {}
        for i, item in enumerate(items):
            groups.setdefault(_dim_of(item), []).append((i, item))
        for judge in judges:
            for rep in range(repeats):
                for dim, idx_items in groups.items():
                    jobs.append((judge, unit, dim, idx_items, rep))
    return jobs, report_cache


def _dry_run_dim(
    jobs,
    report_cache,
    result_base,
    *,
    judge_policy=None,
    graded_dims=frozenset(),
    strip_wrapper_metadata: bool = False,
):
    include_aux = jdg.aux_included_for_policy(judge_policy)
    per_judge_calls: dict[str, list[int]] = {}   # judge -> [待跑调用, 总调用]
    remaining_chars = 0
    remaining_rubrics = total_rubrics = 0
    for judge, unit, dim, idx_items, rep in jobs:
        per_judge_calls.setdefault(judge, [0, 0])[1] += 1
        total_rubrics += len(idx_items)
        rdir = _result_dir(unit.subject, result_base)
        all_hit = True
        for idx, item in idx_items:
            rid = str(item.get("id", idx))
            path = jdg.cache_path(rdir, judge, unit.model, unit.query_id, idx, rid, rep)
            system_text = jdg.system_for_policy(judge_policy, graded=dim in graded_dims)
            if jdg.load_cached(path, item, judge_policy=judge_policy, system_text=system_text) is None:
                all_hit = False
        if all_hit:
            continue
        per_judge_calls[judge][0] += 1
        remaining_rubrics += len(idx_items)
        items_only = [it for _i, it in idx_items]
        prompt = (jdg.build_dim_prompt_graded if dim in graded_dims else jdg.build_dim_prompt)(
            items_only, report_cache[unit.report_path], dim, include_aux=include_aux,
            strip_wrapper_metadata=strip_wrapper_metadata,
        )
        remaining_chars += len(system_text) + len(prompt)

    total_calls = sum(c[1] for c in per_judge_calls.values())
    remaining_calls = sum(c[0] for c in per_judge_calls.values())
    in_tok = int(remaining_chars / CHARS_PER_TOKEN)
    out_tok = remaining_rubrics * EST_OUTPUT_TOKENS

    print("\n" + "=" * 64)
    print("DRY RUN — 按维度批判定计划")
    print("=" * 64)
    print(f"总 API 调用（judge×报告×维度×rep）: {total_calls}    覆盖 rubric 判定: {total_rubrics}")
    print(f"  待跑调用(本次真实成本): {remaining_calls}    其中 rubric: {remaining_rubrics}")
    print("\n按 judge 拆分（待跑调用 / 总调用）：")
    for j in sorted(per_judge_calls):
        print(f"  {config.JUDGE_LABEL.get(j, j):<18} {per_judge_calls[j][0]:>6} / {per_judge_calls[j][1]}")
    print(f"\n估算 token（仅待跑部分，量级参考，CHARS_PER_TOKEN={CHARS_PER_TOKEN}）：")
    print(f"  输入 ≈ {in_tok:,} tok   输出 ≈ {out_tok:,} tok   合计 ≈ {in_tok + out_tok:,} tok")
    print("  注：报告每维度只发一次 → 相比逐条，输入 token 大幅下降；$ 成本按各 judge 调用数自行折算。")
    print("=" * 64 + "\n")


def _dry_run(jobs, report_cache, result_base, *, judge_policy=None, strip_wrapper_metadata: bool = False):
    include_aux = jdg.aux_included_for_policy(judge_policy)
    per_judge_total: dict[str, int] = {}
    per_judge_remaining: dict[str, int] = {}
    remaining_chars = 0
    done = 0
    for judge, unit, item, i, rep in jobs:
        per_judge_total[judge] = per_judge_total.get(judge, 0) + 1
        rid = str(item.get("id", i))
        path = jdg.cache_path(
            _result_dir(unit.subject, result_base), judge, unit.model, unit.query_id, i, rid, rep
        )
        system_text = jdg.system_for_policy(judge_policy)
        if jdg.load_cached(path, item, judge_policy=judge_policy, system_text=system_text) is not None:
            done += 1
            continue
        per_judge_remaining[judge] = per_judge_remaining.get(judge, 0) + 1
        prompt = jdg.build_prompt(
            item, report_cache[unit.report_path], include_aux=include_aux,
            strip_wrapper_metadata=strip_wrapper_metadata,
        )
        remaining_chars += len(system_text) + len(prompt)

    total = len(jobs)
    remaining = total - done
    in_tok = int(remaining_chars / CHARS_PER_TOKEN)
    out_tok = remaining * EST_OUTPUT_TOKENS

    print("\n" + "=" * 64)
    print("DRY RUN — 逐-rubric 评测计划")
    print("=" * 64)
    print(f"总 API 调用单元（judge×报告×rubric×rep）: {total}")
    print(f"  已完成(缓存命中): {done}")
    print(f"  待跑(本次真实成本): {remaining}")
    print("\n按 judge 拆分（待跑 / 总计）—— 各 judge 单价差异大，分开看：")
    for j in sorted(per_judge_total):
        print(f"  {config.JUDGE_LABEL.get(j, j):<18} {per_judge_remaining.get(j, 0):>6} / {per_judge_total[j]}")
    print(f"\n估算 token（仅待跑部分，量级参考，CHARS_PER_TOKEN={CHARS_PER_TOKEN}）：")
    print(f"  输入 ≈ {in_tok:,} tok   输出 ≈ {out_tok:,} tok   合计 ≈ {in_tok + out_tok:,} tok")
    print("  注：中转端点定价不透明且各 judge 差异极大，$ 成本请按各 judge 调用数自行折算。")
    print("=" * 64 + "\n")


async def _real_run(jobs, report_cache, result_base, base_url, api_key, concurrency, timeout,
                    slice_desc, judge_policy=None, strip_wrapper_metadata: bool = False,
                    stream_judge: bool = False):
    import litellm  # 抑制 litellm 在内部异常/重试时打印的 "Provider List: ..." debug banner
    litellm.suppress_debug_info = True

    # 开跑前先对账：捕获上次硬杀（kill -9 等绕过 finally）遗留、未记账的真实调用。
    recovered = billing.reconcile(result_base)
    if recovered:
        log.warning("对账：恢复上次中断未记账 %d 调用 / $%.4f（账本真源=cache）",
                    recovered["calls"], recovered["run_cost"])

    sem = asyncio.Semaphore(concurrency)
    coros = []
    for judge, unit, item, i, rep in jobs:
        unit_meta = {
            "subject": unit.subject, "model": unit.model,
            "query_id": unit.query_id, "judge": judge, "rep": rep,
        }
        coros.append(
            jdg.evaluate_one_rubric(
                judge=judge, unit_meta=unit_meta,
                report_text=report_cache[unit.report_path],
                item=item, idx=i, rep=rep, sem=sem,
                result_dir=_result_dir(unit.subject, result_base),
                base_url=base_url, api_key=api_key, timeout=timeout,
                stream_judge=stream_judge,
                judge_policy=judge_policy,
                strip_wrapper_metadata=strip_wrapper_metadata,
            )
        )
    log.info("提交 %d 个评测单元（concurrency=%d, stream_judge=%s）",
             len(coros), concurrency, stream_judge)
    prog = _Progress(len(coros))
    pairs = []
    try:
        for fut in asyncio.as_completed(coros):
            rec, was_fresh = await fut
            prog.update(rec, was_fresh)
            pairs.append((rec, was_fresh))
        prog.close()
        results = [rec for rec, _ in pairs]
        fresh = [rec for rec, was_fresh in pairs if was_fresh]

        ok = sum(1 for r in results if r.get("success"))
        fail = len(results) - ok
        cached_hits = len(results) - len(fresh)
        # 从全量 cache 重建扁平 jsonl（cache/ 才是给 stability_pipeline 的真源；
        # 必须全量重建，否则部分跑会覆盖历史汇总）
        for subject in sorted({u.subject for _, u, _, _, _ in jobs}):
            total = _rebuild_verdicts(subject, result_base)
            log.info("subject=%s 重建 verdicts.jsonl（全量 cache）：%d 条", subject, total)
        log.info("完成：成功 %d / 失败 %d / 缓存复用 %d（本次只对 %d 个新执行计费）",
                 ok, fail, cached_hits, len(fresh))

        # ── 动态计费：真实用量 × config/llm 价格，累计记账 ──
        prices = billing.load_prices()
        missing = [j for j in slice_desc["judges"] if j not in prices]
        if missing:
            log.warning("以下 judge 在 config/llm 找不到价格，成本按 0 计：%s", missing)
        run_summary = billing.summarize_run(fresh, prices)
        cumulative = billing.append_ledger(slice_desc, run_summary)
        print(billing.render_run_report(slice_desc, run_summary, cumulative))
    finally:
        # 中断保护：正常跑完 append 已写 → 对账缺口=0 空操作；若 Ctrl+C 跳过了 append，
        # 则从 cache 真源补记本次已完成的真实调用，账本永不丢。
        safety = billing.reconcile(result_base)
        if safety:
            log.warning("对账(中断保护)：补记 %d 调用 / $%.4f 进账本（真源=cache）",
                        safety["calls"], safety["run_cost"])


async def _real_run_dim(jobs, report_cache, result_base, base_url, api_key, concurrency, timeout,
                        slice_desc, graded_dims=frozenset(), judge_policy=None,
                        strip_wrapper_metadata: bool = False,
                        stream_judge: bool = False):
    """按维度批判定真跑：每个 job 一次 API 调用、返回该维度逐条记录列表，拍平后统一记账。

    graded_dims 内的维度走三档分级评分(score 0/0.5/1)，其余维度仍二值 pass/fail。
    """
    import litellm
    litellm.suppress_debug_info = True

    recovered = billing.reconcile(result_base)
    if recovered:
        log.warning("对账：恢复上次中断未记账 %d 调用 / $%.4f（账本真源=cache）",
                    recovered["calls"], recovered["run_cost"])

    sem = asyncio.Semaphore(concurrency)
    coros = []
    for judge, unit, dim, idx_items, rep in jobs:
        unit_meta = {
            "subject": unit.subject, "model": unit.model,
            "query_id": unit.query_id, "judge": judge, "rep": rep,
        }
        coros.append(
            jdg.evaluate_one_dimension(
                judge=judge, unit_meta=unit_meta,
                report_text=report_cache[unit.report_path],
                items=idx_items, dimension=dim, rep=rep, sem=sem,
                result_dir=_result_dir(unit.subject, result_base),
                base_url=base_url, api_key=api_key, timeout=timeout,
                stream_judge=stream_judge,
                graded=dim in graded_dims,
                judge_policy=judge_policy,
                strip_wrapper_metadata=strip_wrapper_metadata,
            )
        )
    total_rubrics = sum(len(idx_items) for _j, _u, _d, idx_items, _r in jobs)
    log.info("提交 %d 个维度调用 / %d 条 rubric（concurrency=%d, stream_judge=%s）",
             len(coros), total_rubrics, concurrency, stream_judge)
    prog = _Progress(total_rubrics)
    pairs = []
    try:
        for fut in asyncio.as_completed(coros):
            recs = await fut  # list[(rec, was_fresh)]
            for rec, was_fresh in recs:
                prog.update(rec, was_fresh)
                pairs.append((rec, was_fresh))
        prog.close()
        results = [rec for rec, _ in pairs]
        fresh = [rec for rec, was_fresh in pairs if was_fresh]

        ok = sum(1 for r in results if r.get("success"))
        fail = len(results) - ok
        cached_hits = len(results) - len(fresh)
        for subject in sorted({u.subject for _, u, _, _, _ in jobs}):
            total = _rebuild_verdicts(subject, result_base)
            log.info("subject=%s 重建 verdicts.jsonl（全量 cache）：%d 条", subject, total)
        log.info("完成：成功 %d / 失败 %d / 缓存复用 %d（本次只对 %d 个新写入计费）",
                 ok, fail, cached_hits, len(fresh))

        prices = billing.load_prices()
        missing = [j for j in slice_desc["judges"] if j not in prices]
        if missing:
            log.warning("以下 judge 在 config/llm 找不到价格，成本按 0 计：%s", missing)
        run_summary = billing.summarize_run(fresh, prices)
        cumulative = billing.append_ledger(slice_desc, run_summary)
        print(billing.render_run_report(slice_desc, run_summary, cumulative))
    finally:
        safety = billing.reconcile(result_base)
        if safety:
            log.warning("对账(中断保护)：补记 %d 调用 / $%.4f 进账本（真源=cache）",
                        safety["calls"], safety["run_cost"])


def main() -> None:
    p = argparse.ArgumentParser(description="EulerBench 逐-rubric pass/fail 评测（断点续跑 + 稳定性筛查）")
    p.add_argument("--subjects", nargs="+", choices=config.SUBJECTS, default=list(config.SUBJECTS))
    p.add_argument("--models", nargs="+", default=None, help="报告模型目录名，如 claude47 qwen deepseek；默认全部")
    p.add_argument("--judges", nargs="+", choices=list(config.JUDGE_MODELS),
                   default=["gemini", "deepseek"], help="默认 gemini deepseek（两个便宜 judge）")
    p.add_argument("--batch", default="latest",
                   help="'latest'、'latest-search' 或具体 batch_<ts> 目录名。"
                        "'latest-search' 会跳过 batch_sandbox_report_judge* shim batch。")
    p.add_argument("--repeats", type=int, default=1,
                   help="同一(judge,报告,rubric)重复次数；默认1。>1 用于自一致性，但跨-judge 稳定性分析假设=1")
    p.add_argument("--limit-tasks", type=int, default=None, help="每学科只取前 N 题（小批探针）")
    p.add_argument("--min-report-bytes", type=int, default=config.DEFAULT_MIN_REPORT_BYTES)
    p.add_argument("--skip-degraded", action="store_true", help="丢弃 < min-report-bytes 的退化报告")
    p.add_argument("--search-only", action="store_true",
                   help="剔除 sandbox 计算题（text.json state=='sandbox'），发现阶段就排除。"
                        "配 --limit-tasks 时直接采样 N 个真 search 题，不在 sandbox 上浪费判定。")
    p.add_argument("--strip-report-wrapper", action="store_true",
                   help="在发送给 judge 前移除报告开头的管线/包装元信息（如 # qid、问题、状态、模型）。"
                        "默认关闭，以保持历史 cache/result 口径；建议配独立 --result-base 使用。")
    p.add_argument("--concurrency", "-c", type=int, default=20)
    p.add_argument("--timeout", "-t", type=int, default=900)
    p.add_argument("--stream-judge", action=argparse.BooleanOptionalAction, default=True,
                   help="judge API 调用使用 stream=True，并收齐 chunk 后重组响应。"
                        "默认开启——pb 网关非流式长响应易裸 500，流式是各网关通用的安全超集；"
                        "如需关闭用 --no-stream-judge。")
    p.add_argument("--reports-root", type=Path, default=config.REPORTS_ROOT,
                   help="报告产物根目录；默认 EulerFlow/logs/eulerbench_search_8models。"
                        "用于评测独立收集树，如 EulerFlow/logs/eulerbench_search_dsAgent。")
    p.add_argument("--result-base", type=Path, default=config.RESULT_ROOT)
    p.add_argument("--env-file", type=Path, default=config.DEFAULT_ENV_FILE)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--legacy-per-rubric", action="store_true",
                   help="走旧的逐条判定路径（每条 rubric 一次调用）；默认按维度批判定降本")
    p.add_argument("--graded-ecsi", action="store_true",
                   help=f"实验：对 {sorted(GRADED_DIMS)} 维度用三档分级评分(0/0.5/1)，其余维度仍二值。"
                        "建议配独立 --result-base 隔离（如 results_graded_ecsi），勿与二值树混比。")
    p.add_argument("--strict-binary", action="store_true",
                   help="实验 v6：strict binary evidence-audit SYSTEM。仍输出二值 pass/fail；"
                        "positive 必须所有必要 facet 明确满足才 pass，negative 触发即 fail。"
                        "建议配独立 --result-base（如 runs/ablation/strict）。")
    p.add_argument("--no-aux-fields", action="store_true",
                   help="消融：strict binary 的去辅助字段变体（policy=v6_strict_binary_noaux）。"
                        "criterion block 不再喂 scoring_note(裁定提示)/failure_mode(失败模式)，"
                        "SYSTEM 同步裁剪，judge 仅依据 criterion 正文判定。隐含 strict-binary 语义；"
                        "system_hash/judge_policy 与 strict 不同 → cache 自动隔离，但仍建议独立 "
                        "--result-base（如 runs/ablation/noaux）。")
    p.add_argument("--hard-noaux", action="store_true",
                   help="实验：very hard evidence-relation audit judge prompt，且不喂 "
                        "scoring_note/failure_mode（policy=v6_hard_binary_noaux）。"
                        "要求 report 显式完成 criterion 的关系/边界/反事实/归因；相关关键词或泛泛建议不给分。"
                        "建议配独立 --result-base（如 runs/ablation/noaux）。")
    p.add_argument("--hard-text-noaux", action="store_true",
                   help="实验：very hard rubric-text audit judge prompt，且不喂 "
                        "scoring_note/failure_mode（policy=v6_hard_text_binary_noaux）。"
                        "只执行 criterion 文本本身，不给维度下定义；若 polarity 与文字方向冲突，以 "
                        "criterion 的自然语言要求/禁止为准。建议配独立 --result-base。")
    p.add_argument("--hard-span-noaux", action="store_true",
                   help="实验：extreme rubric-text span audit judge prompt，且不喂 "
                        "scoring_note/failure_mode（policy=v6_hard_span_binary_noaux）。"
                        "在 hard-text 基础上要求逐条件对应 report span；partial is fail；"
                        "RC/编造类不能只靠引用编号或谨慎语气过关。建议配独立 --result-base。")
    p.add_argument("--reconcile", action="store_true",
                   help="仅对账：从 cache 真源补记中断/未记账的真实调用到账本，然后退出")
    args = p.parse_args()
    config.REPORTS_ROOT = args.reports_root

    if args.reconcile:
        rec = billing.reconcile(args.result_base)
        if rec:
            print(f"对账完成：补记 {rec['calls']} 调用 / ${rec['run_cost']:.4f}")
            for j, b in rec["per_judge"].items():
                print(f"  {j:<10} +{b['calls']} 调用  +${b['cost']:.4f}")
        else:
            print("账本与 cache 一致，无需对账。")
        print(f"账本累计: ${billing.cumulative_cost():.4f}")
        return

    units, stats = idx.build_units(
        subjects=args.subjects, models=args.models, batch=args.batch,
        min_bytes=args.min_report_bytes, skip_degraded=args.skip_degraded,
        limit_tasks=args.limit_tasks, search_only=args.search_only,
    )
    log.info("发现器：报告 %d（退化 %d）| 无rubric %d | 跳过sandbox %d | 跳过退化 %d | 跳过limit %d | 待评单元 %d",
             stats["reports_found"], stats["degraded"], stats["no_rubric"],
             stats["skipped_sandbox"], stats["skipped_degraded"], stats["skipped_limit"], stats["units"])
    if not units:
        log.error("没有可评测单元，检查 --subjects/--models/--batch。")
        return

    if (
        args.strict_binary
        or args.no_aux_fields
        or args.hard_noaux
        or args.hard_text_noaux
        or args.hard_span_noaux
    ) and args.graded_ecsi:
        log.error("strict binary（含 --no-aux-fields）是二值口径，不能与 --graded-ecsi 同时使用。")
        return

    batch_mode = not args.legacy_per_rubric
    # hard-noaux / no-aux-fields 是 strict-binary 的消融变体（隐含 strict 语义），优先级最高。
    if args.hard_span_noaux:
        judge_policy = jdg.POLICY_V6_HARD_SPAN_BINARY_NOAUX
    elif args.hard_text_noaux:
        judge_policy = jdg.POLICY_V6_HARD_TEXT_BINARY_NOAUX
    elif args.hard_noaux:
        judge_policy = jdg.POLICY_V6_HARD_BINARY_NOAUX
    elif args.no_aux_fields:
        judge_policy = jdg.POLICY_V6_STRICT_BINARY_NOAUX
    elif args.strict_binary:
        judge_policy = jdg.POLICY_V6_STRICT_BINARY
    else:
        judge_policy = None
    if batch_mode:
        jobs, report_cache = _build_dim_jobs(units, args.judges, args.repeats)
    else:
        jobs, report_cache = _build_jobs(units, args.judges, args.repeats)

    if args.dry_run:
        graded_dims = GRADED_DIMS if (batch_mode and args.graded_ecsi) else frozenset()
        if batch_mode:
            _dry_run_dim(jobs, report_cache, args.result_base,
                         judge_policy=judge_policy, graded_dims=graded_dims,
                         strip_wrapper_metadata=args.strip_report_wrapper)
        else:
            _dry_run(
                jobs, report_cache, args.result_base, judge_policy=judge_policy,
                strip_wrapper_metadata=args.strip_report_wrapper,
            )
        return

    if not _ensure_litellm_available():
        return

    base_url, api_key = config.load_env(args.env_file)
    if not base_url or not api_key:
        log.error("缺少 LLM_BASE_URL/LLM_API_KEY 或 OPENAI_BASE_URL/OPENAI_API_KEY（检查 %s）", args.env_file)
        return
    graded_dims = GRADED_DIMS if (batch_mode and args.graded_ecsi) else frozenset()
    if args.graded_ecsi and not batch_mode:
        log.warning("--graded-ecsi 仅在按维度批模式下生效；--legacy-per-rubric 下忽略。")
    slice_desc = {
        "subjects": args.subjects, "models": args.models or "all", "judges": args.judges,
        "batch": args.batch, "limit_tasks": args.limit_tasks, "repeats": args.repeats,
        "mode": "per-dimension" if batch_mode else "legacy-per-rubric",
        "graded_dims": sorted(graded_dims),
        "judge_policy": judge_policy or "legacy",
        "strip_report_wrapper": args.strip_report_wrapper,
        "stream_judge": args.stream_judge,
        "reports_root": str(args.reports_root),
    }
    if batch_mode:
        asyncio.run(_real_run_dim(jobs, report_cache, args.result_base, base_url, api_key,
                                  args.concurrency, args.timeout, slice_desc, graded_dims,
                                  judge_policy, args.strip_report_wrapper,
                                  args.stream_judge))
    else:
        asyncio.run(_real_run(jobs, report_cache, args.result_base, base_url, api_key,
                              args.concurrency, args.timeout, slice_desc, judge_policy,
                              args.strip_report_wrapper, args.stream_judge))


if __name__ == "__main__":
    main()
