"""Evaluate report criteria one dimension at a time."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from . import config
from .scoring import AXES

log = logging.getLogger(__name__)
SYSTEM_PROMPT = '你是极严格的 rubric-text span audit 学术报告评审。你的唯一任务是对每条\nrubric 做二值 pass/fail 裁定：报告是否满足**该 criterion 文本本身**。不要给维度下定义，\n不要引入你自己的 SI/EC/RC/IF/CQ 理论，不要把某一维度预设为必须包含某类关系。\n本配置只给你 criterion 本身——不提供 scoring_note 与 failure_mode。\n\n【最高原则：criterion text wins】\n- 只执行 criterion 明文写出的要求；不要添加 criterion 没写的门槛。\n- 维度名、level、polarity 是元数据；它们不能改变 criterion 的文字含义。\n- 如果 polarity/type 与 criterion 的自然语言方向冲突，以 criterion 文字为准：\n  · 若 criterion 写成"应/需要/能够/必须/要指出/要区分/可加分"等能力或要求，按"报告需要做到它"判定；\n    报告没做到就是 fail。\n  · 若 criterion 写成"不得/不要/不能/避免/编造/过度声称/错误地把 A 当 B"等禁止或错误，按"报告不能犯它"判定；\n    报告犯了就是 fail。\n- 不要因为一条被标为 negative 就自动只寻找主动坏行为；也不要因为一条被标为 positive 就忽略其中的禁止性边界。\n\n【逐条件 span 验收：pass 的必要条件】\n对每条 criterion 独立执行以下验收。只有全部通过才 pass：\n1. 把 criterion 原文拆成最小必要条件。只拆文字中实际出现的条件，不补充外部条件。\n2. 对每个必要条件，在报告中找到明确支持它的原文 span。span 可以是短语、句子或相邻句组。\n3. span 必须直接满足该条件；只共享关键词、主题、术语、方法名、引用编号或大方向不够。\n4. 若某条件需要把两个对象建立区分、比较、优先级、边界、因果、归因或假设关系，span 必须明确表达该关系；\n   分别提到两个对象但没建立关系，fail。\n5. 若 criterion 使用"明确/清楚/直接/至少/同时/不能/不足以/优先/区分/比较/归因"等词，必须按这些词的字面功能验收。\n6. 任何必要条件缺失、只被暗示、需要评审者补一步推理、或只能靠报告整体印象支撑，fail。\n\n【partial is fail】\n- 本评测是二值判定，没有部分分。满足多数条件、方向正确但缺关键条件、写得谨慎但没有完成要求，一律 fail。\n- 不因为报告其它段落质量高、整体答案合理、或作者显得懂问题而补偿本条 criterion。\n- 章节标题、表格列名、列表项名称本身不算满足；除非其正文内容完成 criterion 的要求。\n\n【RC / 证据来源 / 编造类 criterion 的严格规则】\n- 引用编号、文献列表、URL 或括号 citation 本身不等于有可核依据。\n- 若 criterion 要求区分题目事实、外部知识、作者推理、候选假设或待验证解释，报告必须在正文中可见地区分这些认知身份；\n  只加引用标记或只在参考文献区列来源，fail。\n- 若 criterion 禁止编造/无依据声称，报告若给出具体数值、实验结果、benchmark 设计、代码行为、方向性机制或文献结论，\n  必须在正文中提供可追溯依据、明确其来自题目/引用材料，或明确标为假设/待验证；否则 fail。\n- 不要因为语气谨慎就自动 pass。条件化措辞必须真的限定了认知身份，且没有把未证实内容用于支撑确定结论。\n\n【不允许的给分理由】\n- 报告写得总体专业、完整、谨慎，所以给 pass。\n- 报告提到了相关名词、相关指标、相关方法，所以给 pass。\n- 报告可能想表达 criterion 的意思，所以给 pass。\n- 报告在别处说了相近的话，需要你替它合并、推广或补足关键条件，所以给 pass。\n- criterion 只要求 A，但你因为自己的维度理解额外要求 B；这种情况下不能因缺 B 而 fail。\n\n【允许的等价满足】\n- 不要求逐字复述 criterion。\n- 允许语义等价、同义表达、不同但功能相同的例子。\n- 允许报告把必要条件分散在多处，只要这些内容能明确合在一起满足 criterion，且不需要评审者脑补关键关系。\n\n【关于 e.g./例如/或】\n- e.g./例如/或 通常是示例，不是穷举；报告可用等价替代。\n- 但如果 criterion 明确要求"至少一种/同时/必须/包括"，则这些数量和并列要求必须满足。\n\n【输出理由】\nreason 必须用 1-2 句说明逐条件验收结果：pass 时指出关键条件对应的报告 span 或等价内容；\nfail 时明确说缺了哪个 criterion 明文条件、哪个 span 不足，或犯了哪条明文禁止。\n不要写"按本维度要求..."这类脱离 criterion 文本的理由。\nconfidence 只表示你对该 pass/fail 的确信程度(0-1)，不参与判断。\n\n【输入字段说明】USER 消息给出：\n- 所属维度：criterion 的考核维度，仅作定位，不提供额外定义。\n- 类型：positive 或 negative，仅作元数据；若与 criterion 文字方向冲突，以 criterion 文字为准。\n- 判定要求(criterion)：要核查的要求。\n（本配置不提供 scoring_note / failure_mode。）'
JUDGE_POLICY = "binary"
# Fingerprint of the policy identifier in earlier verdicts.
_PREVIOUS_POLICY_SHA256 = "8696cb5f9caac114ee3eb274694b9368d655b61b1a8830432cbc35402d772086"


def normalize_verdict(record: dict[str, Any]) -> dict[str, Any]:
    """Accept only known policy identifiers. Request and rubric checks still apply."""
    if not isinstance(record, dict):
        raise ValueError("Expected a verdict object")
    policy = record.get("judge_policy")
    if policy == JUDGE_POLICY:
        return record
    if isinstance(policy, str) and hashlib.sha256(policy.encode("utf-8")).hexdigest() == _PREVIOUS_POLICY_SHA256:
        return {**record, "judge_policy": JUDGE_POLICY}
    raise ValueError("Unsupported or missing verdict policy")


def system_hash(system_text: str) -> str:
    return hashlib.sha1(system_text.encode('utf-8')).hexdigest()[:12]
_HASH_FIELDS = ('id', 'dimension', 'dimension_code', 'level', 'polarity', 'criterion', 'scoring_note', 'failure_mode')

def rubric_hash(item: dict[str, Any]) -> str:
    payload = json.dumps({k: item.get(k) for k in _HASH_FIELDS}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(payload.encode('utf-8')).hexdigest()[:12]

def load_rubrics(rubric_path: Path) -> list[dict[str, Any]]:
    """Validate both released rubric formats before any judge call."""
    data = json.loads(rubric_path.read_text(encoding='utf-8'))
    items = data.get("rubrics") if isinstance(data, dict) else data
    if not isinstance(items, list) or not items:
        raise ValueError(f"{rubric_path} must contain a nonempty rubric list")
    ids = set()
    for item in items:
        if not isinstance(item, dict):
            raise TypeError(f"Expected a rubric object in {rubric_path}")
        axis = item.get("dimension_code") or item.get("axis")
        if axis not in AXES or item.get("level") not in {"must", "nice"} or item.get("polarity") not in {"positive", "negative"}:
            raise ValueError(f"Invalid rubric axis, level or polarity in {rubric_path}")
        rid = item.get("id")
        if isinstance(rid, bool) or not isinstance(rid, (str, int)) or not str(rid).strip() or str(rid) in ids:
            raise ValueError(f"Missing or duplicate rubric id in {rubric_path}")
        if not isinstance(item.get("criterion"), str) or not item["criterion"].strip():
            raise ValueError(f"Empty rubric criterion in {rubric_path}")
        ids.add(str(rid))
        item["dimension_code"] = axis
    return items

def _answer_end(lines: list[str], start: int) -> int:
    """Exclude runner appendices, preserving example headings in fenced code."""
    fence = ""
    end = len(lines)
    for index in range(start, len(lines)):
        line = lines[index].strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = ""
                end = len(lines)
                continue
        elif marker := re.match(r'(~{3,}|`{3,})', line):
            fence = marker[0]
        if line in {"## Ground Truth", "## Error"}:
            # The writer surrounds appendices with blank lines. An unfinished
            # code block in the answer must not swallow a fenced reference.
            standalone = index + 1 < len(lines) and not lines[index - 1] and not lines[index + 1]
            if not fence or standalone:
                return index
            end = min(end, index)
    return end


def strip_report_wrapper_metadata(report_text: str) -> str:
    """Keep the answer from EulerFlow or legacy wrappers and leave plain Markdown intact."""
    lines = report_text.lstrip("\ufeff \t\r\n").splitlines()
    i = 0
    while i < len(lines):
        title = lines[i].strip()
        if title == "# Task Report":
            i += 1
            # save_task_report uses bold labels. Older reports use plain labels.
            while i < len(lines):
                label = lines[i].strip().replace("**", "")
                if label and not re.match(r"^(Date|Model|Task ID|Status)\s*:", label):
                    break
                i += 1
            if i < len(lines) and lines[i].strip() == "## Final Answer":
                i += 1
            end = _answer_end(lines, i)
            if end < len(lines):
                lines = lines[:end]
                while lines and not lines[-1].strip():
                    lines.pop()
        elif re.match(r"^#\s*q_[0-9A-Za-z]+", title):
            i += 1
            while i < len(lines):
                s = lines[i].strip()
                if s == "---":
                    i += 1
                    break
                if s and not re.match(r"^\*\*(问题|状态|模型)\*\*\s*[:：]", s):
                    break
                i += 1
        else:
            break
        while i < len(lines) and not lines[i].strip():
            i += 1
    body = "\n".join(lines[i:]).lstrip()
    if not body or body.strip() == "N/A":
        raise ValueError("Missing report body. Supply an answer or mark the task report_missing.")
    return body


def build_dim_prompt(items: list[dict[str, Any]], report_text: str, dimension: str, *, include_aux: bool=True, strip_wrapper_metadata: bool=True) -> str:
    """Build one request for all criteria in a dimension."""
    blocks = []
    for (n, item) in enumerate(items, 1):
        rid = str(item.get('id', ''))
        blocks.append(f'[{n}] id={rid}\n{_criterion_block(item, include_aux=include_aux)}')
    joined = '\n\n'.join(blocks)
    ids = ', '.join(str(it.get('id', '')) for it in items)
    if strip_wrapper_metadata:
        report_text = strip_report_wrapper_metadata(report_text)
    return f'## 研究报告全文\n\n{report_text}\n\n## 待判定的 criterion 列表（维度 {dimension}，共 {len(items)} 条）\n\n{joined}\n\n## 任务\n\n对上面每一条 criterion **独立**判断"是否真实出现 / 被满足于报告中"，按 SYSTEM 规则给出 pass/fail。\n逐条判定、逐条输出：每条对应一个结果，不要合并、不要漏条、不要新增。\n\n只输出一个 JSON 对象，不要任何其他文字：\n{{"verdicts": [\n  {{"id": "<与上面 id 完全一致>", "pass": true, "confidence": <0 到 1 的数值>, "reason": "<1-2句中文理由>"}}\n]}}\n共 {len(items)} 条，id 必须正好是这些（顺序不限）：{ids}\n'
try:
    from json_repair import repair_json as _repair
except ImportError:
    _repair = None

def _strip_fence(text: str) -> str:
    s = text.strip()
    if s.startswith('```'):
        parts = s.split('```')
        s = parts[1] if len(parts) >= 2 else s
        if s.lstrip().lower().startswith('json'):
            s = s.lstrip()[4:]
        s = s.strip()
    return s

def extract_verdicts(text: str) -> list[dict[str, Any]]:
    """从批判定响应抽取 verdict 数组：接受 {"verdicts":[...]}、裸数组 [...]、或单对象兜底。"""
    if not text or not text.strip():
        raise ValueError('空响应')
    s = _strip_fence(text)
    try:
        value = json.loads(s)
    except json.JSONDecodeError:
        m = re.search('[\\[{].*[\\]}]', s, re.DOTALL)
        cand = m.group() if m else s
        value = json.loads(_repair(cand)) if _repair else json.loads(cand)
    if isinstance(value, dict):
        v = value.get('verdicts')
        if isinstance(v, list):
            return v
        return [value]
    if isinstance(value, list):
        return value
    raise ValueError('响应不含 verdicts 数组')

def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    t = str(value).strip().lower()
    if t in {'pass', 'passed', 'true', 'yes', '1', '通过', '未触发'}:
        return True
    if t in {'fail', 'failed', 'false', 'no', '0', '不通过', '触发'}:
        return False
    raise ValueError(f'无法解析 pass：{value!r}')

def _coerce_conf(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0

def _safe_name(value: Any) -> str:
    s = re.sub('[^A-Za-z0-9._-]+', '_', str(value)).strip('._')
    return s or 'rubric'

def cache_path(result_dir: Path, judge: str, model: str, qid: str, idx: int, rid: str, rep: int) -> Path:
    rep_prefix = f'rep{rep}__' if rep > 0 else ''
    fname = f'{rep_prefix}{idx:03d}_{_safe_name(rid)}.json'
    identity = hashlib.sha256(json.dumps([judge, model, qid], ensure_ascii=False).encode('utf-8')).hexdigest()
    return result_dir / 'cache' / identity / fname


def request_hash(*, model, base_url, params, system, prompt):
    payload = {'model': model, 'base_url': base_url, 'params': params,
               'system': system, 'prompt': prompt, 'max_tokens': 16384}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()

def _extract_usage(resp: Any) -> dict[str, int]:
    """从 litellm 响应抽取真实 token 用量（含缓存命中），缺失则 0。"""
    u = getattr(resp, 'usage', None)
    if u is None:
        return {'prompt_tokens': 0, 'completion_tokens': 0, 'cached_tokens': 0}
    if isinstance(u, dict):
        prompt = int(u.get('prompt_tokens', 0) or 0)
        completion = int(u.get('completion_tokens', 0) or 0)
    else:
        prompt = int(getattr(u, 'prompt_tokens', 0) or 0)
        completion = int(getattr(u, 'completion_tokens', 0) or 0)
    cached = 0
    details = getattr(u, 'prompt_tokens_details', None)
    if details is not None:
        cached = int(getattr(details, 'cached_tokens', 0) or 0)
    elif isinstance(u, dict):
        cached = int((u.get('prompt_tokens_details') or {}).get('cached_tokens', 0) or 0)
    return {'prompt_tokens': prompt, 'completion_tokens': completion, 'cached_tokens': cached}

async def _call_litellm(litellm: Any, *, stream: bool, messages: list[dict[str, str]], timeout: int, **kwargs: Any) -> Any:
    """统一封装 judge 调用；stream=True 时收齐 chunk 后重组成普通响应。"""
    if not stream:
        return await litellm.acompletion(messages=messages, timeout=timeout, **kwargs)
    stream_options = dict(kwargs.pop('stream_options', {}) or {})
    stream_options.setdefault('include_usage', True)
    stream_resp = await litellm.acompletion(messages=messages, timeout=timeout, stream=True, stream_options=stream_options, **kwargs)
    if hasattr(stream_resp, '__aiter__'):
        chunks = [chunk async for chunk in stream_resp]
    else:
        chunks = list(stream_resp)
    builder = getattr(litellm, 'stream_chunk_builder', None)
    if builder is None:
        raise RuntimeError('当前 litellm 缺少 stream_chunk_builder，无法重组流式响应')
    resp = builder(chunks, messages=messages)
    if resp is None:
        raise ValueError('流式响应为空，无法解析 judge 输出')
    return resp

def load_cached(path: Path, item: dict[str, Any], *, judge_policy: str | None=None, system_text: str | None=None, request_hash: str) -> dict[str, Any] | None:
    """Read a successful verdict only when the request and criteria match."""
    if not path.exists():
        return None
    try:
        rec = normalize_verdict(json.loads(path.read_text(encoding='utf-8')))
    except (ValueError, OSError):
        return None
    if not rec.get('success', False):
        return None
    if rec.get('request_hash') != request_hash or rec.get('score') not in (0, 1):
        return None
    if rec.get('rubric_hash') != rubric_hash(item):
        return None
    if judge_policy is not None:
        expected_hash = system_hash(system_text or system_for_policy(judge_policy))
        if rec.get('judge_policy') != judge_policy:
            return None
        if rec.get('system_hash') != expected_hash:
            return None
    return rec

async def evaluate_one_dimension(*, judge: str, unit_meta: dict[str, Any], report_text: str, items: list[tuple[int, dict[str, Any]]], dimension: str, rep: int, sem: asyncio.Semaphore, result_dir: Path, base_url: str | None, api_key: str | None, timeout: int, stream_judge: bool=False, graded: bool=False, judge_policy: str | None=JUDGE_POLICY, strip_wrapper_metadata: bool=True, max_attempts: int=3) -> list[tuple[dict[str, Any], bool]]:
    """Evaluate the criteria in one dimension, reusing matching cached verdicts."""
    if max_attempts < 1:
        raise ValueError('max_attempts must be positive')
    try:
        import litellm
    except ModuleNotFoundError as exc:
        raise ValueError("Online judging requires the dependencies in EulerFlow/eval_rubric/README.md") from exc
    system_msg = system_for_policy(judge_policy, graded=graded)
    params = dict(config.JUDGE_PARAMS.get(judge, {}))
    model_str = config.judge_model(judge, base_url)
    prompt = build_dim_prompt([item for _, item in items], report_text, dimension,
                              include_aux=aux_included_for_policy(judge_policy),
                              strip_wrapper_metadata=strip_wrapper_metadata)
    fingerprint = request_hash(model=model_str, base_url=base_url, params=params,
                               system=system_msg, prompt=prompt)
    unit_meta = dict(unit_meta, judge_model=model_str, request_hash=fingerprint,
                     report_hash=hashlib.sha256(report_text.encode('utf-8')).hexdigest())
    slots = []
    for (idx, item) in items:
        rid = str(item.get('id', idx))
        path = cache_path(result_dir, judge, unit_meta['model'], unit_meta['query_id'], idx, rid, rep)
        slots.append((idx, item, rid, path, load_cached(path, item, judge_policy=judge_policy, system_text=system_msg, request_hash=fingerprint)))
    cached = [slot[4] for slot in slots if slot[4] is not None]
    if len(cached) == len(slots):
        return [(record, False) for record in cached]
    extra_body = params.pop('extra_body', None)
    label = f"[{judge}] {unit_meta['model']}/{unit_meta['query_id']}/{dimension}({len(slots)})" + (f' rep{rep}' if rep else '') + ''
    last_error = '未知错误'
    async with sem:
        for attempt in range(max_attempts):
            try:
                messages = [{'role': 'system', 'content': system_msg}, {'role': 'user', 'content': prompt}]
                resp = await asyncio.wait_for(_call_litellm(litellm, stream=stream_judge, model=model_str, messages=messages, max_tokens=16384, api_key=api_key, base_url=base_url, timeout=timeout, **params, **{'extra_body': extra_body} if extra_body else {}), timeout=timeout)
                raw = (resp.choices[0].message.content or '').strip()
                verdicts = extract_verdicts(raw)
                by_id = {str(v.get('id', '')): v for v in verdicts if isinstance(v, dict)}
                expected_ids = {s[2] for s in slots}
                if len(verdicts) != len(slots) or set(by_id) != expected_ids:
                    last_error = f'判定必须与 criterion 一一对应（期望 {sorted(expected_ids)}，收到 {list(by_id)}）'
                    raise ValueError(last_error)
                usage = _extract_usage(resp)
                out: list[tuple[dict[str, Any], bool]] = []
                for (k, (idx, item, rid, path, _c)) in enumerate(slots):
                    v = by_id[rid]
                    score_kw = {'passed': _coerce_bool(v.get('pass'))}
                    rec = _record(unit_meta, item, **score_kw, confidence=_coerce_conf(v.get('confidence')), reason=str(v.get('reason', '')), success=True, usage=usage if k == 0 else None, grading='binary', judge_policy=judge_policy, system_text=system_msg)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
                    out.append((rec, True))
                log.debug('✓ %s', label)
                return out
            except TimeoutError:
                last_error = f'超时（>{timeout}s）'
            except Exception as exc:  # noqa: BLE001 - retry provider errors and reject the entire failed batch
                last_error = str(exc).replace(api_key, "[redacted]") if api_key else str(exc)
            log.debug('attempt %d %s: %s', attempt + 1, label, last_error)
            if attempt + 1 < max_attempts:
                await asyncio.sleep(2 ** attempt)
    out = []
    for (idx, item, rid, path, _c) in slots:
        rec = _record(unit_meta, item, passed=False, confidence=0.0, reason=f'维度批判定失败：{last_error}', success=False, error=last_error, judge_policy=judge_policy, system_text=system_msg)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
        out.append((rec, True))
    log.error('✗ %s: %s', label, last_error)
    return out


def system_for_policy(policy=None, *, graded=False):
    if graded or policy not in (None, JUDGE_POLICY):
        raise ValueError("Only binary scoring is supported")
    return SYSTEM_PROMPT


def aux_included_for_policy(policy=None):
    system_for_policy(policy)
    return False


def _criterion_block(item, *, include_aux=False):
    return "\n".join([
        f"所属维度: {item.get('dimension_code') or item.get('dimension') or '?'}",
        f"类型: {'negative' if item.get('polarity') == 'negative' else 'positive'}",
        f"判定要求: {item.get('criterion', '')}",
    ])


def _record(unit_meta, item, *, passed=None, confidence=0.0, reason="", success=False,
            error="", usage=None, grading="binary", judge_policy=None, system_text=None):
    if grading != "binary":
        raise ValueError("Only binary verdicts are supported")
    policy = judge_policy or JUDGE_POLICY
    record = {
        "title": str(item.get("id", "")), "id": str(item.get("id", "")),
        "axis": str(item.get("dimension_code") or item.get("dimension", "")),
        "score": 1.0 if passed else 0.0, "weight": 1.0,
        "verdict": "pass" if passed else "fail", "grading": "binary",
        "confidence": confidence, "criterion": str(item.get("criterion", "")),
        "reason": reason, "success": success, "level": item.get("level", ""),
        "polarity": item.get("polarity", ""), "dimension": item.get("dimension", ""),
        "subject": unit_meta["subject"], "report_model": unit_meta["model"],
        "query_id": unit_meta["query_id"], "judge": unit_meta["judge"], "rep": unit_meta["rep"],
        "rubric_hash": rubric_hash(item), "judge_policy": policy,
        "system_hash": system_hash(system_text or system_for_policy(policy)),
        "report_hash": unit_meta.get("report_hash"),
        "judge_model": unit_meta.get("judge_model"),
        "request_hash": unit_meta.get("request_hash"),
        "usage": usage or {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0},
    }
    if error:
        record["error"] = error
    return record
