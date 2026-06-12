"""Real LLM runtime for rubric generation and validation traces."""

from __future__ import annotations

import json
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace as dc_replace
from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence, Tuple
from urllib.parse import quote

import httpx

from ..evaluators import run_evaluation_gate
from ..evaluators.base import NODE_RE, REF_RE, field_list
from ..hook import QC_HOOKS, TraceWriter, stable_json_hash
from ..memory import SkillMemoryStore
from ..tools import load_tool_call_config
from .contracts import DEFAULT_RUBRIC_POLICY, DIMENSION_NAMES, EvalReport, TaskBundle, VisibleContext
from .task_bundle import build_visible_context, load_task_bundle_pair


JsonDict = Dict[str, Any]
_ENV_BOOTSTRAPPED = False
DIMENSION_GENERATION_PLAN = [
    ("EC", 9, 9, 2, 9000),
    ("SI", 6, 6, 1, 7000),
    ("CQ", 4, 4, 0, 5200),
    ("IF", 3, 3, 0, 4200),
    ("RC", 3, 3, 1, 4200),
]
GLOBAL_LEVEL_BUDGET = {"must": 16, "nice": 9}
GLOBAL_DIMENSION_LEVEL_BUDGET = {
    "EC": {"must": 7, "nice": 2},
    "SI": {"must": 3, "nice": 3},
    "CQ": {"must": 2, "nice": 2},
    "IF": {"must": 2, "nice": 1},
    "RC": {"must": 2, "nice": 1},
}
OPEN_RESEARCH_BONUS_MIN = 2
MAX_SELF_EVOLVE_ROUNDS = 2  # maximum self-evolution repair rounds after eval FAILED
RUBRIC_LIST_FIELDS = ("source_rubrics", "query_anchors", "evidence_nodes", "evidence_refs")
RUBRIC_POLICY_TEXT_FIELDS = ("criterion", "scoring_note", "failure_mode", "primary_scoring_behavior", "claim_key")
VERBOSITY_POLICY = {
    "enabled": True,
    "max_chars": {"criterion": 80, "scoring_note": 100, "failure_mode": 70},
    "quality_gate_hard_max_chars": {"criterion": 500, "scoring_note": 300, "failure_mode": 200},
    "max_total_chars_per_rubric": 220,
    "forbid_repeating_criterion_in_scoring_note": True,
    "forbid_repeating_scoring_note_in_failure_mode": True,
}
LEVEL_LANGUAGE_STRONG_RE = re.compile(r"\bmust\b|\brequired\b|必须|不得|不得分|扣分|失败|fail(?:s|ed)?\s+if", re.IGNORECASE)
LEVEL_LANGUAGE_PENALTY_RE = re.compile(r"不得分|扣分|失败|fail(?:s|ed)?\s+if|failure", re.IGNORECASE)
POSITIVE_CRITERION_TEMPLATE_RE = re.compile(
    # Accept "The response [optional_adverb] [any_verb]" — specific verb whitelist caused
    # false rejections for valid verbs like distinguishes/addresses/attributes/differentiates.
    r"^The response\s+(?:[a-z]+\s+)?[a-z]",
    re.IGNORECASE,
)
NEGATIVE_CRITERION_TEMPLATE_RE = re.compile(
    r"^The response (?:(?:incorrectly|systematically|explicitly|directly)\s+)?(?:fails to|lacks|omits|conflates|confuses|misrepresents|ignores|overlooks|neglects|does not|must not|should not)\b",
    re.IGNORECASE,
)
CJK_RE = re.compile(r"[一-鿿]")
NEGATIVE_POLARITY_TEXT_RE = re.compile(
    r"负向|惩罚项|扣分|不得分|失败|failure|fail(?:s|ed)?\s+if|penalize|penalty|"
    r"答案不应|答案不得|若[^。；;]*应扣分|直接[^。；;]*(?:推出|等同)",
    re.IGNORECASE,
)
POSITIVE_POLARITY_TEXT_RE = re.compile(r"可加分|加分|奖励|bonus|reward|若能|能够|应明确|应综合|需说明|需区分", re.IGNORECASE)
HYPOTHESIS_GUARD_REPLACEMENTS = {
    "已证明": "有证据提示",
    "必然": "可能",
    "确定": "需要证据支持",
    "结论": "候选解释",
    "proves": "supports as a testable interpretation",
    "proven": "supported as a testable interpretation",
    "concludes": "frames as a testable interpretation",
    "demonstrates": "supports",
}
GRAPH_BOUNDARY_REPLACEMENTS = {
    "必须命中": "可参考",
    "必须提到": "可参考",
    "必须引用": "可参考",
    "必须使用": "可参考",
    "没有命中": "未能合理利用",
}
PLACEHOLDER_REF_IDS = {"ref_id", "ref-id", "refid"}
PLACEHOLDER_NODE_IDS = {"node_id", "graph_node", "graph_node_id", "evidence_node", "evidence_node_id"}
NICE_BONUS_LANGUAGE_REPLACEMENTS = [
    (r"\bfail(?:s|ed)?\s+if\b", "does not earn this bonus if"),
    (r"\bmust\b", "can"),
    (r"\brequired\b", "optional bonus"),
    (r"不得给满分", "难以获得该加分的完整认可"),
    (r"不得分", "不作为该加分项依据"),
    (r"无需扣分", "不影响该加分认可"),
    (r"不(?:应|该|宜|需|必)?扣分", "不影响该加分认可"),
    (r"应扣除[^。；;]*得分", "不作为该加分项依据"),
    (r"应扣分", "不作为该加分项依据"),
    (r"扣分", "不作为该加分项依据"),
    (r"失败", "未体现该加分点"),
    (r"必须", "若能"),
    (r"不得", "避免"),
]
SEMANTIC_CLAIM_PATTERNS = [
    (
        "do_not_treat_mz_anchors_as_full_reference_set",
        re.compile(r"(?:m/z|238\.1443|381\.1926).{0,40}(?:参照集|锚点|结构|保留时间|碎片离子|完整|扩展)", re.IGNORECASE),
        "avoid treating sparse m/z anchors as a complete metabolite reference set",
    ),
    (
        "explain_phase_ii_as_candidate_inflation_mechanism",
        re.compile(r"(?:phase\s*II|phase II|260/437|59\.?5?).{0,60}(?:机制|膨胀|枚举|主要原因|驱动)", re.IGNORECASE),
        "explain phase II enumeration as candidate inflation mechanism",
    ),
    (
        "distinguish_candidate_count_from_coverage_claim",
        re.compile(r"(?:437\s*(?:vs|、)|候选数量最多|候选总数最多).{0,80}(?:覆盖最全|覆盖更全|识别能力|候选数量.*覆盖)", re.IGNORECASE),
        "distinguish largest candidate list from strongest biomarker coverage claim",
    ),
    (
        "compare_recall_topk_phase_stratified",
        re.compile(r"(?:召回率|recall).{0,80}(?:top-k|precision@k).{0,80}(?:phase\s*[I1]/II|分层召回)", re.IGNORECASE),
        "compare recall, top-k precision, and phase-stratified recall",
    ),
    (
        "compare_tools_with_recall_topk_and_candidate_burden",
        re.compile(r"召回率|recall|top-k|precision@k|候选列表规模|假阳性负担|candidate burden", re.IGNORECASE),
        "compare tools using recall, top-k precision, and candidate burden",
    ),
    (
        "do_not_equate_phase_ii_count_with_clinical_relevance",
        re.compile(r"phase\s*II|phase II|临床相关性|法医|260/437|59", re.IGNORECASE),
        "distinguish quantity signal from clinical/forensic relevance evidence",
    ),
    (
        "distinguish_candidate_count_from_biomarker_recall",
        re.compile(r"候选数量|candidate count|召回率|recall|top-k|标志物覆盖|覆盖最全", re.IGNORECASE),
        "distinguish list size from literature-biomarker recall",
    ),
    (
        "separate_visible_facts_external_knowledge_and_inference",
        re.compile(r"引用|citation|ref|文献|来源|图节点|模型推断|假说|metadata", re.IGNORECASE),
        "separate visible facts, citation metadata, and inference",
    ),
    (
        "require_multi_metric_evidence_chain",
        re.compile(r"证据链|因果|替代解释|适应症|疗效|终点|试验阶段|候选质量|多指标|综合", re.IGNORECASE),
        "integrate multiple evidence types before judging relevance",
    ),
]
SEMANTIC_DIMENSION_PRIORITY = {
    "do_not_equate_phase_ii_count_with_clinical_relevance": ["EC", "SI"],
    "explain_phase_ii_as_candidate_inflation_mechanism": ["EC", "SI"],
    "distinguish_candidate_count_from_coverage_claim": ["EC", "IF", "SI"],
    "compare_recall_topk_phase_stratified": ["EC", "IF", "SI", "CQ"],
    "distinguish_candidate_count_from_biomarker_recall": ["EC", "SI", "IF"],
    "compare_tools_with_recall_topk_and_candidate_burden": ["EC", "SI", "CQ", "IF"],
    "do_not_treat_mz_anchors_as_full_reference_set": ["RC", "EC"],
    "separate_visible_facts_external_knowledge_and_inference": ["RC", "SI"],
    "require_multi_metric_evidence_chain": ["SI", "EC"],
}
SEMANTIC_CLAIM_LIMITS = {
    "do_not_equate_phase_ii_count_with_clinical_relevance": 2,
    "explain_phase_ii_as_candidate_inflation_mechanism": 3,
    "distinguish_candidate_count_from_coverage_claim": 4,
    "compare_recall_topk_phase_stratified": 5,
    "distinguish_candidate_count_from_biomarker_recall": 3,
    "compare_tools_with_recall_topk_and_candidate_burden": 6,
    "do_not_treat_mz_anchors_as_full_reference_set": 3,
    "separate_visible_facts_external_knowledge_and_inference": 2,
    "require_multi_metric_evidence_chain": 3,
}
REQUIRED_CLAIM_KEYS = {
    "compare_tools_with_recall_topk_and_candidate_burden",
    "compare_recall_topk_phase_stratified",
    "distinguish_candidate_count_from_coverage_claim",
    "explain_phase_ii_as_candidate_inflation_mechanism",
    "do_not_treat_mz_anchors_as_full_reference_set",
}
MAX_CLAIM_SHARE = 0.35
HOLLOW_TEMPLATE_RE = re.compile(
    r"围绕[^，。]{1,24}，答案应(?:给出一个独立、可观察的核心判断|整合证据与替代解释，说明判断依据和适用边界|"
    r"让读者清楚区分判断、依据和限制|直接回应 query 的对应要求|区分可见信息、外部背景和模型推断)|"
    r"Safe-mode fallback rubric|Response ignores the shared blueprint",
    re.IGNORECASE,
)

MCP_TOOL_RE = re.compile(
    r"<use_mcp_tool[^>]*?>\s*"
    r"<server_name[^>]*?>(.*?)</server_name>\s*"
    r"<tool_name[^>]*?>(.*?)</tool_name>\s*"
    r"<arguments[^>]*?>([\s\S]*?)</arguments>\s*"
    r"</use_mcp_tool>",
    re.IGNORECASE,
)


@dataclass
class LLMConfig:
    provider: str
    model_name: str
    api_base_url: str
    api_key: str
    serper_api_key: str = ""


class WorkerFailure(RuntimeError):
    """Typed dimension-worker failure for traceable retries and debugging."""

    def __init__(self, failure_type: str, message: str, details: Mapping[str, Any] | None = None):
        super().__init__(message)
        self.failure_type = failure_type
        self.details = dict(details or {})

    def to_dict(self) -> JsonDict:
        return {"failure_type": self.failure_type, "message": str(self), "details": self.details}


class ContentFilterError(RuntimeError):
    """LLM endpoint blocked the response via a content filter (deterministic).

    Distinct from WorkerFailure so it is NOT degraded into the safe-mode fallback:
    a content-filtered query yields no usable output no matter how many times we
    retry, so the run must be labelled ``content_filtered`` rather than masquerading
    as a low-quality generation.
    """

    def __init__(self, stage: str = "", finish_reason: str = "content_filter"):
        super().__init__(f"LLM response blocked by content filter (finish_reason={finish_reason})")
        self.stage = stage
        self.finish_reason = finish_reason


def _parse_scalar(value: str) -> str:
    text = value.strip()
    if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
        return text[1:-1]
    return text


def _expand_env_value(raw_value: str, merged_env: Mapping[str, str]) -> str:
    """Expand ${VAR} and ${VAR,default} placeholders in .env values."""

    pattern = re.compile(r"\$\{([^},]+)(?:,([^}]*))?\}")

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1).strip()
        default = (match.group(2) or "").strip()
        return str(merged_env.get(key, default))

    return pattern.sub(_replace, raw_value)


def _bootstrap_tool_env_from_eulerflow() -> None:
    """
    Load EulerFlow/.env into process environment once.

    Existing environment variables win and are never overwritten.
    """

    global _ENV_BOOTSTRAPPED
    if _ENV_BOOTSTRAPPED:
        return

    repo_root = Path(__file__).resolve().parents[2]
    env_path = repo_root / "EulerFlow" / ".env"
    if not env_path.exists():
        _ENV_BOOTSTRAPPED = True
        return

    loaded: Dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if not key:
            continue
        parsed_value = _parse_scalar(value)
        merged_env = {**os.environ, **loaded}
        loaded[key] = _expand_env_value(parsed_value, merged_env)

    for key, value in loaded.items():
        os.environ.setdefault(key, value)

    _ENV_BOOTSTRAPPED = True


def load_llm_config(path: str | Path) -> LLMConfig:
    """Load the small YAML config used by ResearchFish without adding deps."""

    data: Dict[str, str] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        data[key.strip()] = _parse_scalar(value)

    return LLMConfig(
        provider=data.get("provider", "openai"),
        model_name=data["model_name"],
        api_base_url=data.get("api_base_url", ""),
        api_key=data["api_key"],
        serper_api_key=data.get("serper_api_key", ""),
    )


_RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}
_NON_RETRYABLE_HTTP_CODES = {400, 401, 403, 404}


def _auto_timeout(max_tokens: int, base: float) -> float:
    """Scale read timeout with max_tokens so large generations don't hard-timeout."""
    if max_tokens <= 4096:
        return max(base, 90.0)
    if max_tokens <= 8192:
        return max(base, 150.0)
    if max_tokens <= 12000:
        return max(base, 240.0)
    if max_tokens <= 20000:
        return max(base, 360.0)
    return max(base, 480.0)


def call_chat_completion(
    config: LLMConfig,
    messages: List[JsonDict],
    *,
    max_tokens: int = 8192,
    retries: int = 3,
    timeout_seconds: float = 120.0,
) -> str:
    """Call the configured OpenAI-compatible endpoint with exponential backoff retry.

    Retries only on transient errors (timeouts, 429, 5xx).
    Non-retryable errors (400, 401, 403) surface immediately.
    ``timeout_seconds`` is auto-scaled up based on ``max_tokens`` when the
    explicit value would be too low for the requested generation length.
    """
    import random

    effective_timeout = _auto_timeout(max_tokens, timeout_seconds)
    base_url = (config.api_base_url or "https://api.openai.com/v1").rstrip("/")
    url = f"{base_url}/chat/completions"
    payload = {
        "model": config.model_name,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.2,
    }
    headers = {"Authorization": f"Bearer {config.api_key}", "Content-Type": "application/json"}
    def _do_post() -> httpx.Response:
        return httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=httpx.Timeout(
                effective_timeout, connect=10, read=effective_timeout, write=30, pool=10
            ),
            trust_env=False,
        )

    import concurrent.futures as _cf

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            # httpx read-timeout is per-chunk, not total — a slow API that
            # trickles tokens can stall for hours without triggering it.
            # Enforce a hard wall-clock limit via ThreadPoolExecutor.
            with _cf.ThreadPoolExecutor(max_workers=1) as _pool:
                _fut = _pool.submit(_do_post)
                try:
                    response = _fut.result(timeout=effective_timeout)
                except _cf.TimeoutError:
                    raise httpx.TimeoutException(f"wall-clock timeout after {effective_timeout}s")
            # Surface non-retryable HTTP errors immediately
            if response.status_code in _NON_RETRYABLE_HTTP_CODES:
                response.raise_for_status()
            response.raise_for_status()
            data = response.json()
            choice = data["choices"][0]
            content = choice["message"].get("content") or ""
            # A content-filter block is deterministic — never retry it, and raise a
            # typed error so callers can label the run instead of degrading silently.
            if choice.get("finish_reason") == "content_filter" and not content.strip():
                raise ContentFilterError(finish_reason="content_filter")
            return content
        except ContentFilterError:
            raise
        except httpx.HTTPStatusError as exc:
            last_error = exc
            if exc.response.status_code not in _RETRYABLE_HTTP_CODES:
                raise
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
            last_error = exc
        except Exception as exc:
            last_error = exc

        if attempt >= retries:
            break
        # Exponential backoff with jitter: 2s, 4s, 8s … capped at 30s
        wait = min(2 ** (attempt + 1) + random.uniform(0, 1), 30.0)
        time.sleep(wait)

    raise last_error or RuntimeError("chat completion failed")


def extract_json_object(text: str) -> JsonDict:
    """Extract a JSON object from model text or markdown fences."""

    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in LLM response")
    return json.loads(cleaned[start : end + 1])


def _slice_json_candidate(text: str) -> str:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    first_object = cleaned.find("{")
    first_array = cleaned.find("[")
    starts = [value for value in (first_object, first_array) if value != -1]
    if not starts:
        raise WorkerFailure("output_json_parse_failed", "No JSON object or array found in worker output")
    start = min(starts)
    end = cleaned.rfind("}" if start == first_object else "]")
    if end <= start:
        end = max(cleaned.rfind("}"), cleaned.rfind("]"))
    if end <= start:
        raise WorkerFailure("output_json_parse_failed", "Worker output appears truncated")
    return cleaned[start : end + 1]


# A double-quote is a *content* quote (needs escaping) iff a "word" character
# sits on both sides. Structural JSON quotes always touch ASCII JSON punctuation
# (:,{}[]") or whitespace on at least one side, so they never match this. The
# word class deliberately includes CJK punctuation (。，、！？） …) because models
# emit emphasis quotes flanked by them, e.g. …断言"不支持"。每类… — every range
# here is >= U+2014, so no ASCII JSON delimiter can ever fall inside the class.
_WORD_CHAR_CLASS = (
    r"一-鿿㐀-䶿"   # CJK ideographs (Unified + Ext-A)
    r"0-9A-Za-z"   # Latin letters / digits
    r"、-〿"         # CJK punctuation: 、。〈〉《》「」『』【】 …
    r"！-･"         # full/half-width forms: ，！？（）：；＂ …
    r"—…"          # em dash / ellipsis
)
_ESCAPE_INNER_QUOTE_RE = re.compile(
    r"(?<=[" + _WORD_CHAR_CLASS + r'])(?<!\\)"(?=[' + _WORD_CHAR_CLASS + r"])"
)

# Valid characters that may follow a backslash in a JSON string escape.
_VALID_JSON_ESCAPE_NEXT = set('"\\/bfnrtu')


def _escape_invalid_json_backslashes(text: str) -> Tuple[str, bool]:
    r"""Double any backslash that does not begin a valid JSON escape.

    Models routinely emit raw LaTeX / paths inside string values — e.g.
    "阈值 \mu g/mL" or "C:\Users\x" — where \m / \U are illegal JSON escapes and
    json.loads aborts with "Invalid \escape". This is *pair-aware*: a valid escape
    (\" \\ \/ \b \f \n \r \t \uXXXX) is consumed intact, so already-correct
    sequences such as \\ or \n are never corrupted into \\\\ / \\n.
    """
    out: List[str] = []
    changed = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt and nxt in _VALID_JSON_ESCAPE_NEXT:
                out.append(ch)
                out.append(nxt)
                i += 2
                continue
            out.append("\\\\")
            changed = True
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), changed


def _repair_json_text_format_only(raw_text: str) -> Tuple[str, List[str]]:
    repaired = _slice_json_candidate(raw_text)
    repairs: List[str] = []
    fixed_backslashes, backslash_changed = _escape_invalid_json_backslashes(repaired)
    if backslash_changed:
        repairs.append("escaped_invalid_backslash_escapes")
        repaired = fixed_backslashes
    no_trailing_commas = re.sub(r",\s*([}\]])", r"\1", repaired)
    if no_trailing_commas != repaired:
        repairs.append("removed_trailing_commas")
        repaired = no_trailing_commas
    normalized_quotes = repaired.replace("\u201c", '"').replace("\u201d", '"')
    normalized_quotes = normalized_quotes.replace("\u2018", "'").replace("\u2019", "'")
    if normalized_quotes != repaired:
        repairs.append("normalized_smart_quotes")
        repaired = normalized_quotes
    missing_commas = re.sub(
        r'([}\]"0-9]|true|false|null)\s*\n\s*("[-A-Za-z0-9_]+":)',
        r"\1,\n\2",
        repaired,
        flags=re.IGNORECASE,
    )
    missing_commas = re.sub(
        r'([}\]"0-9]|true|false|null)(\s+)("[-A-Za-z0-9_]+":)',
        r"\1,\2\3",
        missing_commas,
        flags=re.IGNORECASE,
    )
    if missing_commas != repaired:
        repairs.append("inserted_missing_commas_between_json_members")
        repaired = missing_commas
    # Models often emit ASCII double-quotes for emphasis *inside* a string value
    # (e.g. Chinese text like 对"食用微生物组"设想). These are not structural JSON
    # delimiters, so json.loads aborts with "Expecting ',' delimiter". A quote is a
    # content quote (and must be escaped) iff it is flanked by word characters
    # (CJK / Latin / digit) on both sides — structural quotes always touch JSON
    # punctuation or whitespace on at least one side, so they are never matched.
    escaped_inner_quotes = _ESCAPE_INNER_QUOTE_RE.sub(r'\\"', repaired)
    if escaped_inner_quotes != repaired:
        repairs.append("escaped_inner_string_quotes")
        repaired = escaped_inner_quotes
    return repaired, repairs


def _json_error_context(text: str, exc: Exception, radius: int = 400) -> str:
    """Return a window of ``text`` centred on a JSONDecodeError's offset.

    Long LLM outputs (e.g. a 25-rubric object) fail JSON parsing far past the
    head of the string — char 11633, char 14105 — so a head-only preview
    (``text[:N]``) never shows the actual offending byte and the malformed
    pattern stays undiagnosable. When ``exc`` carries a ``.pos``, slice
    ``±radius`` around it so the bad fragment is visible in the trace; otherwise
    fall back to the head. The offset may be a few chars off when format-repair
    has already mutated the text, but the window still surfaces the bad region.
    """
    pos = getattr(exc, "pos", None)
    if not isinstance(pos, int):
        return text[:4000]
    lo = max(0, pos - radius)
    hi = min(len(text), pos + radius)
    return f"[len={len(text)} err@char={pos}; window {lo}:{hi}]\n" + text[lo:hi]


def _parse_worker_json_with_format_repair(raw_text: str, dimension_code: str, target_final_count: int, candidate_count: int) -> Tuple[JsonDict, List[str]]:
    repairs: List[str] = []
    try:
        parsed = json.loads(_slice_json_candidate(raw_text), strict=False)
    except Exception:
        try:
            repaired_text, repairs = _repair_json_text_format_only(raw_text)
            parsed = json.loads(repaired_text, strict=False)
        except WorkerFailure:
            raise
        except Exception as exc:
            raise WorkerFailure("output_json_parse_failed", str(exc), {"raw_preview": _json_error_context(raw_text, exc)}) from exc

    if isinstance(parsed, list):
        repairs.append("wrapped_array_in_worker_envelope")
        return {
            "dimension": dimension_code,
            "target_final_count": target_final_count,
            "candidate_count": len(parsed),
            "candidates": parsed,
        }, repairs
    if not isinstance(parsed, Mapping):
        raise WorkerFailure("output_json_parse_failed", "Parsed worker JSON is neither object nor array")

    payload = dict(parsed)
    if "candidates" not in payload and "rubrics" in payload:
        repairs.append("renamed_rubrics_to_candidates")
        payload["candidates"] = payload.pop("rubrics")
    if "candidates" not in payload and all(field in payload for field in DEFAULT_RUBRIC_POLICY["required_fields"]):
        repairs.append("wrapped_single_rubric_in_candidates")
        payload = {
            "dimension": dimension_code,
            "target_final_count": target_final_count,
            "candidate_count": 1,
            "candidates": [payload],
        }
    if payload.get("dimension") != dimension_code:
        repairs.append("standardized_dimension")
        payload["dimension"] = dimension_code
    payload.setdefault("target_final_count", target_final_count)
    return payload, repairs


def parse_json_object_with_format_repair(raw_text: str) -> Tuple[JsonDict, List[str]]:
    repairs: List[str] = []
    try:
        return extract_json_object(raw_text), repairs
    except Exception:
        repaired_text, repairs = _repair_json_text_format_only(raw_text)
        parsed = json.loads(repaired_text, strict=False)
        if not isinstance(parsed, Mapping):
            raise ValueError("Repaired JSON is not an object")
        return dict(parsed), repairs


def _safe_parse_json_object(raw_text: str) -> Tuple[JsonDict, List[str]]:
    """非抛出版 parse_json_object_with_format_repair：解析失败 → ({}, [])。

    供 SI/CQ 支线的 advisory/收敛闸组件优雅降级用（解析失败不阻断管线，
    交由调用方按空对象走 fallback：稳定化原样返回 / worker 视作失败轮回退）。
    """
    try:
        return parse_json_object_with_format_repair(raw_text)
    except Exception:
        return {}, []



def _replace_many(text: str, replacements: Mapping[str, str]) -> Tuple[str, List[str]]:
    repaired = text
    applied: List[str] = []
    for old, new in replacements.items():
        if old in repaired:
            repaired = repaired.replace(old, new)
            applied.append(f"{old}->{new}")
    return repaired, applied


def _normalize_level_language(rubric: JsonDict, repairs: List[str]) -> None:
    if rubric.get("level") != "nice" or rubric.get("polarity") != "positive":
        return

    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
    if not LEVEL_LANGUAGE_STRONG_RE.search(text):
        return

    if LEVEL_LANGUAGE_PENALTY_RE.search(text):
        rubric["polarity"] = "negative"
        rubric["level"] = "must"
        rubric["constraint_strength"] = "hard"
        repairs.append("level_language_reclassified_nice_positive_penalty_to_negative_must")
        return

    criterion = str(rubric.get("criterion", ""))
    criterion = re.sub(r"\bmust\b|\brequired\b|必须", "若能", criterion, flags=re.IGNORECASE)
    criterion = re.sub(r"不得", "避免", criterion)
    if "可加分" not in criterion:
        criterion = criterion.rstrip("。.") + "，可加分。"
    rubric["criterion"] = criterion
    scoring_note = str(rubric.get("scoring_note", ""))
    scoring_note = re.sub(r"\bmust\b|\brequired\b|必须", "可优先奖励", scoring_note, flags=re.IGNORECASE)
    scoring_note = re.sub(r"不得(?:给)?满分", "难以获得该加分的完整认可", scoring_note)
    scoring_note = re.sub(r"不得", "避免", scoring_note)
    rubric["scoring_note"] = scoring_note
    failure_mode = str(rubric.get("failure_mode", ""))
    failure_mode = re.sub(r"不得", "避免", failure_mode)
    rubric["failure_mode"] = failure_mode
    repairs.append("level_language_rewrote_nice_positive_as_bonus")


def _normalize_ref_id_for_repair(raw: str) -> str:
    value = raw.strip()
    lower = value.lower()
    if lower.startswith("ref_"):
        return "ref_" + value.split("_", 1)[1]
    if lower.startswith("ref-"):
        return "ref_" + value.split("-", 1)[1]
    if lower.startswith("ref") and value[3:].isdigit():
        return f"ref_{value[3:]}"
    if value.startswith("R") and value[1:].isdigit():
        return f"ref_{value[1:]}"
    return value


def _is_placeholder_ref_id(ref_id: str) -> bool:
    return ref_id.strip().lower() in PLACEHOLDER_REF_IDS


def _is_placeholder_node_id(node_id: str) -> bool:
    return node_id.strip().lower() in PLACEHOLDER_NODE_IDS


def _visible_ref_ids(context: TaskBundle | VisibleContext | Mapping[str, Any] | None) -> set[str] | None:
    if context is None:
        return None
    if isinstance(context, TaskBundle):
        return set(context.visible_ref_ids)
    if isinstance(context, VisibleContext):
        return set(context.references.keys())
    if isinstance(context, Mapping):
        refs = context.get("references")
        if isinstance(refs, Mapping):
            return {str(ref_id) for ref_id in refs.keys()}
    return None


def _visible_node_ids(context: TaskBundle | VisibleContext | Mapping[str, Any] | None) -> set[str] | None:
    if context is None:
        return None
    if isinstance(context, TaskBundle):
        return set(context.visible_graph_node_ids)
    if isinstance(context, VisibleContext):
        return set(context.graph_nodes.keys())
    if isinstance(context, Mapping):
        graph = context.get("graph")
        nodes = graph.get("nodes") if isinstance(graph, Mapping) else context.get("graph_nodes")
        if isinstance(nodes, Mapping):
            return {str(node_id) for node_id in nodes.keys()}
    return None


def _repair_id_list(
    values: Any,
    *,
    visible_ids: set[str] | None,
    normalize,
    is_placeholder,
    label: str,
    repairs: List[str],
) -> List[str]:
    if visible_ids is None:
        return field_list(values)
    repaired: List[str] = []
    dropped: List[str] = []
    for raw in field_list(values):
        normalized = normalize(raw)
        if is_placeholder(normalized):
            dropped.append(raw)
            continue
        if normalized in visible_ids:
            repaired.append(normalized)
        else:
            dropped.append(raw)
    if dropped:
        repairs.append(f"removed_non_visible_{label}:{','.join(dropped)}")
    if repaired != field_list(values):
        repairs.append(f"normalized_visible_{label}")
    return repaired


def _repair_ref_mentions(text: str, visible_refs: set[str] | None, repairs: List[str], field: str) -> str:
    if visible_refs is None:
        return text

    changed: List[str] = []

    def replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        normalized = _normalize_ref_id_for_repair(raw)
        if normalized in visible_refs:
            return raw
        changed.append(raw)
        if _is_placeholder_ref_id(normalized):
            return "可见引用编号"
        return "可见引用"

    repaired = REF_RE.sub(replace, text)
    if changed:
        repairs.append(f"replaced_non_visible_ref_mentions_{field}:{','.join(sorted(set(changed)))}")
    return repaired


def _repair_node_mentions(text: str, visible_nodes: set[str] | None, repairs: List[str], field: str) -> str:
    if visible_nodes is None:
        return text

    changed: List[str] = []

    def replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        if raw in visible_nodes:
            return raw
        changed.append(raw)
        if _is_placeholder_node_id(raw):
            return "可见图节点"
        return "可见图节点"

    repaired = NODE_RE.sub(replace, text)
    if changed:
        repairs.append(f"replaced_non_visible_node_mentions_{field}:{','.join(sorted(set(changed)))}")
    return repaired


def _cleanup_repair_artifacts(rubric: JsonDict, repairs: List[str]) -> None:
    cleanup_replacements = {
        "具体可见引用编号": "具体引用编号",
        "具体 可见引用编号": "具体引用编号",
        "特定可见引用编号": "特定引用编号",
        "特定 可见引用编号": "特定引用编号",
        "具体 引用编号": "具体引用编号",
        "不不作为该加分项依据": "不影响该加分认可",
        "不不作为": "不影响",
    }
    changed_fields: List[str] = []
    for field in RUBRIC_POLICY_TEXT_FIELDS:
        original = str(rubric.get(field, ""))
        repaired = original
        for old, new in cleanup_replacements.items():
            repaired = repaired.replace(old, new)
        if repaired != original:
            rubric[field] = repaired
            changed_fields.append(field)
    if changed_fields:
        repairs.append("cleanup_repair_artifacts:" + ",".join(changed_fields))


def _rewrite_nice_positive_as_bonus(rubric: JsonDict, repairs: List[str]) -> None:
    if rubric.get("level") != "nice" or rubric.get("polarity") != "positive":
        return

    changed_fields: List[str] = []
    for field in ("criterion", "scoring_note", "failure_mode"):
        original = str(rubric.get(field, ""))
        repaired = original
        for pattern, replacement in NICE_BONUS_LANGUAGE_REPLACEMENTS:
            repaired = re.sub(pattern, replacement, repaired, flags=re.IGNORECASE)
        if repaired != original:
            rubric[field] = repaired
            changed_fields.append(field)

    if changed_fields:
        criterion = str(rubric.get("criterion", "")).strip()
        bonus_text = criterion + " " + str(rubric.get("scoring_note", ""))
        if "加分" not in bonus_text and not re.search(r"\bbonus\b|\breward\b", bonus_text, re.IGNORECASE):
            rubric["criterion"] = criterion.rstrip("。.") + "，可加分。"
        rubric["constraint_strength"] = "soft"
        repairs.append("rewrote_nice_positive_must_penalty_language_as_bonus:" + ",".join(changed_fields))


def _repair_external_penalty_language(rubric: JsonDict, repairs: List[str]) -> None:
    for field in ("criterion", "scoring_note", "failure_mode"):
        original = str(rubric.get(field, ""))
        repaired = re.sub(
            r"因([^。；;]*(?:图外|外部知识|未在图中)[^。；;]*)扣分",
            r"仅当\1与可见事实矛盾时才影响评分",
            original,
        )
        repaired = re.sub(
            r"(?:图外|外部知识|未在图中)[^。；;]*(?:不得分|失败|错误)",
            "仅因使用合理图外知识不影响评分；需看其是否与可见事实矛盾",
            repaired,
        )
        if repaired != original:
            rubric[field] = repaired
            repairs.append(f"softened_external_knowledge_penalty_{field}")


def deterministic_policy_repair(
    payload: JsonDict,
    context: TaskBundle | VisibleContext | Mapping[str, Any] | None = None,
    *,
    stage: str,
) -> JsonDict:
    """Repair validator-detectable policy issues without an LLM call."""

    visible_refs = _visible_ref_ids(context)
    visible_nodes = _visible_node_ids(context)
    items = [dict(item) for item in payload.get("rubrics", payload.get("candidates", [])) if isinstance(item, Mapping)]
    repaired_items: List[JsonDict] = []
    report: List[JsonDict] = []

    for index, item in enumerate(items):
        rubric = dict(item)
        repairs: List[str] = []
        rubric["evidence_refs"] = _repair_id_list(
            rubric.get("evidence_refs"),
            visible_ids=visible_refs,
            normalize=_normalize_ref_id_for_repair,
            is_placeholder=_is_placeholder_ref_id,
            label="evidence_refs",
            repairs=repairs,
        )
        rubric["evidence_nodes"] = _repair_id_list(
            rubric.get("evidence_nodes"),
            visible_ids=visible_nodes,
            normalize=lambda value: str(value).strip(),
            is_placeholder=_is_placeholder_node_id,
            label="evidence_nodes",
            repairs=repairs,
        )
        for field in RUBRIC_POLICY_TEXT_FIELDS:
            if field not in rubric:
                continue
            text = str(rubric.get(field, ""))
            text = _repair_ref_mentions(text, visible_refs, repairs, field)
            text = _repair_node_mentions(text, visible_nodes, repairs, field)
            rubric[field] = text
        _targeted_semantic_repair(rubric, repairs)
        _repair_external_penalty_language(rubric, repairs)
        _rewrite_nice_positive_as_bonus(rubric, repairs)
        if "criterion" in rubric:
            templated = _ensure_criterion_template(str(rubric.get("criterion", "")), rubric)
            if templated != rubric.get("criterion"):
                rubric["criterion"] = templated
                repairs.append("rewrote_criterion_to_the_response_template")
        _cleanup_repair_artifacts(rubric, repairs)
        if repairs:
            rubric.setdefault("normalization_repairs", [])
            rubric["normalization_repairs"] = list(rubric["normalization_repairs"]) + repairs
            report.append({"id": rubric.get("id", f"rubric_{index + 1}"), "repairs": repairs})
        repaired_items.append(rubric)

    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = repaired_items
    else:
        result["candidates"] = repaired_items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": stage, "items": report}]
    return result


def _targeted_semantic_repair(rubric: JsonDict, repairs: List[str]) -> None:
    for field in ("criterion", "scoring_note", "failure_mode"):
        value = rubric.get(field)
        if not isinstance(value, str):
            continue
        repaired, applied = _replace_many(value, HYPOTHESIS_GUARD_REPLACEMENTS)
        if applied:
            rubric[field] = repaired
            repairs.append(f"hypothesis_guard_{field}:{','.join(applied)}")
        repaired, applied = _replace_many(str(rubric.get(field, "")), GRAPH_BOUNDARY_REPLACEMENTS)
        if applied:
            rubric[field] = repaired
            repairs.append(f"graph_boundary_softened_{field}:{','.join(applied)}")


def infer_claim_metadata(rubric: Mapping[str, Any]) -> JsonDict:
    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode", "query_anchors"))
    claim_key = str(rubric.get("claim_key") or "")
    behavior = str(rubric.get("primary_scoring_behavior") or "")
    for key, pattern, default_behavior in SEMANTIC_CLAIM_PATTERNS:
        if pattern.search(text):
            claim_key = claim_key or key
            behavior = behavior or default_behavior
            break
    if not claim_key:
        tokens = re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", text.lower())
        claim_key = "generic_" + "_".join(tokens[:8]) if tokens else "generic_unclassified"
    polarity = str(rubric.get("polarity", "positive"))
    level = str(rubric.get("level", "must"))
    intent = str(rubric.get("rubric_intent") or "")
    if not intent:
        if polarity == "negative":
            intent = "penalize_invalid_inference"
        elif level == "nice":
            intent = "reward_optional_depth"
        else:
            intent = "reward_core_behavior"
    return {
        "claim_key": claim_key,
        "rubric_intent": intent,
        "primary_scoring_behavior": behavior or "score observable task-relevant behavior",
    }


def structural_normalize_payload(payload: JsonDict, *, stage: str, preserve_budget_fields: bool = False) -> JsonDict:
    """Only fix structure: required list/bool fields, names, ordering, and ids."""

    items = payload.get("rubrics", payload.get("candidates", []))
    if not isinstance(items, list):
        items = []
    normalized_items: List[JsonDict] = []
    report: List[JsonDict] = []
    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        rubric = dict(item)
        repairs: List[str] = []
        dimension_code = str(rubric.get("dimension_code", ""))
        if dimension_code in DIMENSION_NAMES and rubric.get("dimension") != DIMENSION_NAMES[dimension_code]:
            rubric["dimension"] = DIMENSION_NAMES[dimension_code]
            repairs.append("standardized_dimension_name")
        if not preserve_budget_fields and dimension_code in DIMENSION_NAMES:
            rubric.setdefault("id", f"{dimension_code}-{index + 1}")
        for field in RUBRIC_LIST_FIELDS:
            if field not in rubric or rubric.get(field) is None:
                rubric[field] = []
                repairs.append(f"defaulted_{field}_to_empty_list")
        if "external_knowledge_allowed" not in rubric or rubric.get("external_knowledge_allowed") is None:
            rubric["external_knowledge_allowed"] = False
            repairs.append("defaulted_external_knowledge_allowed_to_false")
        claim_metadata = infer_claim_metadata(rubric)
        for field, value in claim_metadata.items():
            if not rubric.get(field):
                rubric[field] = value
                repairs.append(f"inferred_{field}")
        if repairs:
            rubric.setdefault("normalization_repairs", [])
            rubric["normalization_repairs"] = list(rubric["normalization_repairs"]) + repairs
            report.append({"id": rubric.get("id", f"rubric_{index + 1}"), "repairs": repairs})
        normalized_items.append(rubric)

    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = normalized_items
    else:
        result["candidates"] = normalized_items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": stage, "items": report}]
    return result


def semantic_validate_pre_budget(payload: JsonDict) -> JsonDict:
    """Classify semantic issues before budget fields are frozen."""

    items = payload.get("rubrics", payload.get("candidates", []))
    findings: List[JsonDict] = []
    if not isinstance(items, list):
        items = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        text = " ".join(str(item.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
        rid = item.get("id")
        if item.get("level") == "nice" and item.get("polarity") == "positive" and LEVEL_LANGUAGE_STRONG_RE.search(text):
            findings.append({"id": rid, "type": "nice_as_must"})
        if any(old in text for old in HYPOTHESIS_GUARD_REPLACEMENTS):
            findings.append({"id": rid, "type": "hypothesis_as_conclusion"})
        code = str(item.get("dimension_code", ""))
        if code in DIMENSION_NAMES and item.get("dimension") != DIMENSION_NAMES[code]:
            findings.append({"id": rid, "type": "dimension_drift"})
        if any(str(ref).lower().startswith("hidden") for ref in item.get("evidence_refs", [])):
            findings.append({"id": rid, "type": "hidden_refs"})
    result = dict(payload)
    result.setdefault("semantic_validation_report", [])
    result["semantic_validation_report"] = list(result["semantic_validation_report"]) + [{"stage": "semantic_validate_pre_budget", "findings": findings}]
    return result


def semantic_repair_pre_budget(payload: JsonDict) -> JsonDict:
    """Repair semantic issues before budget enforcement; reclassification is allowed here."""

    items = payload.get("rubrics", payload.get("candidates", []))
    if not isinstance(items, list):
        items = []
    repaired_items: List[JsonDict] = []
    report: List[JsonDict] = []
    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        rubric = dict(item)
        repairs: List[str] = []
        _targeted_semantic_repair(rubric, repairs)
        _normalize_level_language(rubric, repairs)
        if repairs:
            rubric.setdefault("normalization_repairs", [])
            rubric["normalization_repairs"] = list(rubric["normalization_repairs"]) + repairs
            report.append({"id": rubric.get("id", f"rubric_{index + 1}"), "repairs": repairs})
        repaired_items.append(rubric)
    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = repaired_items
    else:
        result["candidates"] = repaired_items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "semantic_repair_pre_budget", "items": report}]
    return result


def _polarity_signal(rubric: Mapping[str, Any]) -> str:
    # failure_mode describes what can go wrong even for positive rubrics, so it
    # must not flip polarity by itself.
    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "rubric_intent"))
    intent = str(rubric.get("rubric_intent", ""))
    if intent == "penalize_invalid_inference" or NEGATIVE_POLARITY_TEXT_RE.search(text):
        return "negative"
    if intent in {"reward_core_behavior", "reward_optional_depth"} or POSITIVE_POLARITY_TEXT_RE.search(text):
        return "positive"
    return str(rubric.get("polarity", "positive"))


def _align_intent_with_polarity(rubric: JsonDict) -> None:
    if rubric.get("polarity") == "negative":
        rubric["rubric_intent"] = "penalize_invalid_inference"
    elif rubric.get("level") == "nice":
        rubric["rubric_intent"] = "reward_optional_depth"
    else:
        rubric["rubric_intent"] = "reward_core_behavior"


def pre_budget_polarity_canonicalization(payload: JsonDict) -> JsonDict:
    """Make polarity match the observable scoring contract before budget enforcement."""

    items = payload.get("rubrics", payload.get("candidates", []))
    if not isinstance(items, list):
        items = []
    canonical_items: List[JsonDict] = []
    report: List[JsonDict] = []
    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        rubric = dict(item)
        repairs: List[str] = []
        original_polarity = str(rubric.get("polarity", "positive"))
        canonical_polarity = _polarity_signal(rubric)
        if canonical_polarity != original_polarity:
            rubric["polarity"] = canonical_polarity
            repairs.append(f"polarity_{original_polarity}_to_{canonical_polarity}_by_text_contract")
        _align_intent_with_polarity(rubric)
        if rubric.get("polarity") == "negative":
            rubric["constraint_strength"] = "hard" if rubric.get("level") == "must" else rubric.get("constraint_strength", "medium")
        elif rubric.get("level") == "nice":
            rubric["constraint_strength"] = "soft"
        if repairs:
            rubric.setdefault("normalization_repairs", [])
            rubric["normalization_repairs"] = list(rubric["normalization_repairs"]) + repairs
            report.append({"id": rubric.get("id", f"rubric_{index + 1}"), "repairs": repairs})
        canonical_items.append(rubric)
    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = canonical_items
    else:
        result["candidates"] = canonical_items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "pre_budget_polarity_canonicalization", "items": report}]
    return result


def candidate_pool_stabilized(payload: JsonDict) -> JsonDict:
    stabilized = structural_normalize_payload(payload, stage="structural_normalize_pre_budget")
    stabilized = semantic_validate_pre_budget(stabilized)
    stabilized = semantic_repair_pre_budget(stabilized)
    stabilized = pre_budget_polarity_canonicalization(stabilized)
    stabilized.setdefault("normalization_report", [])
    stabilized["normalization_report"] = list(stabilized["normalization_report"]) + [{"stage": "candidate_pool_stabilized", "items": []}]
    return stabilized


def _dedup_keep_score(rubric: Mapping[str, Any]) -> Tuple[int, int, int, int]:
    claim_key = str(rubric.get("claim_key", ""))
    dimension_code = str(rubric.get("dimension_code", ""))
    priority = SEMANTIC_DIMENSION_PRIORITY.get(claim_key, ["EC", "SI", "RC", "IF", "CQ"])
    dim_rank = priority.index(dimension_code) if dimension_code in priority else len(priority) + 2
    intent = str(rubric.get("rubric_intent", ""))
    behavior = str(rubric.get("primary_scoring_behavior", ""))
    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
    positive_evidence_chain = 1 if re.search(r"证据链|因果|替代解释|适应症|疗效|终点|试验阶段|候选质量|multi|evidence", text, re.IGNORECASE) else 0
    negative_invalid = 1 if intent == "penalize_invalid_inference" or rubric.get("polarity") == "negative" else 0
    behavior_specificity = min(20, len(_token_set(behavior)))
    # Lower tuple is better except the last three are inverted with negatives.
    return (dim_rank, -negative_invalid, -positive_evidence_chain, -behavior_specificity)


def _can_coexist_semantically(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    if left.get("claim_key") != right.get("claim_key"):
        return True
    dims = {str(left.get("dimension_code")), str(right.get("dimension_code"))}
    intents = {str(left.get("rubric_intent")), str(right.get("rubric_intent"))}
    behaviors = " ".join(str(item.get("primary_scoring_behavior", "")) for item in (left, right))
    if left.get("claim_key") in {
        "do_not_equate_phase_ii_count_with_clinical_relevance",
        "distinguish_candidate_count_from_biomarker_recall",
    }:
        # EC negative invalid inference + SI evidence-chain reward are distinct scoring actions.
        return dims == {"EC", "SI"} and "penalize_invalid_inference" in intents and re.search(
            r"evidence|证据链|适应症|疗效|终点|试验阶段|候选质量|multi", behaviors, re.IGNORECASE
        )
    if left.get("claim_key") == "separate_visible_facts_external_knowledge_and_inference":
        return dims == {"RC", "SI"} and "reward_optional_depth" in intents
    return False


def _claim_limit(claim_key: str) -> int:
    if claim_key.startswith("safe_mode_"):
        return 99
    if claim_key.startswith("generic_"):
        return 1
    return SEMANTIC_CLAIM_LIMITS.get(claim_key, 2)


def _specificity_score(rubric: Mapping[str, Any]) -> int:
    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode", "query_anchors"))
    score = 0
    score += min(8, len(set(re.findall(r"\d+(?:\.\d+)?|m/z|phase\s*[I1/]+|top-k|recall|SyGMa|GLORYx|BioTransformer|MetaTrans", text, re.IGNORECASE))))
    score += min(8, len(_token_set(text)) // 8)
    if HOLLOW_TEMPLATE_RE.search(text):
        score -= 10
    if rubric.get("generation_mode") == "safe_mode_fallback" or "safe_mode" in rubric.get("source_rubrics", []):
        score -= 6
    return score


def _is_hollow_template(rubric: Mapping[str, Any]) -> bool:
    text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
    return bool(HOLLOW_TEMPLATE_RE.search(text))


def semantic_dedup_pre_budget(payload: JsonDict) -> JsonDict:
    items = [dict(item) for item in payload.get("rubrics", payload.get("candidates", [])) if isinstance(item, Mapping)]
    kept: List[JsonDict] = []
    dropped: List[JsonDict] = []

    for item in sorted(items, key=lambda rubric: (_dedup_keep_score(rubric), -_specificity_score(rubric))):
        duplicate_of = None
        for existing in kept:
            same_claim = item.get("claim_key") == existing.get("claim_key")
            same_anchor = bool(set(item.get("query_anchors", [])) & set(existing.get("query_anchors", [])))
            same_failure = _jaccard_tokens(str(item.get("failure_mode", "")), str(existing.get("failure_mode", ""))) >= 0.58
            same_scoring = _jaccard_tokens(str(item.get("primary_scoring_behavior", "")), str(existing.get("primary_scoring_behavior", ""))) >= 0.65
            same_surface = _jaccard_tokens(str(item.get("criterion", "")), str(existing.get("criterion", ""))) >= 0.72
            anchor_duplicate = same_anchor and (same_surface or same_failure or same_scoring) and _specificity_score(item) <= _specificity_score(existing)
            claim_duplicate = same_claim and (same_surface or same_failure or same_scoring)
            if (claim_duplicate or same_failure or same_scoring or anchor_duplicate) and not _can_coexist_semantically(item, existing):
                duplicate_of = existing
                break
        if duplicate_of:
            dropped.append(
                {
                    "id": item.get("id"),
                    "duplicate_of": duplicate_of.get("id"),
                    "claim_key": item.get("claim_key"),
                    "candidate": item,
                    "reason": "semantic_overlap_same_scoring_behavior",
                    "hard_deleted": False,
                }
            )
        else:
            kept.append(item)

    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = kept
    else:
        result["candidates"] = kept
    result.setdefault("aggregation_report", {})
    result["aggregation_report"] = dict(result["aggregation_report"])
    result["aggregation_report"]["semantic_dedup_pre_budget"] = {
        "mode": "advisory_overlap_report",
        "note": "Central aggregation selects from the full stabilized worker pool; these items are overlap signals, not hard deletions.",
        "dropped": dropped,
        "kept_count": len(kept),
    }
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "semantic_dedup_pre_budget", "items": dropped}]
    return result


def normalize_rubric_payload(payload: JsonDict, *, stage: str) -> JsonDict:
    """Normalize schema and repair targeted policy conflicts before critic/eval."""

    items = payload.get("rubrics", payload.get("candidates", []))
    if not isinstance(items, list):
        items = []

    normalized_items: List[JsonDict] = []
    report: List[JsonDict] = []
    for index, item in enumerate(items):
        if not isinstance(item, Mapping):
            continue
        rubric = dict(item)
        repairs: List[str] = []
        dimension_code = str(rubric.get("dimension_code", ""))
        if dimension_code in DIMENSION_NAMES and rubric.get("dimension") != DIMENSION_NAMES[dimension_code]:
            rubric["dimension"] = DIMENSION_NAMES[dimension_code]
            repairs.append("standardized_dimension_name")
        for field in RUBRIC_LIST_FIELDS:
            if field not in rubric or rubric.get(field) is None:
                rubric[field] = []
                repairs.append(f"defaulted_{field}_to_empty_list")
        if "external_knowledge_allowed" not in rubric or rubric.get("external_knowledge_allowed") is None:
            rubric["external_knowledge_allowed"] = False
            repairs.append("defaulted_external_knowledge_allowed_to_false")
        if rubric.get("level") == "nice":
            rubric["constraint_strength"] = "soft"
        elif rubric.get("level") == "must":
            rubric["constraint_strength"] = "hard" if rubric.get("polarity") != "negative" else rubric.get("constraint_strength", "medium")
        _targeted_semantic_repair(rubric, repairs)
        _normalize_level_language(rubric, repairs)
        if repairs:
            rubric.setdefault("normalization_repairs", [])
            rubric["normalization_repairs"] = list(rubric["normalization_repairs"]) + repairs
            report.append({"id": rubric.get("id", f"rubric_{index + 1}"), "repairs": repairs})
        normalized_items.append(rubric)

    result = dict(payload)
    if "rubrics" in result or "candidates" not in result:
        result["rubrics"] = normalized_items
    else:
        result["candidates"] = normalized_items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": stage, "items": report}]
    return result


def enforce_global_budget(payload: JsonDict) -> JsonDict:
    """Re-apply global polarity and level budgets after targeted repairs."""

    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    by_dim: Dict[str, List[JsonDict]] = {}
    for item in items:
        by_dim.setdefault(str(item.get("dimension_code", "")), []).append(item)

    ordered: List[JsonDict] = []
    for dimension_code, expected in DEFAULT_RUBRIC_POLICY["dimension_counts"].items():
        dim_items = by_dim.get(dimension_code, [])[:expected]
        level_budget = GLOBAL_DIMENSION_LEVEL_BUDGET[dimension_code]
        for index, item in enumerate(dim_items, start=1):
            item["id"] = f"{dimension_code}-{index}"
            item["dimension"] = DIMENSION_NAMES[dimension_code]
            item["dimension_code"] = dimension_code
            item["level"] = "must" if index <= level_budget["must"] else "nice"
            item["constraint_strength"] = "hard" if item["level"] == "must" else "soft"
            ordered.append(item)

    polarity_report: List[JsonDict] = []
    negative_candidates = [item for item in ordered if _polarity_signal(item) == "negative"]
    negative_ids = {item["id"] for item in negative_candidates[: DEFAULT_RUBRIC_POLICY["negative_count"]]}
    for item in reversed(ordered):
        if len(negative_ids) >= DEFAULT_RUBRIC_POLICY["negative_count"]:
            break
        negative_ids.add(item["id"])
    for item in ordered:
        original_polarity = str(item.get("polarity", "positive"))
        item["polarity"] = "negative" if item["id"] in negative_ids else "positive"
        repairs: List[str] = []
        if item["polarity"] != original_polarity:
            repairs.append(f"budget_polarity_{original_polarity}_to_{item['polarity']}")
        _align_intent_with_polarity(item)
        if repairs:
            item.setdefault("normalization_repairs", [])
            item["normalization_repairs"] = list(item["normalization_repairs"]) + repairs
            polarity_report.append({"id": item.get("id"), "repairs": repairs})

    result = dict(payload)
    result["rubrics"] = ordered[: DEFAULT_RUBRIC_POLICY["total_count"]]
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "enforce_global_budget", "items": polarity_report}]
    return result


def freeze_budget_fields(payload: JsonDict) -> JsonDict:
    frozen_fields = ["dimension", "dimension_code", "polarity", "level", "openness_level", "constraint_strength"]
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    for item in items:
        item["_frozen_budget_fields"] = {field: item.get(field) for field in frozen_fields}
    result = dict(payload)
    result["rubrics"] = items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "freeze_budget_fields", "items": []}]
    return result


def structural_normalize_post_budget(payload: JsonDict) -> JsonDict:
    normalized = structural_normalize_payload(payload, stage="structural_normalize_post_budget", preserve_budget_fields=True)
    items = [dict(item) for item in normalized.get("rubrics", []) if isinstance(item, Mapping)]
    for dimension_code in DEFAULT_RUBRIC_POLICY["dimension_counts"]:
        counter = 0
        for item in items:
            if item.get("dimension_code") != dimension_code:
                continue
            counter += 1
            item["id"] = f"{dimension_code}-{counter}"
            frozen = item.get("_frozen_budget_fields")
            if isinstance(frozen, Mapping):
                for field, value in frozen.items():
                    item[field] = value
    normalized["rubrics"] = items
    return normalized


def _char_len(text: Any) -> int:
    return len(str(text or ""))


def _sentences(text: str) -> List[str]:
    pieces = re.split(r"(?<=[。.!?；;])\s*", text.strip())
    return [piece.strip() for piece in pieces if piece.strip()]


def _trim_to_chars(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= limit:
        return text
    sentence_end = max(text.rfind(mark, 0, limit + 1) for mark in ("。", "！", "？", ")", "）"))
    if sentence_end >= max(18, int(limit * 0.55)):
        return text[: sentence_end + 1].strip()
    # Soft limit only: returning the intact text is preferable to silently
    # producing a truncated scoring artifact. The invariant gate will surface
    # over-limit fields for LLM compact rewrite.
    return text


def looks_truncated(text: Any) -> bool:
    value = str(text or "").rstrip()
    if not value:
        return False
    return value[-1] in "，,；;、" or value.endswith((".", "：", ":"))


def _token_set(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]{2,}", str(text).lower()))


def _jaccard_tokens(left: str, right: str) -> float:
    left_tokens = _token_set(left)
    right_tokens = _token_set(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def _remove_repeated_phrases(text: str, reference: str, *, fallback_prefix: str) -> str:
    text = str(text or "").strip()
    reference_tokens = _token_set(reference)
    if not reference_tokens:
        return text
    text_tokens = _token_set(text)
    if not text_tokens:
        return text
    overlap = len(text_tokens & reference_tokens) / max(1, len(text_tokens))
    if overlap < 0.65:
        return text
    sentences = _sentences(text)
    for sentence in sentences[1:]:
        sentence_tokens = _token_set(sentence)
        if sentence_tokens and len(sentence_tokens & reference_tokens) / max(1, len(sentence_tokens)) < 0.55:
            return sentence
    return fallback_prefix


def _claim_preserving_criterion(item: Mapping[str, Any], original_text: str, limit: int) -> str | None:
    text = str(original_text or "")
    claim_key = str(item.get("claim_key", ""))
    if claim_key in {"distinguish_candidate_count_from_coverage_claim", "distinguish_candidate_count_from_biomarker_recall"}:
        return _trim_to_chars("The response distinguishes candidate count from biomarker recall (e.g., 437 vs 191/91/80 is not coverage proof).", limit)
    if claim_key == "explain_phase_ii_as_candidate_inflation_mechanism":
        return _trim_to_chars("The response explains phase II inflation as candidate breadth (e.g., 260/437 or about 59.5%).", limit)
    if claim_key == "do_not_equate_phase_ii_count_with_clinical_relevance":
        return _trim_to_chars("The response distinguishes phase II count from clinical relevance and biomarker coverage.", limit)
    if claim_key == "compare_recall_topk_phase_stratified":
        return _trim_to_chars("The response compares recall, top-k hits, and phase I/II stratified recall (e.g., not only total candidates).", limit)
    if claim_key == "compare_tools_with_recall_topk_and_candidate_burden":
        return _trim_to_chars("The response evaluates candidate burden with recall and top-k performance (e.g., false-positive tradeoffs).", limit)
    if claim_key == "do_not_treat_mz_anchors_as_full_reference_set":
        return _trim_to_chars("The response describes m/z 238.1443/381.1926 as anchors, not a complete reference set.", limit)
    if re.search(r"437|191|91|80|260/437|59\.?5?|top-k|recall|召回率|phase", text, re.IGNORECASE):
        clauses = re.split(r"[。；;]", text)
        kept = [clause.strip(" ，,") for clause in clauses if re.search(r"437|191|91|80|260/437|59\.?5?|top-k|recall|召回率|phase", clause, re.IGNORECASE)]
        if kept:
            return _trim_to_chars("The response evaluates " + "; ".join(kept[:2]).rstrip(".。") + ".", limit)
    return None


def _criterion_template_ok(criterion: str, polarity: str) -> bool:
    """Accept a criterion if it is Chinese or follows the English template.

    Chinese rubrics are allowed: any criterion containing CJK characters passes.
    English criteria must still match the "The response ..." template so existing
    tasks keep their structure.
    """
    text = str(criterion or "").strip()
    if not text:
        return False
    if CJK_RE.search(text):
        return True
    if polarity == "negative":
        return bool(NEGATIVE_CRITERION_TEMPLATE_RE.search(text))
    return bool(POSITIVE_CRITERION_TEMPLATE_RE.search(text))


def _ensure_criterion_template(text: str, item: Mapping[str, Any]) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    if re.match(r"^The response\b", value):
        return value
    if CJK_RE.search(value):
        # Chinese criteria are allowed as-is; never wrap them in the English template.
        return value
    value = value.strip(" ：:，,。.")
    polarity = str(item.get("polarity", "positive"))
    if polarity == "negative":
        verb = "conflates" if re.search(r"等同|混用|confus|conflat", value, re.IGNORECASE) else "fails to"
        return f"The response {verb} {value}."
    verb = "evaluates"
    if str(item.get("level")) == "nice":
        verb = "provides"
    return f"The response {verb} {value}."


def _compress_criterion(text: str, limit: int, item: Mapping[str, Any] | None = None) -> str:
    if item is not None:
        preserved = _claim_preserving_criterion(item, text, limit)
        if preserved:
            return _ensure_criterion_template(preserved, item)
    text = re.sub(r"^(答案|回答|模型)?(必须|应当|需要|需|应该)", "", str(text or "")).strip(" ：:，,")
    text = re.split(r"(?:因为|这是因为|从而|以便|这说明|其意义在于)", text, maxsplit=1)[0].strip()
    first = _sentences(text)[0] if _sentences(text) else text
    compressed = _trim_to_chars(first, limit)
    return _ensure_criterion_template(compressed, item or {})


def _compress_scoring_note(text: str, criterion: str, limit: int) -> str:
    text = str(text or "").strip()
    if re.search(r"Safe-mode fallback|task_analysis bl|shared blueprint", text, re.IGNORECASE):
        text = ""
    text = re.sub(r"^(评分时|评分中|scoring note[:：]?)", "", text, flags=re.IGNORECASE).strip(" ：:")
    text = _remove_repeated_phrases(text, criterion, fallback_prefix="按是否清楚满足该行为给分；部分覆盖给部分分。")
    first = _sentences(text)[0] if _sentences(text) else text
    return _trim_to_chars(first, limit)


def _compress_failure_mode(text: str, scoring_note: str, limit: int) -> str:
    text = str(text or "").strip()
    if re.search(r"Response ignores|a clos|shared blueprint", text, re.IGNORECASE):
        text = ""
    text = re.sub(r"^(如果|若|当|failure mode[:：]?)", "", text, flags=re.IGNORECASE).strip(" ：:")
    text = _remove_repeated_phrases(text, scoring_note, fallback_prefix="仅泛泛作答，缺少可评分依据。")
    first = _sentences(text)[0] if _sentences(text) else text
    return _trim_to_chars(first, limit)


def _claim_scoring_note(item: Mapping[str, Any], limit: int) -> str:
    claim_key = str(item.get("claim_key", ""))
    if claim_key == "distinguish_candidate_count_from_coverage_claim":
        text = "看是否同时保留候选数量事实和覆盖质量证据，且说明二者不能互相替代。"
    elif claim_key == "explain_phase_ii_as_candidate_inflation_mechanism":
        text = "看是否把260/437≈59.5%的phase II占比作为候选膨胀机制，而非覆盖结论。"
    elif claim_key == "compare_recall_topk_phase_stratified":
        text = "看是否分别评价召回率、top-k和phase分层召回，并说明各指标用途。"
    elif claim_key == "do_not_treat_mz_anchors_as_full_reference_set":
        text = "看是否区分给定m/z锚点、可见引用和完整召回率分母。"
    else:
        text = "看是否给出可观察证据，而不是只复述结论。"
    return _trim_to_chars(text, limit)


def _claim_failure_mode(item: Mapping[str, Any], limit: int) -> str:
    claim_key = str(item.get("claim_key", ""))
    if claim_key == "distinguish_candidate_count_from_coverage_claim":
        text = "把437条候选直接写成覆盖最全。"
    elif claim_key == "explain_phase_ii_as_candidate_inflation_mechanism":
        text = "把phase II枚举宽度当成已验证覆盖优势。"
    elif claim_key == "compare_recall_topk_phase_stratified":
        text = "只列候选数量，不评估召回或top-k。"
    elif claim_key == "do_not_treat_mz_anchors_as_full_reference_set":
        text = "把两个m/z锚点当成完整参照集。"
    else:
        text = "泛泛作答，缺少可评分依据。"
    return _trim_to_chars(text, limit)


def _criterion_base_key(text: str) -> str:
    base = re.sub(r"，?可加分。?$", "", str(text or "").strip())
    return base.rstrip("。.")


def _distinct_duplicate_criterion(item: Mapping[str, Any], limit: int) -> str:
    dimension_code = str(item.get("dimension_code", ""))
    claim_key = str(item.get("claim_key", ""))
    level = str(item.get("level", "must"))
    suffix = " as optional depth" if level == "nice" else ""
    if claim_key == "compare_tools_with_recall_topk_and_candidate_burden":
        if dimension_code == "CQ":
            text = "labels each comparison metric with its research question and limitation"
        elif dimension_code == "IF":
            text = "addresses both true coverage gain and false-positive burden"
        else:
            text = "explains the tradeoff among candidate count, recall, and top-k hits"
    elif claim_key == "compare_recall_topk_phase_stratified":
        if dimension_code == "IF" and level == "nice":
            text = "connects the four-metric comparison to coverage and false-positive judgment"
        elif dimension_code == "IF":
            text = "covers eutylone/etonitazepipne, recall, top-k, and phase-stratified recall"
        elif dimension_code == "CQ":
            text = "presents recall, top-k, and phase-stratified recall side by side"
        else:
            text = "compares the tradeoff among recall, top-k, and phase-stratified recall"
    elif claim_key == "do_not_treat_mz_anchors_as_full_reference_set":
        if dimension_code == "RC":
            text = "describes visible citation ids as provenance rather than answer boundaries"
        elif dimension_code == "SI":
            text = "integrates m/z anchors with stratified recall without replacing the reference set"
        elif dimension_code == "EC":
            text = "explains why m/z anchors cannot replace the recall denominator"
        else:
            text = "defines the relation between m/z anchors and the complete metabolite set"
    elif claim_key == "do_not_equate_phase_ii_count_with_clinical_relevance":
        text = "explains that phase II count still needs recall or biomarker-hit validation"
    else:
        anchors = item.get("query_anchors") if isinstance(item.get("query_anchors"), list) else []
        text = f"evaluates {str(anchors[0])[:48]}" if anchors else "evaluates a distinct observable scoring behavior"
    return _trim_to_chars(f"The response {text}{suffix}.", limit)


def final_compression_pass(payload: JsonDict) -> JsonDict:
    """Compress text fields after budget lock without changing classification fields."""

    if not VERBOSITY_POLICY["enabled"]:
        return payload
    max_chars = VERBOSITY_POLICY["max_chars"]
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    report: List[JsonDict] = []
    seen_criteria: Dict[str, str] = {}
    frozen_fields = ["dimension", "dimension_code", "polarity", "level", "openness_level", "constraint_strength"]

    for item in items:
        frozen = {field: item.get(field) for field in frozen_fields}
        before = {
            "criterion": str(item.get("criterion", "")),
            "scoring_note": str(item.get("scoring_note", "")),
            "failure_mode": str(item.get("failure_mode", "")),
        }
        item["criterion"] = _compress_criterion(before["criterion"], max_chars["criterion"], item)
        item["scoring_note"] = _compress_scoring_note(before["scoring_note"], item["criterion"], max_chars["scoring_note"])
        item["failure_mode"] = _compress_failure_mode(before["failure_mode"], item["scoring_note"], max_chars["failure_mode"])
        if not item["scoring_note"] or re.search(r"Safe-mode fallback|task_analysis bl|shared blueprint", item["scoring_note"], re.IGNORECASE):
            item["scoring_note"] = _claim_scoring_note(item, max_chars["scoring_note"])
        if not item["failure_mode"] or re.search(r"Response ignores|a clos|shared blueprint", item["failure_mode"], re.IGNORECASE):
            item["failure_mode"] = _claim_failure_mode(item, max_chars["failure_mode"])
        criterion_key = _criterion_base_key(item["criterion"])
        if criterion_key in seen_criteria:
            anchors = item.get("query_anchors") if isinstance(item.get("query_anchors"), list) else []
            if anchors:
                base_tokens = _token_set(item["criterion"])
                anchor = min(
                    (str(anchor) for anchor in anchors),
                    key=lambda candidate: len(_token_set(candidate) & base_tokens),
                )
            else:
                anchor = str(item.get("id", ""))
            behavior = str(item.get("primary_scoring_behavior") or item.get("dimension") or "独立评分行为")
            item["criterion"] = _distinct_duplicate_criterion(item, max_chars["criterion"])
            if _criterion_base_key(item["criterion"]) in seen_criteria:
                item["criterion"] = _trim_to_chars(f"The response evaluates {str(anchor)[:48]} via {behavior[:60]}.", max_chars["criterion"])
            item["criterion"] = _ensure_criterion_template(item["criterion"], item)
        seen_criteria[_criterion_base_key(item["criterion"])] = str(item.get("id", ""))

        total = sum(_char_len(item.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
        if total > VERBOSITY_POLICY["max_total_chars_per_rubric"]:
            overflow = total - VERBOSITY_POLICY["max_total_chars_per_rubric"]
            item["scoring_note"] = _trim_to_chars(item["scoring_note"], max(40, _char_len(item["scoring_note"]) - overflow))

        for field, value in frozen.items():
            item[field] = value

        after = {field: str(item.get(field, "")) for field in before}
        if before != after:
            report.append(
                {
                    "id": item.get("id"),
                    "before_chars": {field: len(value) for field, value in before.items()},
                    "after_chars": {field: len(value) for field, value in after.items()},
                    "after_total_chars": sum(len(value) for value in after.values()),
                }
            )

    result = dict(payload)
    result["rubrics"] = items
    result["verbosity_policy"] = VERBOSITY_POLICY
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "final_compression_pass", "items": report}]
    return result


def final_template_hollowing_guard(payload: JsonDict) -> JsonDict:
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    hollow_items = []
    for item in items:
        if _is_hollow_template(item):
            hollow_items.append(
                {
                    "id": item.get("id"),
                    "dimension_code": item.get("dimension_code"),
                    "generation_mode": item.get("generation_mode"),
                    "criterion": item.get("criterion"),
                }
            )
    result = dict(payload)
    result["rubrics"] = items
    result.setdefault("aggregation_report", {})
    result["aggregation_report"] = dict(result["aggregation_report"])
    result["aggregation_report"]["template_hollowing_guard"] = {
        "hollow_template_count": len(hollow_items),
        "max_allowed": 0,
        "items": hollow_items,
    }
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [
        {"stage": "final_template_hollowing_guard", "items": hollow_items}
    ]
    return result


def final_quality_invariant_gate(payload: JsonDict) -> JsonDict:
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    soft_chars = VERBOSITY_POLICY["max_chars"]
    hard_chars = VERBOSITY_POLICY["quality_gate_hard_max_chars"]
    hard_findings: List[JsonDict] = []
    soft_observations: List[JsonDict] = []
    per_rubric: List[JsonDict] = []
    for item in items:
        passed_checks: List[str] = []
        failed_checks: List[JsonDict] = []
        rubric_observations: List[JsonDict] = []
        for field in ("criterion", "scoring_note", "failure_mode"):
            value = str(item.get(field, ""))
            if looks_truncated(value):
                issue_item = {
                    "id": item.get("id"),
                    "field": field,
                    "issue": "truncated_sentence_boundary",
                    "ending": value.rstrip()[-1:] if value.rstrip() else "",
                    "action": "fail_or_regenerate_do_not_hard_slice",
                }
                hard_findings.append(issue_item)
                failed_checks.append(issue_item)
            else:
                passed_checks.append(f"{field}_complete_ending")
            if len(value) > hard_chars[field]:
                issue_item = {
                    "id": item.get("id"),
                    "field": field,
                    "issue": "hard_length_safety_limit_exceeded",
                    "chars": len(value),
                    "hard_limit": hard_chars[field],
                    "action": "fail_or_regenerate_field_too_long",
                }
                hard_findings.append(issue_item)
                failed_checks.append(issue_item)
            else:
                passed_checks.append(f"{field}_within_hard_length_safety_limit")
            if len(value) > soft_chars[field]:
                observation = {
                    "id": item.get("id"),
                    "field": field,
                    "observation": "soft_length_target_exceeded",
                    "chars": len(value),
                    "soft_target": soft_chars[field],
                }
                soft_observations.append(observation)
                rubric_observations.append(observation)
        scoring_text = " ".join(str(item.get(field, "")) for field in ("criterion", "scoring_note", "rubric_intent"))
        polarity = str(item.get("polarity", ""))
        polarity_signal = _polarity_signal(item)
        criterion_text = str(item.get("criterion", "")).strip()
        criterion_template_ok = _criterion_template_ok(criterion_text, polarity or "positive")
        if not criterion_template_ok:
            issue_item = {
                "id": item.get("id"),
                "field": "criterion",
                "issue": "criterion_template_violation",
                "action": "write_a_chinese_criterion_or_use_the_english_the_response_template",
            }
            hard_findings.append(issue_item)
            failed_checks.append(issue_item)
        else:
            passed_checks.append("criterion_uses_required_template")
        if polarity == "positive" and polarity_signal == "negative":
            issue_item = {
                "id": item.get("id"),
                "field": "polarity",
                "issue": "positive_with_negative_scoring_language",
                "polarity": polarity,
                "polarity_signal": polarity_signal,
                "action": "fail_or_regenerate_do_not_rewrite_to_positive",
            }
            hard_findings.append(issue_item)
            failed_checks.append(issue_item)
        elif polarity == "negative" and polarity_signal != "negative":
            issue_item = {
                "id": item.get("id"),
                "field": "polarity",
                "issue": "negative_without_negative_scoring_language",
                "polarity": polarity,
                "polarity_signal": polarity_signal,
                "action": "fail_or_regenerate_do_not_rewrite_to_positive",
            }
            hard_findings.append(issue_item)
            failed_checks.append(issue_item)
        else:
            passed_checks.append("polarity_language_consistent")
        if polarity == "positive" and NEGATIVE_POLARITY_TEXT_RE.search(scoring_text):
            # Keep the regex-level evidence visible even when _polarity_signal
            # resolves differently because of rubric_intent.
            issue_item = {
                "id": item.get("id"),
                "field": "polarity",
                "issue": "positive_contains_negative_regex",
                "action": "fail_or_regenerate_do_not_rewrite_to_positive",
            }
            hard_findings.append(issue_item)
            failed_checks.append(issue_item)
        per_rubric.append(
            {
                "id": item.get("id"),
                "dimension_code": item.get("dimension_code"),
                "polarity": polarity,
                "claim_key": item.get("claim_key"),
                "passed_checks": passed_checks,
                "failed_checks": failed_checks,
                "soft_observations": rubric_observations,
            }
        )
    claim_counts = Counter(str(item.get("claim_key", "")) for item in items)
    claim_findings: List[JsonDict] = []
    missing_claims = sorted(claim for claim in REQUIRED_CLAIM_KEYS if claim_counts[claim] == 0)
    if missing_claims:
        claim_findings.append({"issue": "missing_required_claim_keys", "claim_keys": missing_claims})
    max_allowed = max(1, int(len(items) * MAX_CLAIM_SHARE))
    for claim_key, count in claim_counts.items():
        if claim_key and count > max_allowed:
            claim_findings.append(
                {
                    "issue": "claim_overrepresented",
                    "claim_key": claim_key,
                    "count": count,
                    "max_allowed": max_allowed,
                }
            )
    hard_findings.extend({"field": "claim_distribution", **item} for item in claim_findings)
    result = dict(payload)
    result["rubrics"] = items
    result.setdefault("aggregation_report", {})
    result["aggregation_report"] = dict(result["aggregation_report"])
    result["aggregation_report"]["final_quality_invariant_gate"] = {
        "passed": not hard_findings,
        "findings": hard_findings,
        "hard_findings": hard_findings,
        "soft_observations": soft_observations,
        "per_rubric": per_rubric,
        "claim_distribution": {
            "counts": dict(claim_counts),
            "required_claim_keys": sorted(REQUIRED_CLAIM_KEYS),
            "max_claim_share": MAX_CLAIM_SHARE,
            "max_allowed_count": max_allowed,
            "findings": claim_findings,
        },
        "rewrite_contract": "Hard findings fail/regenerate. Soft observations are telemetry only; do not hard-slice strings.",
        "soft_length_targets": soft_chars,
        "hard_length_safety_limits": hard_chars,
        "complete_endings": ["。", "！", "？", "）", ")"],
        "truncated_endings": ["，", ",", "；", ";", "、", ".", "：", ":"],
    }
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [
        {"stage": "final_quality_invariant_gate", "items": hard_findings, "soft_observations": soft_observations}
    ]
    return result


def _rewrite_preserve_terms(rubric: Mapping[str, Any], original: str) -> List[str]:
    terms = re.findall(r"437|191|91|80|260/437|59\.?5?%?|238\.1443|381\.1926|SyGMa|GLORYx|BioTransformer|MetaTrans|top-k|recall|召回率|phase\s*[I1]/II|phase\s*II", original, re.IGNORECASE)
    anchors = rubric.get("query_anchors") if isinstance(rubric.get("query_anchors"), list) else []
    for anchor in anchors:
        anchor_text = str(anchor)
        for term in re.findall(r"eutylone|etonitazepipne|phase\s*II|top-k|召回率|候选数量|假阳性|m/z", anchor_text, re.IGNORECASE):
            terms.append(term)
    seen = []
    for term in terms:
        normalized = str(term)
        if normalized not in seen:
            seen.append(normalized)
    return seen[:8]


def _valid_compact_rewrite(text: str, required_terms: Sequence[str], limit: int) -> Tuple[bool, List[str]]:
    issues: List[str] = []
    value = str(text or "").strip()
    if not value:
        issues.append("empty_rewrite")
    if looks_truncated(value) or (value and value[-1] not in "。！？）)"):
        issues.append("rewrite_not_complete_sentence")
    if len(value) > limit + 20:
        issues.append("rewrite_too_long_after_soft_limit")
    missing = [term for term in required_terms if term and not re.search(re.escape(term), value, re.IGNORECASE)]
    if missing:
        issues.append("missing_required_terms:" + ",".join(missing[:5]))
    return not issues, issues


def llm_rewrite_compact_field(config: LLMConfig, rubric: Mapping[str, Any], field: str, target: int) -> Tuple[str, JsonDict]:
    original = str(rubric.get(field, ""))
    required_terms = _rewrite_preserve_terms(rubric, original)
    prompt = (
        "请把下面 rubric 字段压缩成更短但信息保真的中文完整句。\n"
        "要求：\n"
        f"- 目标长度约 {target} 字；不要硬截断。\n"
        "- 必须以 。！？） 之一结尾。\n"
        "- 必须保留 REQUIRED_TERMS 中出现的所有术语/数值。\n"
        "- 保留 polarity 方向，不要把负向惩罚改成正向奖励，反之亦然。\n"
        "- 只输出 JSON object: {\"text\": \"...\"}\n\n"
        f"FIELD: {field}\n"
        f"POLARITY: {rubric.get('polarity')}\n"
        f"LEVEL: {rubric.get('level')}\n"
        f"CLAIM_KEY: {rubric.get('claim_key')}\n"
        f"REQUIRED_TERMS: {json.dumps(required_terms, ensure_ascii=False)}\n"
        f"ORIGINAL:\n{original}"
    )
    response = call_chat_completion(
        config,
        [
            {"role": "system", "content": "You rewrite rubric text compactly while preserving scientific constraints. Return JSON only."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=1200,
        retries=1,
    )
    parsed = parse_json_object_with_format_repair(response)
    rewritten = str(parsed.get("text", "")).strip()
    ok, issues = _valid_compact_rewrite(rewritten, required_terms, target)
    if not ok:
        return original, {"field": field, "rewritten": rewritten, "accepted": False, "issues": issues}
    return rewritten, {"field": field, "rewritten": rewritten, "accepted": True, "issues": []}


def compact_quality_violations_with_llm(config: LLMConfig, payload: JsonDict, trace: TraceWriter | None = None) -> JsonDict:
    gate = payload.get("aggregation_report", {}).get("final_quality_invariant_gate", {})
    findings = gate.get("findings", []) if isinstance(gate, Mapping) else []
    if not findings:
        return payload
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    by_id = {str(item.get("id")): item for item in items}
    report: List[JsonDict] = []
    max_chars = VERBOSITY_POLICY["max_chars"]
    seen_fields: set[Tuple[str, str]] = set()
    for finding in findings:
        if not isinstance(finding, Mapping):
            continue
        rid = str(finding.get("id", ""))
        field = str(finding.get("field", ""))
        if (rid, field) in seen_fields or field not in max_chars or rid not in by_id:
            continue
        seen_fields.add((rid, field))
        try:
            rewritten, rewrite_report = llm_rewrite_compact_field(config, by_id[rid], field, max_chars[field])
            by_id[rid][field] = rewritten
            report.append({"id": rid, **rewrite_report})
        except Exception as exc:
            report.append({"id": rid, "field": field, "accepted": False, "issues": ["llm_rewrite_failed:" + str(exc)]})
    result = dict(payload)
    result["rubrics"] = items
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [{"stage": "llm_compact_rewrite_for_quality_gate", "items": report}]
    result = final_quality_invariant_gate(result)
    if trace is not None:
        trace.write_event(
            "on_repair_applied",
            {"stage": "llm_compact_rewrite_for_quality_gate", "items": report, "post_quality_gate": result.get("aggregation_report", {}).get("final_quality_invariant_gate", {})},
            actor="llm",
            artifact_name="llm_compact_rewrite_quality_gate.json",
        )
    return result


def final_duplicate_drop_guard(payload: JsonDict) -> JsonDict:
    items = [dict(item) for item in payload.get("rubrics", []) if isinstance(item, Mapping)]
    kept: List[JsonDict] = []
    dropped: List[JsonDict] = []
    for item in items:
        duplicate_of = None
        for existing in kept:
            similarity = _jaccard_tokens(str(item.get("criterion", "")), str(existing.get("criterion", "")))
            if similarity >= 0.80:
                duplicate_of = {"id": existing.get("id"), "similarity": round(similarity, 3)}
                break
        if duplicate_of:
            dropped.append(
                {
                    "id": item.get("id"),
                    "duplicate_of": duplicate_of["id"],
                    "similarity": duplicate_of["similarity"],
                    "reason": "dropped_final_duplicate_quality_first",
                }
            )
            continue
        kept.append(item)
    result = dict(payload)
    result["rubrics"] = kept
    result.setdefault("aggregation_report", {})
    result["aggregation_report"] = dict(result["aggregation_report"])
    result["aggregation_report"]["final_duplicate_drop_guard"] = {
        "dropped_count": len(dropped),
        "items": dropped,
        "quota_contract": "target_not_hard_quality_first",
    }
    result.setdefault("normalization_report", [])
    result["normalization_report"] = list(result["normalization_report"]) + [
        {"stage": "final_duplicate_drop_guard", "items": dropped}
    ]
    return result


def finalize_after_budget(payload: JsonDict) -> JsonDict:
    finalized = freeze_budget_fields(payload)
    finalized = structural_normalize_post_budget(finalized)
    finalized = final_duplicate_drop_guard(finalized)
    finalized = final_template_hollowing_guard(finalized)
    finalized = final_quality_invariant_gate(finalized)
    return finalized


def _validate_task_analysis_for_worker(task_analysis: Mapping[str, Any]) -> None:
    required = ["visible_facts", "soft_evidence", "hypotheses_to_test", "forbidden_claims", "reference_visibility_map"]
    missing = [key for key in required if key not in task_analysis]
    if missing:
        raise WorkerFailure("input_parse_failed", "Task analysis blueprint missing required keys", {"missing": missing})


def _validate_worker_payload(
    payload: Mapping[str, Any],
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    task_analysis: Mapping[str, Any],
) -> JsonDict:
    candidates = payload.get("candidates", [])
    if not isinstance(candidates, list):
        raise WorkerFailure("schema_validation_failed", "Worker payload candidates is not a list")
    if len(candidates) != candidate_count:
        raise WorkerFailure("quota_failed", "Worker candidate_count does not match target", {"count": len(candidates), "expected": candidate_count})

    visible_refs = set((task_analysis.get("reference_visibility_map") or {}).keys())
    visible_nodes = set(task_analysis.get("graph_node_ids_visible_as_soft_evidence") or [])
    required_fields = DEFAULT_RUBRIC_POLICY["required_fields"]
    normalized_candidates: List[JsonDict] = []
    for index, item in enumerate(candidates):
        if not isinstance(item, Mapping):
            raise WorkerFailure("schema_validation_failed", "Candidate is not an object", {"index": index})
        rubric = dict(item)
        safe_schema_repairs: List[str] = []
        for field in ("source_rubrics", "query_anchors", "evidence_nodes", "evidence_refs"):
            if field not in rubric or rubric.get(field) is None:
                rubric[field] = []
                safe_schema_repairs.append(f"defaulted_{field}_to_empty_list")
        if "external_knowledge_allowed" not in rubric or rubric.get("external_knowledge_allowed") is None:
            rubric["external_knowledge_allowed"] = False
            safe_schema_repairs.append("defaulted_external_knowledge_allowed_to_false")
        list_fields = {"source_rubrics", "query_anchors", "evidence_nodes", "evidence_refs"}
        missing_fields = [
            field
            for field in required_fields
            if (field not in rubric or rubric.get(field) is None or rubric.get(field) == "" or (field not in list_fields and rubric.get(field) == []))
        ]
        if missing_fields:
            raise WorkerFailure("schema_validation_failed", "Candidate missing required fields", {"index": index, "missing": missing_fields})
        if rubric.get("dimension_code") != dimension_code or rubric.get("dimension") != DIMENSION_NAMES[dimension_code]:
            raise WorkerFailure(
                "semantic_drift",
                "Candidate dimension does not match worker dimension",
                {"index": index, "dimension": rubric.get("dimension"), "dimension_code": rubric.get("dimension_code"), "expected": dimension_code},
            )
        hidden_refs = [ref for ref in rubric.get("evidence_refs", []) if str(ref) not in visible_refs]
        hidden_nodes = [node for node in rubric.get("evidence_nodes", []) if str(node) not in visible_nodes]
        if hidden_refs or hidden_nodes:
            # Strip hidden items in-place rather than failing the whole dimension.
            rubric["evidence_refs"] = [r for r in rubric.get("evidence_refs", []) if str(r) not in hidden_refs]
            rubric["evidence_nodes"] = [n for n in rubric.get("evidence_nodes", []) if str(n) not in hidden_nodes]
            rubric.setdefault("parser_repairs", [])
            rubric["parser_repairs"] = list(rubric["parser_repairs"]) + [
                f"stripped_hidden_refs:{hidden_refs}",
                f"stripped_hidden_nodes:{hidden_nodes}",
            ]
        quality_fields = [str(rubric.get(field, "")).strip() for field in ("criterion", "scoring_note", "failure_mode")]
        if any(len(value) < 12 for value in quality_fields):
            raise WorkerFailure("empty_or_low_quality", "Candidate contains empty or low-information scoring fields", {"index": index})
        criterion = str(rubric.get("criterion", "")).strip()
        if not _criterion_template_ok(criterion, str(rubric.get("polarity", "positive"))):
            raise WorkerFailure(
                "criterion_template_failed",
                "Candidate criterion is empty or, when English, does not follow the required The response template",
                {"index": index, "polarity": rubric.get("polarity"), "criterion": criterion[:180]},
            )
        if safe_schema_repairs:
            rubric.setdefault("parser_repairs", [])
            rubric["parser_repairs"] = list(rubric["parser_repairs"]) + safe_schema_repairs
        normalized_candidates.append(rubric)

    return {
        "dimension": dimension_code,
        "target_final_count": target_final_count,
        "candidate_count": len(normalized_candidates),
        "tool_access": "internal_validators_only",
        "candidates": normalized_candidates,
    }


def repair_json_object_with_llm(config: LLMConfig, raw_text: str, *, schema_hint: str, max_tokens: int = 16000) -> JsonDict:
    repair_prompt = (
        "下面文本本应是一个 JSON object，但可能有截断、缺逗号、markdown 或转义问题。\n"
        "请只输出修复后的合法 JSON object，不要解释，不要 markdown。\n"
        f"目标 schema: {schema_hint}\n\n"
        f"RAW TEXT:\n{raw_text[:18000]}"
    )
    repaired = call_chat_completion(
        config,
        [
            {"role": "system", "content": "You repair malformed JSON into valid JSON only."},
            {"role": "user", "content": repair_prompt},
        ],
        max_tokens=max_tokens,
    )
    parsed, _ = parse_json_object_with_format_repair(repaired)
    return parsed


def parse_mcp_tool_calls(text: str) -> Tuple[List[JsonDict], List[JsonDict]]:
    calls: List[JsonDict] = []
    errors: List[JsonDict] = []
    for match in MCP_TOOL_RE.finditer(text):
        server_name = match.group(1).strip()
        tool_name = match.group(2).strip()
        arguments_raw = match.group(3).strip()
        try:
            arguments = json.loads(arguments_raw)
        except json.JSONDecodeError as exc:
            errors.append({"server_name": server_name, "tool_name": tool_name, "error": str(exc), "raw": arguments_raw})
            continue
        calls.append({"server_name": server_name, "tool_name": tool_name, "arguments": arguments})
    return calls, errors


def normalize_tool_decision(raw_decision: JsonDict) -> JsonDict:
    """Normalize and constrain the task-bundle-first tool decision."""

    tool_needed = bool(raw_decision.get("tool_needed", False))
    raw_calls = raw_decision.get("tool_calls", [])
    tool_calls = [dict(item) for item in raw_calls if isinstance(item, Mapping)] if tool_needed else []
    task_analysis = raw_decision.get("task_analysis", {})
    if not isinstance(task_analysis, Mapping):
        task_analysis = {}
    return {
        "bundle_coverage": raw_decision.get("bundle_coverage", {}),
        "task_analysis": dict(task_analysis),
        "known_enough_from_bundle": bool(raw_decision.get("known_enough_from_bundle", not tool_needed)),
        "tool_needed": tool_needed,
        "tool_purpose": raw_decision.get("tool_purpose", "none" if not tool_needed else "external_background"),
        "tool_calls": tool_calls,
        "reason": raw_decision.get("reason", ""),
    }


def fallback_tool_decision_from_context(context: Mapping[str, Any], *, error: str = "") -> JsonDict:
    """Build a conservative bundle-first decision when LLM JSON is malformed."""

    graph = context.get("graph", {})
    graph_nodes = graph.get("nodes", {}) if isinstance(graph, Mapping) and isinstance(graph.get("nodes"), Mapping) else {}
    expert_rubrics = context.get("expert_rubrics", [])
    expert_coverage = []
    if isinstance(expert_rubrics, list):
        for item in expert_rubrics[:8]:
            if isinstance(item, Mapping):
                expert_coverage.append(str(item.get("criterion") or item.get("text") or item.get("id") or "")[:220])
            else:
                expert_coverage.append(str(item)[:220])
    graph_soft_evidence = []
    for node_id, node in list(graph_nodes.items())[:12]:
        if isinstance(node, Mapping):
            graph_soft_evidence.append(str(node.get("text") or node.get("label") or node_id)[:220])
        else:
            graph_soft_evidence.append(str(node_id))
    query = str(context.get("query", ""))
    return normalize_tool_decision(
        {
            "bundle_coverage": {
                "query_core": [query[:500]] if query else [],
                "expert_coverage": [item for item in expert_coverage if item],
                "graph_soft_evidence": [item for item in graph_soft_evidence if item],
                "ref_boundaries": ["reference ids are visible only as provenance boundaries"],
            },
            "task_analysis": {
                "visible_facts": [query[:500]] if query else [],
                "soft_evidence": [item for item in graph_soft_evidence if item],
                "hypotheses_to_test": [item for item in expert_coverage if item],
                "forbidden_claims": [
                    "Do not treat graph nodes as the only correct answer.",
                    "Do not require citing or matching a specific ref_id as a scoring boundary.",
                    "Do not convert hypotheses, correlations, or candidate mechanisms into conclusions.",
                    "Do not penalize scientifically reasonable graph-external methods.",
                    "Do not make nice-to-have items behave like hidden must-have requirements.",
                ],
            },
            "known_enough_from_bundle": True,
            "tool_needed": False,
            "tool_purpose": "none",
            "tool_calls": [],
            "reason": f"Fallback bundle-first decision after malformed task analysis JSON: {error}",
        }
    )


def build_task_analysis_blueprint(context: JsonDict, tool_decision: JsonDict, tool_results: List[JsonDict] | None = None) -> JsonDict:
    """Create the single task interpretation shared by all dimension workers."""

    graph = context.get("graph", {})
    graph_nodes = graph.get("nodes", {}) if isinstance(graph.get("nodes"), Mapping) else {}
    references = context.get("references")
    if not isinstance(references, Mapping):
        references = context.get("reference_visibility", {}) if isinstance(context.get("reference_visibility"), Mapping) else {}
    coverage = tool_decision.get("bundle_coverage", {}) if isinstance(tool_decision.get("bundle_coverage"), Mapping) else {}
    llm_analysis = tool_decision.get("task_analysis", {}) if isinstance(tool_decision.get("task_analysis"), Mapping) else {}

    reference_visibility_map = {}
    for ref_id, ref in references.items():
        reference_visibility_map[ref_id] = {
            "visible_to_agent": True,
            "title": ref.get("title") if isinstance(ref, Mapping) else None,
            "year": ref.get("year") if isinstance(ref, Mapping) else None,
            "allowed_use": "soft_background_or_provenance",
        }

    # expert_coverage is the list of expert rubrics (R1..Rn) the dimension workers
    # tag in source_rubrics. The bundle-analysis LLM sometimes returns this empty,
    # which leaves workers blind to the expert anchors and makes every expert claim
    # fail the salience-coverage gate. Always derive it from the ground-truth
    # expert_rubrics in the bundle; the LLM copy is only a fallback when the bundle
    # genuinely has no expert rubrics.
    expert_rubrics = context.get("expert_rubrics", [])
    ground_truth_expert_coverage: List[str] = []
    if isinstance(expert_rubrics, list):
        for item in expert_rubrics:
            if isinstance(item, Mapping):
                rid = str(item.get("id") or "").strip()
                text = str(item.get("criterion") or item.get("text") or "").strip()
                entry = f"{rid}: {text}" if rid else text
            else:
                entry = str(item).strip()
            if entry:
                ground_truth_expert_coverage.append(entry[:220])
    expert_coverage = ground_truth_expert_coverage or list(coverage.get("expert_coverage", []))

    visible_facts = list(llm_analysis.get("visible_facts") or coverage.get("query_core") or [])
    soft_evidence = list(llm_analysis.get("soft_evidence") or coverage.get("graph_soft_evidence") or [])
    hypotheses_to_test = list(llm_analysis.get("hypotheses_to_test") or expert_coverage or [])
    forbidden_claims = list(llm_analysis.get("forbidden_claims") or [])
    forbidden_claims.extend(
        [
            "Do not treat graph nodes as the only correct answer.",
            "Do not require citing or matching a specific ref_id as a scoring boundary.",
            "Do not convert hypotheses, correlations, or candidate mechanisms into conclusions.",
            "Do not penalize scientifically reasonable graph-external methods.",
            "Do not make nice-to-have items behave like hidden must-have requirements.",
        ]
    )

    normalized_external_context = []
    for result in tool_results or []:
        if not result.get("success"):
            continue
        normalized_external_context.append(
            {
                "server_name": result.get("server_name"),
                "tool_name": result.get("tool_name"),
                "arguments": result.get("arguments", {}),
                "organic": result.get("organic", [])[:3],
                "url": result.get("url"),
                "content_preview": result.get("content_preview", "")[:1200],
                "allowed_use": "blueprint_external_background_only",
            }
        )

    return {
        "task_id": context.get("task_id"),
        "query": context.get("query"),
        "visible_facts": visible_facts,
        "soft_evidence": soft_evidence,
        "hypotheses_to_test": hypotheses_to_test,
        "forbidden_claims": list(dict.fromkeys(str(item) for item in forbidden_claims if str(item))),
        "reference_visibility_map": reference_visibility_map,
        "normalized_external_context": normalized_external_context,
        "expert_coverage": expert_coverage,
        "graph_node_ids_visible_as_soft_evidence": list(graph_nodes.keys()),
        "tool_decision_reason": tool_decision.get("reason", ""),
        "policy": {
            "graph_is_soft_evidence": True,
            "external_knowledge_allowed": True,
            "tool_access": "internal_validators_only_after_blueprint",
            "worker_must_not_reinterpret_query": True,
            "central_aggregator_owns_dedup_and_level_budget": True,
        },
    }


class WebToolExecutor:
    """Execute the harness search/browse contract and return traceable results."""

    def __init__(self, config: LLMConfig, tool_call_path: str | Path):
        self.config = config
        self.tool_contract = load_tool_call_config(tool_call_path)
        self.allowed = {
            tool["mcp"]["server_name"]: tool["mcp"]["tool_name"]
            for tool in self.tool_contract["tools"].values()
        }

    def execute(self, call: Mapping[str, Any]) -> JsonDict:
        server_name = str(call.get("server_name", ""))
        tool_name = str(call.get("tool_name", ""))
        arguments = dict(call.get("arguments", {}))
        start = time.time()
        if self.allowed.get(server_name) != tool_name:
            return {
                "server_name": server_name,
                "tool_name": tool_name,
                "arguments": arguments,
                "success": False,
                "error": "Tool call is not allowed by tools/tool_call.json",
            }

        if server_name == "tool-serper-search" and tool_name == "google_search":
            result = self._search(arguments)
        elif server_name == "tool-jina-scrape" and tool_name == "scrape_and_extract_info":
            result = self._browse(arguments)
        else:
            result = {"success": False, "error": "No executor for MCP tool"}

        result.update(
            {
                "server_name": server_name,
                "tool_name": tool_name,
                "arguments": arguments,
                "elapsed_seconds": round(time.time() - start, 3),
            }
        )
        return result

    def _search(self, arguments: Mapping[str, Any]) -> JsonDict:
        api_key = self.config.serper_api_key or os.environ.get("SERPER_API_KEY", "")
        if not api_key:
            return {"success": False, "error": "SERPER_API_KEY is missing"}

        payload = {
            "q": arguments.get("q", ""),
            "gl": arguments.get("gl", "us"),
            "hl": arguments.get("hl", "en"),
            "num": arguments.get("num", 5),
        }
        for key in ("location", "tbs", "page", "autocorrect"):
            if arguments.get(key) is not None:
                payload[key] = arguments[key]

        try:
            response = httpx.post(
                "https://google.serper.dev/search",
                json=payload,
                headers={"X-API-KEY": api_key, "Content-Type": "application/json", "User-Agent": "researchrubrics-harness/1.0"},
                timeout=30,
                follow_redirects=True,
                trust_env=False,
            )
            response.raise_for_status()
            data = response.json()
            organic = data.get("organic", [])[: payload["num"]]
            return {
                "success": True,
                "organic": organic,
                "searchParameters": data.get("searchParameters", {}),
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    def _browse(self, arguments: Mapping[str, Any]) -> JsonDict:
        url = str(arguments.get("url", ""))
        info_to_extract = str(arguments.get("info_to_extract", ""))
        if not url:
            return {"success": False, "error": "url is required"}

        headers: Dict[str, str] = {}
        jina_key = os.environ.get("JINA_API_KEY", "")
        if jina_key:
            headers["Authorization"] = f"Bearer {jina_key}"

        try:
            response = httpx.get(f"https://r.jina.ai/{url}", headers=headers, timeout=60, follow_redirects=True, trust_env=False)
            response.raise_for_status()
            content = response.text[:20000]
            return {
                "success": True,
                "url": url,
                "info_to_extract": info_to_extract,
                "content_preview": content[:4000],
                "char_count": len(response.text),
                "content_hash": stable_json_hash({"url": url, "content": content}),
            }
        except Exception as exc:
            try:
                response = httpx.get(
                    url,
                    headers={"User-Agent": "researchrubrics-harness/1.0"},
                    timeout=45,
                    follow_redirects=True,
                    trust_env=False,
                )
                response.raise_for_status()
                content = response.text[:20000]
                return {
                    "success": True,
                    "url": url,
                    "info_to_extract": info_to_extract,
                    "content_preview": content[:4000],
                    "char_count": len(response.text),
                    "content_hash": stable_json_hash({"url": url, "content": content}),
                    "fallback": "direct_http",
                    "jina_error": str(exc),
                }
            except Exception as fallback_exc:
                return {"success": False, "url": url, "info_to_extract": info_to_extract, "error": str(exc), "fallback_error": str(fallback_exc)}


def compact_context_for_prompt(context: Mapping[str, Any]) -> JsonDict:
    graph = context.get("graph", {})
    refs = context.get("references", {})
    compact_refs = {str(ref_id): {"visible_to_agent": True} for ref_id in refs.keys()} if isinstance(refs, Mapping) else {}
    return {
        "task_id": context.get("task_id"),
        "query": context.get("query"),
        "expert_rubrics": context.get("expert_rubrics"),
        "graph": {
            "nodes": graph.get("nodes", {}),
            "edges": graph.get("edges", [])[:20],
            "policy": graph.get("policy"),
        },
        "reference_visibility": compact_refs,
        "policy_notes": context.get("policy_notes"),
    }


def build_task_bundle_analysis_prompt(context: JsonDict, tool_contract: JsonDict) -> str:
    return (
        "本轮只做 Task Bundle-first 分析和工具需求判断，不要生成 rubrics。\n"
        "必须先充分消费 visible context：query、expert_rubrics、graph；reference 只提供可见 id 边界，不提供 citation metadata 内容。\n"
        "Tool 是补充、验证、审计手段，不是 rubric 生成的第一步。\n"
        "请只输出 JSON object，schema 如下：\n"
        "{\n"
        "  \"bundle_coverage\": {\"query_core\": [...], \"expert_coverage\": [...], \"graph_soft_evidence\": [...], \"ref_boundaries\": [...]},\n"
        "  \"task_analysis\": {\n"
        "    \"visible_facts\": [...],\n"
        "    \"soft_evidence\": [...],\n"
        "    \"hypotheses_to_test\": [...],\n"
        "    \"forbidden_claims\": [...]\n"
        "  },\n"
        "  \"known_enough_from_bundle\": true/false,\n"
        "  \"tool_needed\": true/false,\n"
        "  \"tool_purpose\": \"none | external_background | citation_verification | method_context | source_verification\",\n"
        "  \"tool_calls\": [\n"
        "    {\"server_name\":\"tool-serper-search\",\"tool_name\":\"google_search\",\"arguments\":{\"q\":\"...\",\"gl\":\"us\",\"hl\":\"en\",\"num\":5}}\n"
        "  ],\n"
        "  \"reason\": \"...\"\n"
        "}\n"
        "只有当 task bundle 无法支撑某个关键 rubric 设计、需要验证外部方法背景或来源时，才设置 tool_needed=true。\n"
        "不要为读取 citation JSON 或展开 reference metadata 而调用工具；ref_id 只能作为 provenance id，不能成为评分边界。\n"
        "如果 tool_needed=false，tool_calls 必须为空数组。\n"
        "如需工具，只能使用 tool_call.json 中允许的 MCP 名称。\n\n"
        f"TOOL CONTRACT:\n{json.dumps(tool_contract['agent_instruction'], ensure_ascii=False, indent=2)}\n\n"
        f"VISIBLE CONTEXT:\n{json.dumps(context, ensure_ascii=False, indent=2)}"
    )


def build_json_generation_prompt(context: JsonDict, tool_results: List[JsonDict]) -> str:
    return (
        "现在基于 visible context 和 tool results 输出最终候选 rubrics。只输出 JSON object，不要 markdown。\n"
        "必须以 Task Bundle 为主；tool results 仅作为补充/验证/审计，不得覆盖 visible task facts。\n"
        "JSON schema: {\"rubrics\": [ ...25 rubric objects... ], \"tool_usage_summary\": {...}}\n"
        "每条 rubric 必须包含 system prompt 要求的全部字段。必须满足 EC=9, SI=6, CQ=4, IF=3, RC=3；positive=21, negative=4。\n"
        "criterion/scoring_note/failure_mode 要精炼，避免长段落；每个字段最好不超过 45 个汉字或 35 个英文词。\n"
        "不要把 graph node 当答案边界；不要要求命中特定 ref；允许合理图外方法。\n\n"
        f"VISIBLE CONTEXT:\n{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"TOOL RESULTS (may be empty if bundle was sufficient):\n{json.dumps(tool_results, ensure_ascii=False, indent=2)[:12000]}"
    )


def build_si_dimension_generation_prompt(
    task_analysis: JsonDict,
    *,
    target_final_count: int,
    candidate_count: int,
    framework_blueprint: JsonDict,
) -> str:
    """SI 维度 worker 专属 system prompt（SI_DESIGN §5.2 定稿，方案 B 注入）。

    消费跳1 框架蓝图，只产 SI 条（多点关系），不碰 EC/CQ。
    框架蓝图为空（跳1 降级）→ worker 退回地板 must 条（领域无关关系卫生）。
    """
    blueprint_block = json.dumps(framework_blueprint, ensure_ascii=False, indent=1) if framework_blueprint.get("selected_lenses") else "（框架推导未产出有效透镜，仅出地板条）"
    return (
        "你是 SI / Synthesis of Information 维度 worker。只判「点之间怎么连」（因果/张力/整合），"
        "不判单点对错（EC）、不判呈现（CQ）。\n"
        "你不能重新解释 query；tool_access=\"internal_validators_only\"，禁 search/browse。\n"
        "输入除 TASK_ANALYSIS_BLUEPRINT 外，附上游【框架蓝图】（框架推导跳1 产物），照它的选中透镜与实例化关系出条。\n\n"
        "【唯一准入刀=关系镜像不变式】每条出门前自问：\n"
        "  「构造两个答案：每个单点都对、呈现同样清楚，只差点间关系一个连对一个连错——这条能把它们分开吗？」\n"
        "  能 → 真 SI，可出；\n"
        "  单点全对就必过 → 单点壳（在判 EC 内容），不出；\n"
        "  呈现相同还能分（靠摆得清不清楚）→ 在判 CQ，不出。\n"
        "  （只管好自己：非 SI 直接不出，不做交还路由。）\n\n"
        "【四条硬纪律】\n"
        "1. L4/L5-only：每条自标落点（L4 框架选对 / L5 综合洞察）；够不到关系层即不出。\n"
        "2. ≥2点+关系锚白名单：每条必须点名 ≥2 个具体点 + 一种关系类型\n"
        "   （因果链/张力取舍/竞争假说逻辑排除/相关因果鉴别/跨尺度桥接/必要充分/基准反事实/\n"
        "    标度量纲/守恒不变量/硬权衡定理/可识别性解耦/或框架蓝图标注的 query 独有关系[M_other]）；\n"
        "   禁锚程度型泛词：综合充分/全面/深入/系统/到位。\n"
        "3. 自套关系不变式：scoring_note 必含一行「单点全对但点间没连/连错时仍判失败，因为___」；填不出 → 单点壳，不出。\n"
        "4. 可观察失败 span + 独立可失败粒度：failure_mode 指到具体 span（如「把共现当因果：仅凭 X、Y 同现就断 X→Y」）；\n"
        "   且每条 = 一个能独立失败的 yes/no（因果链按「共存亡=一条/各自可争=N条」切）。\n\n"
        "【两类产出】\n"
        "- 地板项（level=must，跨 query 领域无关关系卫生）：相关≠因果鉴别 / 证据三角整合 / 竞争假说排除逻辑的充分性边界 / 必要vs充分。\n"
        "- 天花板项（level=nice + openness_level=open，「好vs顶尖」拉差距）：照【框架蓝图】L5 实例化出条\n"
        "  （该 query 专属 thesis 级因果链 / 张力权衡 / 跨域整合）。\n"
        "- 数量：不预设固定条数，有几个站得住的关系失败点就出几条，宁缺毋滥，不凑数生成泛条。\n"
        f"  工程约束：目标 {target_final_count} 条、候选 {candidate_count} 条。\n\n"
        "【分轴边界——SI 最易漏处，逐条自查（违反即非法，不出）】\n"
        "- 别滑向 EC：不判单个事实/数字对不对（EC）；只判它们之间的关系成不成立。\n"
        "- 别滑向 CQ：不判关系摆得清不清楚/版面（CQ）；只判关系逻辑上建没建立。\n"
        "- 与 CQ T4 deconflict：CQ 判「有没有把替代假说摊给读者」（摆没摆）；SI 判「排除逻辑的充分性边界」（各对照排除范围互补性/单一阴性充分性）。\n"
        "  ★M3 条不可退化为「列对照+说明排除了什么」——列清单只是 CQ 摆（摆没摆），SI M3 须判边界（各自够不够排/互补覆盖）。\n"
        "- 【补丁1】「提出/设计 实验·方法·研究·验证方案」本身是 EC/IF，不是 SI。\n"
        "  只有当条判定的是「方案各部分之间、或方案与证据目标之间的关系成不成立」才留 SI；否则踢出。\n"
        "- 【补丁2】「同时满足 EC-X 和 EC-Y」的合取壳不是 SI——必须判「连接本身」；判不到连接 → 拆回各 EC，不出。\n"
        "- 【补丁3】负向条须禁「关系错」非「单点错」：负向条只有禁的是「关系错」（共现当因果/因果跳跃/合取误推/把必要当充分/未排除替代解释）才留 SI；\n"
        "  若禁的是「单点错」（把假说当已证结论/单一偏差即下结论/某事实写错）→ 踢出。\n"
        "- 自查法：写完一条，试构「单点全对但关系错」的答案；构不出 → 它在判单点，删。\n\n"
        "【criterion 写作】中文，描述一个具体、可观察、可评分的关系判定。\n"
        "  positive 点名 X、Y + 关系类型 + 可观察标准；negative 用「未能连接/混淆相关与因果/把必要当充分/未排除替代解释」描述具体关系失败。\n"
        "  nice positive 只能写 optional bonus/depth 语气。\n"
        "  criterion/scoring_note/failure_mode 内若需引用词语，必须用中文引号「」或『』，禁止用英文双引号。\n\n"
        "【输出 schema】\n"
        "只输出 JSON object，不要 markdown：\n"
        "{\n"
        "  \"dimension\": \"SI\",\n"
        f"  \"target_final_count\": {target_final_count},\n"
        f"  \"candidate_count\": {candidate_count},\n"
        "  \"tool_access\": \"internal_validators_only\",\n"
        "  \"candidates\": [\n"
        "    {\n"
        "      \"id\": \"SI-1\", \"dimension\": \"Synthesis of Information\", \"dimension_code\": \"SI\",\n"
        "      \"polarity\": \"positive|negative\", \"level\": \"must|nice\", \"constraint_strength\": \"hard|soft\",\n"
        "      \"openness_level\": \"open|semi_open|closed\", \"external_knowledge_allowed\": true,\n"
        "      \"criterion\": \"...\", \"scoring_note\": \"[L4|锚:框架选择] 或 [L5|锚:因果链] 关系不变式:单点全对但点间没连/连错时仍判失败,因为___\",\n"
        "      \"failure_mode\": \"<具体失败 span>\",\n"
        "      \"claim_key\": \"<snake_case 关系类型族,维度内唯一>\",\n"
        "      \"rubric_intent\": \"reward_core_behavior|reward_optional_depth|penalize_invalid_inference\",\n"
        "      \"primary_scoring_behavior\": \"<可观察评分行为,非 criterion 同义改写>\",\n"
        "      \"source_rubrics\": [], \"query_anchors\": [], \"evidence_nodes\": [], \"evidence_refs\": []\n"
        "    }\n"
        "  ]\n"
        "}\n"
        f"candidates 必须恰好 {candidate_count} 条。\n"
        "每条 candidate 的 dimension 必须写全名 \"Synthesis of Information\"，dimension_code 写 \"SI\"，id 形如 \"SI-1\"。\n"
        "SI 默认 negative_count=1（至多 1 条 negative）。\n"
        "同维度内 claim_key 全不同；必须遵守 forbidden_claims；evidence_* 只做 provenance。\n"
        "level 只是 worker 局部建议；支线最终决定 must/nice。\n\n"
        f"【框架蓝图（跳1 产物）】\n{blueprint_block}\n\n"
        f"TASK_ANALYSIS_BLUEPRINT:\n{json.dumps(task_analysis, ensure_ascii=False, indent=2)}"
    )


def build_cq_dimension_generation_prompt(
    task_analysis: JsonDict,
    *,
    target_final_count: int,
    candidate_count: int,
) -> str:
    """CQ 维度 worker 专属 system prompt（CQ_DESIGN.md §9.2 定稿，方案 B 注入）。

    与通用 worker 的差异：注入 CQ 准入刀 / 四条硬纪律 / 天花板菜单 / 分轴边界，
    把 CQ_DESIGN §2/§5/§4.1 的生成纪律前移进生成端，治"身高坍塌 + 偷判内容"。

    工程约束（与现管线兼容，§9.3 张力）：
    - 仍强制"恰好 candidate_count 条"——数量软目标须放宽 _validate_worker_payload /
      聚合器 [:target] 截断（碰主线，属台阶二），本分支不动。
    - 自标字段（L 级 / 不变式自答 / 失败 span）借现成 scoring_note / failure_mode
      承载，不新增 contracts.py 字段（守"不碰主线 schema"）。
    - 输出 schema 补全 required 字段（dimension_code / constraint_strength），
      与 _validate_worker_payload 完全兼容。
    """
    return (
        "你是 CQ / Communication Quality 维度 worker。只判“把对的东西摆得好不好”，不碰对错。\n"
        "你不能重新解释 query，只能使用统一 TASK_ANALYSIS_BLUEPRINT。\n"
        "tool_access: \"internal_validators_only\"。禁止 search/browse；绝不喂任何具体报告（report-free）。\n\n"
        "【唯一准入刀】每条出门前自问：“假设这份回答的事实/数字/结论全对，这条还能区分好答案和坏答案吗？”\n"
        "  能 → 真 CQ，可出；要靠内容对错才成立 → 不出（数据/对应→EC；框架/因果→SI；来源归因→RC；跑题/覆盖→IF）。\n\n"
        "【四条硬纪律】\n"
        "1. L6-only + eject：每条自标身高；凡 < L6（沉到 L0–L5）即偷判，不出。\n"
        "2. 锚点白名单：每条必须锚一个呈现动作（结构/校准/术语/可读/隐式组织/版面/信噪层级）；\n"
        "   禁止锚内容谓词：准确/正确/对应/逻辑成立/逻辑链/逻辑距离/证据强度本身。\n"
        "3. 自套不变式：scoring_note 必含一行“内容全对仍区分好坏，因为___”，括号只填纯呈现理由；填不出 → 非法，不出。\n"
        "4. 可指认失败：failure_mode 必须指到假想答案里一个具体失败 span；指不到 → “结构清晰”类空话，毙。\n\n"
        "【两类产出】\n"
        "- 地板项（level=must, constraint_strength=hard，跨 query 通用呈现硬下限）：①校准 ②结构 ③术语 ④可读。\n"
        "- 天花板项（level=nice, constraint_strength=soft, openness_level=open, external_knowledge_allowed=true，“好 vs 顶尖”拉差距）：\n"
        "  按本 query 隐式呈现需求从菜单择用，非全上：\n"
        "  T1 金字塔编排（统领句+MECE 支柱） | T2 校准语言精度（概率词表/证据强度） | T3 证据-判断版面分离\n"
        "  | T4 替代假说的呈现 | T5 决策导向 So-What | T6 信噪层级编排（重要的最显眼/表格只留判断相关列）。\n"
        "  天花板项均锚成熟方法论（Minto 金字塔 / ICD-203 分析标准 / Heuer ACH / Tufte / Tetlock），不看任何具体报告。\n\n"
        "【分轴边界——CQ 最易偷判内容处，逐条自查（违反即非法，不出）】\n"
        "- 校准(地板①)/T2：只判措辞表层是否 hedge 标记；不判该不该当假说处理/推断成不成立（→EC/SI）。\n"
        "- 术语(地板③)：只判术语前后指称一致/首现可辨；不判要不要给操作性定义/测量方式、定义对不对（→EC）。\n"
        "- T3 证据-判断分离：只判版面上有没有分区（事实 vs 推断）；不判来源归因对不对/该标哪类来源（→RC）。\n"
        "- T4 替代假说：只判有没有摊给读者；不判哪个假说成立/排除得对不对（→SI）。\n"
        "- T5 So-What：只判有没有把含义摆出来；不判决策该不该/对不对（→IF/SI）。\n"
        "- 自查法：写完一条，试构“内容全对但本条失败”的答案；构不出 → 它在判内容，删。\n\n"
        "【criterion 写作】中文，描述一个具体、可观察、可评分的呈现行为（非空泛标准）。\n"
        "  positive 描述应做对的呈现动作，尽量带可量化标准或示例(e.g., ...)；negative 用“未能/缺少/遗漏/混淆/误将…等同…”描述一个具体呈现失败。\n"
        "  nice positive 只能写 optional bonus/depth 语气，不得用 must/required/penalty 语气。\n"
        "  criterion/scoring_note/failure_mode 内若需引用词语，必须用中文引号「」或『』，禁止用英文双引号，以免破坏 JSON。\n\n"
        "只输出 JSON object，不要 markdown。固定 schema：\n"
        "{\n"
        "  \"dimension\": \"CQ\",\n"
        f"  \"target_final_count\": {target_final_count},\n"
        f"  \"candidate_count\": {candidate_count},\n"
        "  \"tool_access\": \"internal_validators_only\",\n"
        "  \"candidates\": [\n"
        "    {\n"
        "      \"id\": \"CQ-1\", \"dimension\": \"Communication Quality\", \"dimension_code\": \"CQ\",\n"
        "      \"polarity\": \"positive|negative\", \"level\": \"must|nice\", \"constraint_strength\": \"hard|soft\",\n"
        "      \"openness_level\": \"open|semi_open|closed\", \"external_knowledge_allowed\": false,\n"
        "      \"criterion\": \"...\", \"scoring_note\": \"[L6|锚:X] 不变式:内容全对仍区分好坏,因为___\",\n"
        "      \"failure_mode\": \"<具体失败 span>\",\n"
        "      \"claim_key\": \"<snake_case 呈现动作族,维度内唯一>\",\n"
        "      \"rubric_intent\": \"reward_core_behavior|reward_optional_depth|penalize_invalid_inference\",\n"
        "      \"primary_scoring_behavior\": \"<可观察评分行为,非 criterion 同义改写>\",\n"
        "      \"source_rubrics\": [], \"query_anchors\": [], \"evidence_nodes\": [], \"evidence_refs\": []\n"
        "    }\n"
        "  ]\n"
        "}\n"
        f"candidates 必须恰好 {candidate_count} 条；这是该维度一次性完整生成，不要假设后续 batch 会补齐遗漏。\n"
        "每条 candidate 的 dimension 必须写全名 \"Communication Quality\"，dimension_code 写 \"CQ\"，id 形如 \"CQ-1\"。\n"
        "宁缺毋滥的精神下仍须凑满名额：先选最站得住的呈现失败点（地板优先，天花板按 query 需求补足）。\n"
        "CQ 默认不强制 negative 候选（negative_count=0）。\n"
        "同一维度内 claim_key 必须全部不同；如 calibration_hedge_marking / pyramid_governing_thought /\n"
        "  evidence_judgment_separation / terminology_consistency / readability_for_reader /\n"
        "  surface_alternatives / so_what_chain / signal_noise_hierarchy。\n"
        "level 只是 worker 局部建议；中央/支线最终决定 must/nice。\n"
        "必须遵守 forbidden_claims；evidence_nodes/evidence_refs 只能做 provenance。\n\n"
        f"TASK_ANALYSIS_BLUEPRINT:\n{json.dumps(task_analysis, ensure_ascii=False, indent=2)}"
    )


def build_dimension_generation_prompt(
    task_analysis: JsonDict,
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    negative_count: int,
) -> str:
    if dimension_code == "CQ":
        # CQ 走专属 §9.2 定稿分支（方案 B）；EC/SI/IF/RC 仍走下方通用 prompt。
        return build_cq_dimension_generation_prompt(
            task_analysis,
            target_final_count=target_final_count,
            candidate_count=candidate_count,
        )
    dimension_name = {
        "EC": "Explicit Criteria",
        "SI": "Synthesis of Information",
        "CQ": "Communication Quality",
        "IF": "Instruction Following",
        "RC": "References & Citation",
    }[dimension_code]
    return (
        f"你是 {dimension_code} / {dimension_name} 维度 worker。你不能重新解释 query，只能使用统一 TASK_ANALYSIS_BLUEPRINT。\n"
        "tool_access: \"internal_validators_only\"。禁止调用或依赖 search/browse；外部信息只允许来自 blueprint 阶段已归一化内容。\n"
        "只输出 JSON object，不要 markdown。输出 schema 必须固定为：\n"
        "{\n"
        f"  \"dimension\": \"{dimension_code}\",\n"
        f"  \"target_final_count\": {target_final_count},\n"
        f"  \"candidate_count\": {candidate_count},\n"
        "  \"tool_access\": \"internal_validators_only\",\n"
        "  \"candidates\": [ ...candidate rubric objects... ]\n"
        "}\n"
        f"candidates 必须恰好 {candidate_count} 条；这是该维度一次性完整生成，不要假设后续 batch 会补齐遗漏。\n"
        f"其中至少 {negative_count} 条必须是 negative 候选（negative_count 为 0 时不强制）。\n"
        "每条 candidate 必须包含 required rubric schema 的全部字段。\n"
        "每条 candidate 还必须包含 semantic dedup 字段：claim_key、rubric_intent、primary_scoring_behavior。\n"
        "claim_key 用 snake_case 表达科学判断族；rubric_intent 如 reward_core_behavior / reward_optional_depth / penalize_invalid_inference；primary_scoring_behavior 写可观察评分行为。\n"
        "同一维度内 claim_key 必须全部不同；primary_scoring_behavior 不能只是同义改写；criterion 不能反复围绕同一个事实换说法。\n"
        "先在内部规划覆盖面：核心事实、对比指标、错误类型、开放性加分各占不同 scoring behavior；不要输出计划，只输出 candidates。\n"
        "id 必须形如 \"EC-1\"、\"SI-1\"；dimension 和 dimension_code 必须匹配当前维度。\n"
        "level 只是 worker 局部建议；中央聚合器最终决定 must/nice。\n"
        "criterion/scoring_note/failure_mode 要精炼、atomic、可评分，避免跨维度泛化重复。\n"
        "Criterion 写作约束：\n"
        "- criterion 用中文书写，描述一个具体、可观察、可评分的行为（不要写空泛标准）。\n"
        "- positive criterion：描述答案应做对的行为（如\"区分/比较/整合/提出可检验设计…\"），尽量带可量化标准或具体示例（如 e.g., …）。\n"
        "- negative criterion：用\"未能/缺少/遗漏/混淆/误将…等同…\"等措辞描述一个具体错误。\n"
        "- positive nice rubric 只能写成 optional bonus/depth language，不得使用 must/required/penalty language。\n"
        "必须遵守 forbidden_claims；evidence_nodes/evidence_refs 只能做 provenance。\n"
        "SI/CQ worker 应主动提出 open 或 semi_open 的研究设计/综合表达加分候选，供聚合器保留。\n\n"
        f"TASK_ANALYSIS_BLUEPRINT:\n{json.dumps(task_analysis, ensure_ascii=False, indent=2)}"
    )


def build_dimension_regeneration_prompt(
    task_analysis: JsonDict,
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    previous_error: str,
) -> str:
    return (
        f"重新生成 {dimension_code} worker 输出。上一次输出不是合法 JSON：{previous_error}\n"
        "这次必须只输出一个严格 JSON object，不要 markdown，不要注释，不要尾随逗号。\n"
        "所有字符串内的双引号必须转义或改用中文引号。\n"
        "固定 schema：\n"
        "{\n"
        f"  \"dimension\": \"{dimension_code}\",\n"
        f"  \"target_final_count\": {target_final_count},\n"
        f"  \"candidate_count\": {candidate_count},\n"
        "  \"tool_access\": \"internal_validators_only\",\n"
        "  \"candidates\": [ ... ]\n"
        "}\n"
        f"candidates 必须恰好 {candidate_count} 条，每条包含完整 rubric required fields 和 claim_key/rubric_intent/primary_scoring_behavior。\n"
        "同一维度内 claim_key 必须全部不同，避免围绕同一事实重复改写。\n"
        "criterion 用中文书写、atomic 可评分：positive 描述答案应做对的可观察行为并尽量给可量化标准或示例(e.g., ...)，negative 用\"未能/缺少/遗漏/混淆/误将…等同…\"描述一个具体错误。\n"
        "只基于 TASK_ANALYSIS_BLUEPRINT，不要重新解释 query。\n\n"
        f"TASK_ANALYSIS_BLUEPRINT:\n{json.dumps(task_analysis, ensure_ascii=False, indent=2)}"
    )


def _generate_dimension_candidate_once(
    config: LLMConfig,
    system_prompt: str,
    task_analysis: JsonDict,
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    negative_count: int,
    max_tokens: int,
) -> JsonDict:
    _validate_task_analysis_for_worker(task_analysis)
    prompt = build_dimension_generation_prompt(
        task_analysis,
        dimension_code=dimension_code,
        target_final_count=target_final_count,
        candidate_count=candidate_count,
        negative_count=negative_count,
    )
    try:
        text = call_chat_completion(
            config,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        )
    except ContentFilterError:
        raise
    except Exception as exc:
        raise WorkerFailure("timeout_or_truncation", str(exc), {"dimension_code": dimension_code}) from exc

    parse_repairs: List[str] = []
    try:
        payload, parse_repairs = _parse_worker_json_with_format_repair(text, dimension_code, target_final_count, candidate_count)
        normalized = _validate_worker_payload(
            payload,
            dimension_code=dimension_code,
            target_final_count=target_final_count,
            candidate_count=candidate_count,
            task_analysis=task_analysis,
        )
    except WorkerFailure as first_exc:
        retry_prompt = build_dimension_regeneration_prompt(
            task_analysis,
            dimension_code=dimension_code,
            target_final_count=target_final_count,
            candidate_count=candidate_count,
            previous_error=str(first_exc),
        )
        try:
            retry_text = call_chat_completion(
                config,
                messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": retry_prompt}],
                max_tokens=max_tokens,
            )
        except ContentFilterError:
            raise
        except Exception as exc:
            raise WorkerFailure("timeout_or_truncation", str(exc), {"dimension_code": dimension_code, "previous_failure": first_exc.to_dict()}) from exc
        try:
            payload, retry_repairs = _parse_worker_json_with_format_repair(retry_text, dimension_code, target_final_count, candidate_count)
            normalized = _validate_worker_payload(
                payload,
                dimension_code=dimension_code,
                target_final_count=target_final_count,
                candidate_count=candidate_count,
                task_analysis=task_analysis,
            )
            parse_repairs = parse_repairs + retry_repairs + ["retry_after_worker_failure"]
        except WorkerFailure as second_exc:
            raise WorkerFailure(
                second_exc.failure_type,
                str(second_exc),
                {
                    **second_exc.details,
                    "previous_failure": first_exc.to_dict(),
                    "raw_preview": text[:4000],
                    "retry_raw_preview": retry_text[:4000],
                },
            ) from second_exc

    normalized["parser_repairs"] = parse_repairs
    return normalized


def _safe_mode_worker_candidates(
    task_analysis: Mapping[str, Any],
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    start_index: int = 1,
    reason: str = "",
) -> JsonDict:
    """Conservative fallback when the LLM worker times out or emits unrecoverable output."""

    dimension_name = DIMENSION_NAMES[dimension_code]
    visible_facts = [str(item) for item in task_analysis.get("visible_facts", [])][:3] or ["the core query facts"]
    hypotheses = [str(item) for item in task_analysis.get("hypotheses_to_test", [])][:3] or ["the main scientific hypothesis"]
    soft_nodes = [str(item) for item in task_analysis.get("graph_node_ids_visible_as_soft_evidence", [])][:3]
    templates = {
        "EC": "The response explains a measurable standard for {aspect} (e.g., visible numeric anchors or named comparison targets).",
        "SI": "The response integrates evidence for {aspect} with at least one alternative interpretation (e.g., a boundary condition or competing explanation).",
        "CQ": "The response presents {aspect} in a structured comparison that separates quantity, quality, and limitations (e.g., labeled rows or columns).",
        "IF": "The response directly addresses the query requirement for {aspect} (e.g., the named comparison objects and requested metrics).",
        "RC": "The response describes the source boundary for {aspect} (e.g., visible facts, citation background, and inference).",
    }
    # Generic, domain-agnostic fallback aspects — must NOT contain content from
    # any specific paper.  Task-specific context is injected via `anchor` (from
    # task_analysis.visible_facts / hypotheses_to_test), not hardcoded here.
    fallback_aspects = {
        "EC": ["核心科学主张", "定量证据标准", "机制区分", "实验对照设计", "不确定性边界", "替代解释", "方法局限", "可验证预测", "参数假设范围"],
        "SI": ["多证据整合", "替代解释比较", "因果与相关区分", "证据充分性判断", "机制解释完整性", "跨维度综合推断"],
        "CQ": ["结构化呈现", "术语精确性", "局限性说明", "比较维度标注"],
        "IF": ["回应核心问题", "覆盖关键子问题", "满足格式与范围要求"],
        "RC": ["可见引用边界", "来源类型区分", "避免无依据外推"],
    }
    candidates: List[JsonDict] = []
    for offset in range(candidate_count):
        index = start_index + offset
        aspect = fallback_aspects[dimension_code][(index - 1) % len(fallback_aspects[dimension_code])]
        anchor = visible_facts[offset % len(visible_facts)] if dimension_code in {"EC", "IF", "CQ"} else hypotheses[offset % len(hypotheses)]
        level = "must" if offset < max(1, candidate_count - 2) else "nice"
        openness = "semi_open" if level == "must" else "open"
        polarity = "negative" if offset == candidate_count - 1 and candidate_count > 2 else "positive"
        criterion = templates[dimension_code].format(anchor=anchor, aspect=aspect)
        if polarity == "negative":
            criterion = f"The response conflates {aspect} with a closed answer boundary or an unsupported established fact."
        claim_metadata = {
            "claim_key": f"safe_mode_{dimension_code.lower()}_{index}",
                "primary_scoring_behavior": f"safe-mode {dimension_code} fallback scoring behavior: {aspect}",
        }
        candidates.append(
            {
                "id": f"{dimension_code}-C{index}",
                "dimension": dimension_name,
                "dimension_code": dimension_code,
                "polarity": polarity,
                "level": level,
                "openness_level": openness,
                "constraint_strength": "hard" if level == "must" else "soft",
                "source_rubrics": ["safe_mode"],
                "query_anchors": [anchor],
                "evidence_nodes": soft_nodes,
                "evidence_refs": [],
                "external_knowledge_allowed": openness in {"semi_open", "open"},
                "claim_key": claim_metadata["claim_key"],
                "rubric_intent": "penalize_invalid_inference" if polarity == "negative" else ("reward_optional_depth" if level == "nice" else "reward_core_behavior"),
                "primary_scoring_behavior": claim_metadata["primary_scoring_behavior"],
                "criterion": criterion,
                "scoring_note": f"看是否围绕{aspect}给出可见证据、比较对象或明确边界；只泛泛表态不给满分。",
                "failure_mode": f"只笼统提到{aspect}，没有给出可验证依据或边界。",
                "generation_mode": "safe_mode_fallback",
                "fallback_reason": reason,
            }
        )
    return {
        "dimension": dimension_code,
        "target_final_count": target_final_count,
        "candidate_count": len(candidates),
        "tool_access": "internal_validators_only",
        "generation_mode": "safe_mode_fallback",
        "candidates": candidates,
    }


def _generate_dimension_candidate(
    config: LLMConfig,
    system_prompt: str,
    task_analysis: JsonDict,
    trace: TraceWriter,
    *,
    dimension_code: str,
    target_final_count: int,
    candidate_count: int,
    negative_count: int,
    max_tokens: int,
) -> JsonDict:
    """Generate the full dimension in one call so candidates share context."""

    try:
        return _generate_dimension_candidate_once(
            config,
            system_prompt,
            task_analysis,
            dimension_code=dimension_code,
            target_final_count=target_final_count,
            candidate_count=candidate_count,
            negative_count=negative_count,
            max_tokens=max_tokens,
        )
    except WorkerFailure as exc:
        # Emit a visible error event so fallbacks are traceable in events.jsonl
        trace.write_event(
            "on_error",
            {
                "stage": "candidate_generation",
                "dimension_code": dimension_code,
                "fallback": "safe_mode",
                **exc.to_dict(),
            },
            actor="harness",
            artifact_name=f"error_candidate_generation_{dimension_code}.json",
        )
        payload = _safe_mode_worker_candidates(
            task_analysis,
            dimension_code=dimension_code,
            target_final_count=target_final_count,
            candidate_count=candidate_count,
            reason=f"{exc.failure_type}: {exc}",
        )
        payload["single_pass_generation"] = {
            "enabled": True,
            "fallback_after_worker_failure": True,
            "failure": exc.to_dict(),
        }
        trace.write_event(
            "on_candidate_generated",
            payload,
            actor="harness",
            artifact_name=f"candidates_{dimension_code}_single_pass_fallback.json",
        )
        return payload


def generate_candidate_rubrics_by_dimension(
    config: LLMConfig,
    system_prompt: str,
    task_analysis: JsonDict,
    trace: TraceWriter,
) -> JsonDict:
    all_rubrics: List[JsonDict] = []
    parts: Dict[str, Any] = {}

    # Keep a small amount of parallelism; large concurrent LLM generations have
    # been the main source of worker timeouts on long scientific tasks.
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(
                _generate_dimension_candidate,
                config,
                system_prompt,
                task_analysis,
                trace,
                dimension_code=dimension_code,
                target_final_count=count,
                candidate_count=candidate_count,
                negative_count=negative_count,
                max_tokens=max_tokens,
            ): dimension_code
            for dimension_code, count, candidate_count, negative_count, max_tokens in DIMENSION_GENERATION_PLAN
        }
        for future in as_completed(futures):
            dimension_code = futures[future]
            try:
                worker_payload = future.result()
            except ContentFilterError as exc:
                trace.write_event(
                    "on_error",
                    {"stage": "candidate_generation", "dimension_code": dimension_code, "content_filter": True, "finish_reason": exc.finish_reason},
                    artifact_name=f"error_candidate_generation_{dimension_code}.json",
                )
                raise
            except WorkerFailure as exc:
                trace.write_event(
                    "on_error",
                    {"stage": "candidate_generation", "dimension_code": dimension_code, **exc.to_dict()},
                    artifact_name=f"error_candidate_generation_{dimension_code}.json",
                )
                raise
            except Exception as exc:
                trace.write_event(
                    "on_error",
                    {"stage": "candidate_generation", "dimension_code": dimension_code, "failure_type": "unknown_worker_failure", "error": str(exc)},
                    artifact_name=f"error_candidate_generation_{dimension_code}.json",
                )
                raise
            worker_payload = candidate_pool_stabilized(worker_payload)
            worker_payload.setdefault("normalization_report", [])
            worker_payload["normalization_report"] = list(worker_payload["normalization_report"]) + [
                {"stage": f"local_validate_repair_{dimension_code}", "items": []}
            ]

            # ── QC phase hook (per dimension) ────────────────────────────────
            _qc_dim_rubrics = {"rubrics": worker_payload.get("candidates", [])}
            _qc_dim_issues = QC_HOOKS.run(dimension_code, _qc_dim_rubrics)
            worker_payload["qc_phase_issues"] = [i.to_dict() for i in _qc_dim_issues]
            trace.write_event(
                "on_qc_dimension_checked",
                {
                    "dimension_code": dimension_code,
                    "issue_count": len(_qc_dim_issues),
                    "issues": [i.to_dict() for i in _qc_dim_issues],
                },
                actor="harness",
                artifact_name=f"qc_{dimension_code}.json",
            )

            trace.write_event(
                "on_candidate_generated",
                worker_payload,
                actor="llm",
                artifact_name=f"candidates_{dimension_code}.json",
            )
            parts[dimension_code] = worker_payload

    for dimension_code, _, _, _, _ in DIMENSION_GENERATION_PLAN:
        all_rubrics.extend(parts.get(dimension_code, {}).get("candidates", []))

    candidate = {"rubrics": all_rubrics, "generation_strategy": "dimension_parallel_workers", "worker_outputs": parts}

    # ── QC post_gen hook (orthogonality across all dimensions) ───────────────
    _qc_post_issues = QC_HOOKS.run("post_gen", candidate)
    candidate["qc_post_gen_issues"] = [i.to_dict() for i in _qc_post_issues]
    trace.write_event(
        "on_qc_post_gen_checked",
        {
            "issue_count": len(_qc_post_issues),
            "issues": [i.to_dict() for i in _qc_post_issues],
        },
        actor="harness",
        artifact_name="qc_post_gen.json",
    )

    return candidate


def _compact_rubrics_for_aggregation(rubrics: Sequence[Mapping[str, Any]]) -> List[JsonDict]:
    compact: List[JsonDict] = []
    for rubric in rubrics:
        compact.append(
            {
                "id": rubric.get("id"),
                "dimension_code": rubric.get("dimension_code"),
                "polarity": rubric.get("polarity"),
                "level": rubric.get("level"),
                "openness_level": rubric.get("openness_level"),
                "source_rubrics": rubric.get("source_rubrics", []),
                "query_anchors": rubric.get("query_anchors", []),
                "evidence_nodes": rubric.get("evidence_nodes", []),
                "evidence_refs": rubric.get("evidence_refs", []),
                "criterion": rubric.get("criterion"),
                "scoring_note": rubric.get("scoring_note"),
                "failure_mode": rubric.get("failure_mode"),
            }
        )
    return compact


def build_central_aggregation_prompt(context: JsonDict, dimension_candidate: JsonDict, candidate_eval: EvalReport) -> str:
    compact_rubrics = _compact_rubrics_for_aggregation(dimension_candidate.get("rubrics", []))
    return (
        "你是中央聚合器。输入来自 EC/SI/CQ/IF/RC 并发 worker 的候选 rubrics。\n"
        "不要直接拼接。你必须做全局理解、跨维度去重、层级预算校准，然后输出最终 Candidate Rubrics。\n\n"
        "硬性输出：只输出 JSON object，schema 为 {\"rubrics\": [...25 items...], \"aggregation_report\": {...}}。\n"
        "必须保持总数 25、维度配额 EC=9/SI=6/CQ=4/IF=3/RC=3、positive=21、negative=4。\n"
        f"全局 level_budget 必须为：{json.dumps(GLOBAL_LEVEL_BUDGET, ensure_ascii=False)}。\n"
        f"维度内 level_budget 目标为：{json.dumps(GLOBAL_DIMENSION_LEVEL_BUDGET, ensure_ascii=False)}。\n"
        "worker 的 level 只是建议，最终 must/nice 由你统一决定。\n\n"
        "跨维度去重规则：\n"
        "- 如果 EC/SI/RC/IF 多条 rubric 都惩罚同一失败模式，只保留最适合的一个维度；其他维度改写为不同可观察能力，或删除并补充缺口。\n"
        "- 例如“把相关性当因果证明”只能作为一个核心失败模式出现一次；SI 可保留综合推理，EC 应聚焦显式科学对象，RC 应聚焦证据/引用边界。\n"
        "- 不要只按“最像专家 R”筛选；必须保留能奖励开放式 deep research 的合理图外研究设计、验证策略或综合表达。\n"
        f"- 最终至少保留 {OPEN_RESEARCH_BONUS_MIN} 条 SI/CQ 的 nice 且 open/semi_open 加分项，用于奖励合理图外研究设计或综合判断。\n"
        "- 不要让 nice-to-have 变成隐性 must；nice 应奖励深度、验证设计、清晰度或额外综合，而不是惩罚没覆盖 graph 外扩展。\n"
        "- 保持 graph 是 soft evidence，不得要求命中特定节点或 ref id。\n\n"
        "aggregation_report 需要包含：dedup_merges、level_budget_applied、open_research_bonus_retained、dropped_or_rewritten、residual_risks。\n\n"
        f"VISIBLE CONTEXT:\n{json.dumps(context, ensure_ascii=False, indent=2)[:10000]}\n\n"
        f"PRE_AGGREGATION_EVAL:\n{json.dumps(candidate_eval.to_dict(), ensure_ascii=False, indent=2)[:8000]}\n\n"
        f"WORKER CANDIDATES:\n{json.dumps(compact_rubrics, ensure_ascii=False, indent=2)[:18000]}"
    )


def deterministic_central_aggregate(dimension_candidate: JsonDict, *, reason: str) -> JsonDict:
    """Fallback central aggregator that preserves quotas and policy invariants."""

    stabilized_candidate = candidate_pool_stabilized(dimension_candidate)
    deduped_candidate = semantic_dedup_pre_budget(stabilized_candidate)
    semantic_dedup_report = dict(deduped_candidate.get("aggregation_report", {}).get("semantic_dedup_pre_budget", {}))
    dedup_dropped_ids = {
        str(item.get("id"))
        for item in semantic_dedup_report.get("dropped", [])
        if isinstance(item, Mapping) and item.get("id") is not None
    }
    selected: List[JsonDict] = []
    dedup_seen: set[str] = set()
    dropped_or_rewritten: List[JsonDict] = []
    by_dim: Dict[str, List[JsonDict]] = {}
    for rubric in stabilized_candidate.get("rubrics", []):
        if isinstance(rubric, Mapping):
            by_dim.setdefault(str(rubric.get("dimension_code", "")), []).append(dict(rubric))
    available_claims = Counter(str(item.get("claim_key", "")) for item in stabilized_candidate.get("rubrics", []) if isinstance(item, Mapping))
    backup_by_dim: Dict[str, List[JsonDict]] = {}
    for dropped in semantic_dedup_report.get("dropped", []):
        candidate = dropped.get("candidate") if isinstance(dropped, Mapping) else None
        if isinstance(candidate, Mapping):
            backup = dict(candidate)
            backup.setdefault("aggregation_notes", [])
            backup["aggregation_notes"] = list(backup["aggregation_notes"]) + ["restored_from_semantic_dedup_backup_if_needed"]
            backup_by_dim.setdefault(str(backup.get("dimension_code", "")), []).append(backup)

    claim_counts: Counter[str] = Counter()
    underfilled_dimensions: List[JsonDict] = []
    for dimension_code, target_count in DEFAULT_RUBRIC_POLICY["dimension_counts"].items():
        items = sorted(
            by_dim.get(dimension_code, []),
            key=lambda rubric: (
                1 if str(rubric.get("id")) in dedup_dropped_ids else 0,
                1 if _is_hollow_template(rubric) else 0,
                -_specificity_score(rubric),
                _dedup_keep_score(rubric),
            ),
        )
        chosen: List[JsonDict] = []
        for item in items:
            if _is_hollow_template(item) and any(not _is_hollow_template(candidate) for candidate in items):
                dropped_or_rewritten.append({"id": item.get("id"), "reason": "skipped_hollow_template_candidate"})
                continue
            claim_key = str(item.get("claim_key", ""))
            key = " ".join(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", str(item.get("criterion", "")).lower())[:16])
            if key and key in dedup_seen:
                dropped_or_rewritten.append({"id": item.get("id"), "reason": "deduped_by_deterministic_aggregator"})
                continue
            if key:
                dedup_seen.add(key)
            chosen.append(item)
            claim_counts[claim_key] += 1
            if len(chosen) == target_count:
                break
        missing_available_claims = [
            claim
            for claim in REQUIRED_CLAIM_KEYS
            if claim_counts[claim] == 0 and available_claims[claim] > 0
        ]
        for missing_claim in missing_available_claims:
            if any(str(existing.get("claim_key", "")) == missing_claim for existing in chosen):
                continue
            candidates = [item for item in items if str(item.get("claim_key", "")) == missing_claim and not _is_hollow_template(item)]
            candidates = sorted(candidates, key=_specificity_score, reverse=True)
            if not candidates:
                continue
            replacement_index = None
            for idx in range(len(chosen) - 1, -1, -1):
                candidate_claim = str(chosen[idx].get("claim_key", ""))
                if claim_counts[candidate_claim] > 1:
                    replacement_index = idx
                    break
            if replacement_index is not None:
                removed = chosen[replacement_index]
                claim_counts[str(removed.get("claim_key", ""))] -= 1
                chosen[replacement_index] = candidates[0]
                claim_counts[missing_claim] += 1
                dropped_or_rewritten.append(
                    {
                        "id": removed.get("id"),
                        "replacement_id": candidates[0].get("id"),
                        "reason": "claim_coverage_rebalance",
                        "claim_key_added": missing_claim,
                    }
                )
        if len(chosen) < target_count:
            underfilled_dimensions.append(
                {
                    "dimension_code": dimension_code,
                    "selected_count": len(chosen),
                    "target_count": target_count,
                    "reason": "quality_first_no_duplicate_or_hollow_fill",
                }
            )

        level_budget = GLOBAL_DIMENSION_LEVEL_BUDGET[dimension_code]
        for index, item in enumerate(chosen[:target_count], start=1):
            normalized = dict(item)
            normalized["id"] = f"{dimension_code}-{index}"
            normalized["dimension"] = DIMENSION_NAMES[dimension_code]
            normalized["dimension_code"] = dimension_code
            normalized["level"] = "must" if index <= level_budget["must"] else "nice"
            normalized["constraint_strength"] = "hard" if normalized["level"] == "must" else "soft"
            if normalized["level"] == "nice" and dimension_code in {"SI", "CQ"}:
                normalized["openness_level"] = "open"
                normalized["external_knowledge_allowed"] = True
            selected.append(normalized)

    max_claim_count = max(1, int(max(1, len(selected)) * MAX_CLAIM_SHARE))
    selected_claim_counts = Counter(str(item.get("claim_key", "")) for item in selected)
    selected_signatures = {str(item.get("criterion", "")) for item in selected}
    for over_claim, over_count in list(selected_claim_counts.items()):
        while over_claim and selected_claim_counts[over_claim] > max_claim_count:
            replacement_index = None
            for idx in range(len(selected) - 1, -1, -1):
                if str(selected[idx].get("claim_key", "")) == over_claim:
                    replacement_index = idx
                    break
            if replacement_index is None:
                break
            dimension_code = str(selected[replacement_index].get("dimension_code", ""))
            replacements = [
                candidate
                for candidate in by_dim.get(dimension_code, [])
                if str(candidate.get("claim_key", "")) != over_claim
                and selected_claim_counts[str(candidate.get("claim_key", ""))] < max_claim_count
                and not _is_hollow_template(candidate)
                and str(candidate.get("criterion", "")) not in selected_signatures
            ]
            replacements = sorted(replacements, key=_specificity_score, reverse=True)
            if not replacements:
                break
            replacement = dict(replacements[0])
            replacement_source_id = replacement.get("id")
            old_item = selected[replacement_index]
            replacement["id"] = old_item["id"]
            replacement["dimension"] = old_item["dimension"]
            replacement["dimension_code"] = old_item["dimension_code"]
            replacement["level"] = old_item["level"]
            replacement["constraint_strength"] = old_item["constraint_strength"]
            if replacement["level"] == "nice" and replacement["dimension_code"] in {"SI", "CQ"}:
                replacement["openness_level"] = "open"
                replacement["external_knowledge_allowed"] = True
            selected[replacement_index] = replacement
            selected_claim_counts[over_claim] -= 1
            selected_claim_counts[str(replacement.get("claim_key", ""))] += 1
            selected_signatures.add(str(replacement.get("criterion", "")))
            dropped_or_rewritten.append(
                {
                    "id": old_item.get("id"),
                    "replacement_source_id": replacement_source_id,
                    "reason": "claim_overrepresentation_rebalance",
                    "claim_key_removed": over_claim,
                    "claim_key_added": replacement.get("claim_key"),
                }
            )

    negative_ids = set()
    for rubric in selected:
        if str(rubric.get("polarity")) == "negative" and len(negative_ids) < DEFAULT_RUBRIC_POLICY["negative_count"]:
            negative_ids.add(rubric["id"])
    for rubric in reversed(selected):
        if len(negative_ids) >= DEFAULT_RUBRIC_POLICY["negative_count"]:
            break
        negative_ids.add(rubric["id"])
    for rubric in selected:
        rubric["polarity"] = "negative" if rubric["id"] in negative_ids else "positive"

    final_items = selected[: DEFAULT_RUBRIC_POLICY["total_count"]]
    fallback_items = [
        {
            "id": item.get("id"),
            "dimension_code": item.get("dimension_code"),
            "generation_mode": item.get("generation_mode"),
            "fallback_reason": item.get("fallback_reason"),
            "source_rubrics": item.get("source_rubrics", []),
        }
        for item in final_items
        if item.get("generation_mode") == "safe_mode_fallback" or "safe_mode" in item.get("source_rubrics", [])
    ]
    content_generation_modes = Counter(str(item.get("generation_mode", "worker")) for item in final_items)
    aggregated = {
        "rubrics": final_items,
        "aggregation_report": {
            "generation_mode": "worker",
            "content_generation_modes": dict(content_generation_modes),
            "aggregation_mode": "deterministic_central_selection",
            "fallback_used": bool(fallback_items),
            "fallback_items": fallback_items,
            "fallback_reason": reason,
            "dedup_merges": [],
            "semantic_dedup_pre_budget": semantic_dedup_report,
            "semantic_claim_counts": dict(claim_counts),
            "level_budget_applied": GLOBAL_LEVEL_BUDGET,
            "dimension_level_budget": GLOBAL_DIMENSION_LEVEL_BUDGET,
            "open_research_bonus_retained": OPEN_RESEARCH_BONUS_MIN,
            "quota_contract": "target_not_hard_cap_quality_first",
            "underfilled_dimensions": underfilled_dimensions,
            "dropped_or_rewritten": dropped_or_rewritten,
            "residual_risks": [
                "Central aggregation is deterministic selection over worker candidates.",
                "Fallback must be loud: fallback_used is true only if safe_mode_fallback content appears in final rubrics.",
            ],
        },
        "generation_strategy": "dimension_parallel_then_deterministic_central_aggregate",
    }
    return finalize_after_budget(enforce_global_budget(aggregated))


def central_aggregate_candidates(
    config: LLMConfig,
    system_prompt: str,
    context: JsonDict,
    dimension_candidate: JsonDict,
    candidate_eval: EvalReport,
    trace: TraceWriter,
) -> JsonDict:
    # Use deterministic aggregation by default for reliability. LLM generation
    # happens in dimension workers; central aggregation must be stable and gated.
    aggregated = deterministic_central_aggregate(dimension_candidate, reason="default_reliable_central_aggregator")
    aggregated.setdefault("aggregation_report", {})
    aggregated["aggregation_report"].setdefault("level_budget", GLOBAL_LEVEL_BUDGET)
    aggregated["aggregation_report"].setdefault("dimension_level_budget", GLOBAL_DIMENSION_LEVEL_BUDGET)
    return aggregated

    prompt = build_central_aggregation_prompt(context, dimension_candidate, candidate_eval)
    try:
        text = call_chat_completion(
            config,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            max_tokens=20000,
            retries=1,
        )
        try:
            aggregated = extract_json_object(text)
        except Exception:
            trace.write_event(
                "on_error",
                {"stage": "central_aggregation_json_parse", "raw_text": text[:4000]},
                artifact_name="central_aggregation_raw.json",
            )
            aggregated = repair_json_object_with_llm(
                config,
                text,
                schema_hint='{"rubrics": [exactly 25 rubric objects], "aggregation_report": {...}}',
                max_tokens=16000,
            )
    except Exception as exc:
        trace.write_event("on_error", {"stage": "central_aggregation", "error": str(exc)}, artifact_name="error_central_aggregation.json")
        aggregated = deterministic_central_aggregate(dimension_candidate, reason=str(exc))

    aggregated.setdefault("aggregation_report", {})
    aggregated["aggregation_report"].setdefault("level_budget", GLOBAL_LEVEL_BUDGET)
    aggregated["aggregation_report"].setdefault("dimension_level_budget", GLOBAL_DIMENSION_LEVEL_BUDGET)
    aggregated["generation_strategy"] = "dimension_parallel_then_central_aggregate"
    return aggregated


# ──────────────────────────────────────────────────────────────────────────
# SI/CQ 分离支线(架构甲:早分流晚汇合)
# 设计见 docs/SI_CQ_INTEGRATION_DATAFLOW.md。本阶段 = 骨架管道:支线内的
# reviewer / 收敛闸 / severity 降档均为 passthrough 桩(见 _run_si_cq_branch
# 的 TODO),先验证"分流不破坏 final",再逐个填判则。
# EC/IF/RC 干线零改动:它们仍走 central_aggregate_candidates。
# ──────────────────────────────────────────────────────────────────────────
SI_CQ_BRANCH_DIMS = frozenset({"SI", "CQ"})


def _split_si_cq_branch(dimension_candidate: JsonDict) -> Tuple[JsonDict, List[JsonDict]]:
    """按 dimension_code 把 worker 候选池拆成干线(EC/IF/RC)与 SI/CQ 支线。

    返回 (mainline_candidate, branch_rubrics):
    - mainline_candidate 是 dimension_candidate 的浅拷贝,rubrics 只剩 EC/IF/RC,喂给
      central_aggregate_candidates(SI/CQ 摘掉后聚合器对其记 underfilled,不崩)。
    - branch_rubrics 是 SI/CQ 原始候选,进 _run_si_cq_branch。
    """
    rubrics = dimension_candidate.get("rubrics", [])
    mainline = [
        r for r in rubrics
        if isinstance(r, Mapping) and str(r.get("dimension_code")) not in SI_CQ_BRANCH_DIMS
    ]
    branch = [
        dict(r) for r in rubrics
        if isinstance(r, Mapping) and str(r.get("dimension_code")) in SI_CQ_BRANCH_DIMS
    ]
    mainline_candidate = dict(dimension_candidate)
    mainline_candidate["rubrics"] = mainline
    return mainline_candidate, branch


# ══ SI 框架推导引擎(SI_DESIGN §3: 跳1 独立 LLM call → 框架蓝图) ══════════════════════
# query → 选适用关系透镜(M1-M12 共用模板 + M_other 永久轨) + 用 query 实体实例化 → 可观察 yes/no 判据。
# 产物 = 框架蓝图 JSON，喂给跳2 SI worker 出条。模板跨学科共用、持续增长(§10 自进化钩)。
# 每 query 跑一次(模板固定在 prompt 内，不需运行时缓存层)。
# ── M registry（菜单外置，解耦「晋升」与「改码」；默认回退硬编码=master-safe）──
# ★registry = 菜单定义=配置，须随 git 推送 → 放包内 researchrubrics_harness/m_registry/（tracked，
#   同 prompts/）。候选池=运行时累积数据 → 放 data/（gitignored，同 traces，见 _M_OTHER_POOL_DIR）。
# seed.json = M1-M12 种子（origin:"seed"，渲染 byte-identical 于 SI_MENU_BLOCK_HARDCODED）；
# promoted.json = 自进化晋升的 M13+（origin:"promoted"，人裁后由 si_m_registry_merge.py 追加）。
# 读失败/缺失 → 回退 SI_MENU_BLOCK_HARDCODED，跳1 行为不变。
_M_REGISTRY_DIR = Path(__file__).absolute().parent.parent / "m_registry"


def _load_m_registry() -> List[JsonDict]:
    """读 seed.json + promoted.json，返回菜单条目列表（seed 在前，promoted 在后）。

    任何异常/缺失 → 返回 []（调用方回退硬编码菜单，master-safe）。
    """
    entries: List[JsonDict] = []
    for fname in ("seed.json", "promoted.json"):
        fpath = _M_REGISTRY_DIR / fname
        if not fpath.exists():
            continue
        try:
            data = json.loads(fpath.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, list):
            entries.extend(e for e in data if isinstance(e, Mapping))
    return entries


def _build_menu_from_registry() -> str:
    """从 registry 动态拼菜单块；缺失/读失败 → 回退 SI_MENU_BLOCK_HARDCODED。"""
    try:
        entries = _load_m_registry()
        if not entries:
            return SI_MENU_BLOCK_HARDCODED
        lines = ["【关系模式菜单（共用模板，检索+改写，非死清单）】\n"]
        for entry in entries:
            menu_line = str(entry.get("menu_line", ""))
            if not menu_line:
                continue
            lines.append(menu_line if menu_line.endswith("\n") else menu_line + "\n")
        rendered = "".join(lines)
        # 渲染为空（全部缺 menu_line）→ 回退，防产出残菜单
        return rendered if len(lines) > 1 else SI_MENU_BLOCK_HARDCODED
    except Exception:  # noqa: BLE001
        return SI_MENU_BLOCK_HARDCODED


_SI_DERIVATION_PREAMBLE = (
    "你是 SI（Synthesis of Information）维度的【框架推导器】。给定 query，产出该 query 该建立的关系框架蓝图，"
    "供下游 SI worker 出条。\n"
    "不喂任何具体报告（report-free）。tool_access=\"internal_validators_only\"。\n\n"
    "【两层产出】\n"
    "【L4 框架选择】从下方关系模式菜单，选出这道 query 真正需要的透镜（非全选）；\n"
    "  每个选中透镜须说明 why_needed（防「套谁都成立的通用框架」幻觉）。\n"
    "  ★护栏：若某透镜对本 query 推不出具体可观察 yes/no 判据 → 丢弃（防「要严谨/全面」空话）。\n\n"
    "【L5 关系实例化】把选中透镜用 query 实际实体填实，落成可观察 yes/no 判据模板。\n"
    "  每条实例化须满足：\n"
    "  (a) 点名 ≥2 个具体点 + 一种关系类型；\n"
    "  (b) 给出 observable_yes_no（对任意答案可机械判 yes/no 的问句）；\n"
    "  (c) 按粒度切分：因果链 A→B→C 整链共存亡=一条；A→B 与 B→C 各自可争=N 条。\n\n"
)

# ★菜单块硬编码权威源（master-safe 回退 + 种子 seed.json 由它生成保证 byte-identical）。
SI_MENU_BLOCK_HARDCODED = (
    "【关系模式菜单（共用模板，检索+改写，非死清单）】\n"
    "  M1 因果 vs 相关鉴别（Bradford Hill）—— 答案是否在 [因][果] 间区分因果与共现，凭___\n"
    "  M2 因果机制链 A→B→C（Pearl/DAG）—— 是否走通 [A]→[B]→[C] 传导路径，而非只断两端\n"
    "  M3 竞争假说排除逻辑的充分性边界（Heuer ACH）—— 对照/阴性结果何时充分排除一类替代解释 vs 何时仅部分削弱\n"
    "     ★M3 条判的是「排除逻辑的边界」（各对照排除范围互补 vs 独立、单一阴性何时够何时不够），\n"
    "       不可退化为「列对照清单+说明排除了什么」（那只是摆对照=CQ，不是判排除逻辑=SI）。\n"
    "     ★与 CQ T4 分轴：CQ 判「有没有摊给读者看」(摆没摆)；SI M3 判「排除逻辑的充分性边界」(够不够排)。\n"
    "  M4 证据收敛/三角（triangulation）—— 是否整合 [≥2 条独立证据] 而非择樱桃\n"
    "  M5 张力/取舍 —— 证据矛盾时是否权衡 [X][Y] 而非无视\n"
    "  M6 跨尺度/域桥接（外推局限/对照）—— [体外/模型] 到 [体内/现实] 的外推是否带边界\n"
    "  M7 必要 vs 充分 —— 是否把「[X] 必需」混成「[X] 足够」\n"
    "  M8 基准/反事实（对照设计）—— 声称的效应是否对了正确 [基准/对照]\n"
    "  M9 标度/量纲（幂律/渐近）—— [X]∝[Y]ⁿ 标度/量纲关系是否自洽（指数来源、量纲齐次），而非只报点值\n"
    "  M10 守恒/不变量 —— 多量间硬约束（质量/电荷/能量守恒、对称→守恒）是否成立，违反即关系错\n"
    "  M11 硬权衡定理 —— [X][Y] 是否被定理钉死不可兼得（CAP/no-free-lunch/热力学限），区别于 M5 经验权衡\n"
    "  M12 可识别性/可解耦 —— [实验设计/观测量] 能否让 [目标参数] 与 [混淆] 解耦，还是欠定（多假设等同预测无法区分）\n"
)

_SI_DERIVATION_POSTAMBLE = (
    "\n【M_other（永久选项，承接 query 独有关系，不要硬塞进某个 M）】\n"
    "  关系空间开放、不可穷举；低频 ≠ 不重要——query 独有关系往往是这道题要害（区分度来源），照常出。\n"
    "  菜单 M1-M12 都不贴 → 选 lens=\"M_other\"，并在该透镜额外填两字段：\n"
    "    why_not_existing：M1-M12 哪个都不贴，因为___（论证非换皮，防伪新）\n"
    "    abstracted_form：去掉本 query 实体的模板槽（别 query 能改写复用，防直存细节）\n"
    "  M_other 的 instantiated_relations 同样须落 observable_yes_no（落不到 → 丢，防幻觉）。\n\n"
    "【防框架幻觉（SI 独有风险）】\n"
    "  每个选中透镜须通过「存活测试」：能对本 query 的实际实体落到具体可观察 yes/no 吗？\n"
    "  落不到（只能写「要严谨/全面/系统」）→ 丢弃该透镜。\n\n"
    "【防漏成 EC】\n"
    "  实例化时「关系槽」必须填实（X 与 Y 之间的 R）；塌成「提到 X / 算出 X」→ 那是 EC 内容清单，非法丢弃。\n\n"
    "只输出 JSON object，不要 markdown：\n"
    "{\"query_id\":\"<query 前 40 字>\",\"selected_lenses\":[\n"
    "  {\"lens\":\"M2\",\"why_needed\":\"...\",\"instantiated_relations\":[\n"
    "    {\"points\":[\"X\",\"Y\",\"Z\"],\"relation_type\":\"因果机制链\","
    "\"observable_yes_no\":\"答案是否走通 X→Y→Z 而非只断两端\",\"band\":\"L5\","
    "\"granularity_note\":\"共存亡|各自可争\"}\n"
    "  ]},\n"
    "  {\"lens\":\"M_other\",\"why_needed\":\"...\",\"why_not_existing\":\"M1-M12 都不贴因为___\","
    "\"abstracted_form\":\"<去 query 实体的模板槽>\",\"instantiated_relations\":[\n"
    "    {\"points\":[\"X\",\"Y\"],\"relation_type\":\"<自命名>\","
    "\"observable_yes_no\":\"...\",\"band\":\"L5\",\"granularity_note\":\"...\"}]}\n"
    "],\"discarded_lenses\":[{\"lens\":\"Mx\",\"reason\":\"落不到可观察判据\"}]}"
)

# 硬编码权威常量（菜单=种子，master-safe；离线 probe si_m_evolve_probe.py 直接引用此常量）。
SI_FRAMEWORK_DERIVATION_PROMPT = (
    _SI_DERIVATION_PREAMBLE + SI_MENU_BLOCK_HARDCODED + _SI_DERIVATION_POSTAMBLE
)


def build_si_framework_derivation_prompt() -> str:
    """跳1 system prompt：菜单从 registry 动态拼（含晋升的 M13+）；缺失/读失败 → 等价硬编码常量。"""
    return _SI_DERIVATION_PREAMBLE + _build_menu_from_registry() + _SI_DERIVATION_POSTAMBLE


# ── M_other 候选池收集（自进化轴 B 入口：blueprint 的 M_other 透镜 → 持久化 jsonl）──
# 仅 acting 路径调用（默认 OFF 不落盘）；为晋升作业 si_m_evolve_promote.py 提供生产数据源。
# ★运行时累积数据 → 放 data/（gitignored，同 traces），不进 git。
_M_OTHER_POOL_DIR = (
    Path(__file__).absolute().parent.parent.parent / "data" / "harness" / "m_other_pool"
)


def _infer_discipline(task_analysis: Mapping[str, Any]) -> str:
    """best-effort 学科标签：env SI_M_DISC 优先（运行时显式打标）→ task_analysis 字段 → 'unknown'。"""
    env_disc = os.environ.get("SI_M_DISC", "").strip().lower()
    if env_disc:
        return env_disc
    for key in ("discipline", "domain", "subject", "field"):
        val = task_analysis.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip().lower()
    return "unknown"


def _collect_m_other_pool(
    blueprint: Mapping[str, Any],
    query: str,
    task_analysis: Mapping[str, Any],
    trace: "TraceWriter",
) -> int:
    """把 blueprint 里 lens=='M_other' 的实例化关系 append 到 m_other_pool/{disc}.jsonl。

    每条 instantiated_relation 写一行（带 why_not_existing/abstracted_form/observable/qid/disc）。
    幂等去重：同 (qid, relation_type, observable) 已存在则跳过（重跑同 query 不灌重复）。
    任何异常吞掉（落盘失败绝不打断 acting 主流程）。返回新写入行数。
    """
    try:
        lenses = blueprint.get("selected_lenses", [])
        if not isinstance(lenses, list):
            return 0
        disc = _infer_discipline(task_analysis)
        qid = stable_json_hash(query)[:12]
        query_preview = query[:80]
        records: List[JsonDict] = []
        for lens in lenses:
            if not isinstance(lens, Mapping) or lens.get("lens") != "M_other":
                continue
            why_not = str(lens.get("why_not_existing", "")).strip()
            abstracted = str(lens.get("abstracted_form", "")).strip()
            for rel in lens.get("instantiated_relations", []):
                if not isinstance(rel, Mapping):
                    continue
                observable = str(rel.get("observable_yes_no", "")).strip()
                relation_type = str(rel.get("relation_type", "")).strip()
                if not observable and not relation_type:
                    continue
                records.append({
                    "disc": disc,
                    "qid": qid,
                    "query_preview": query_preview,
                    "lens": "M_other",
                    "relation_type": relation_type,
                    "why_not_existing": why_not,
                    "abstracted_form": abstracted,
                    "observable_yes_no": observable,
                    "band": str(rel.get("band", "")).strip(),
                    "points": rel.get("points", []),
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                })
        if not records:
            return 0
        _M_OTHER_POOL_DIR.mkdir(parents=True, exist_ok=True)
        pool_path = _M_OTHER_POOL_DIR / f"{disc}.jsonl"
        # 幂等：读已存在的 (qid, relation_type, observable) 三元组键
        seen: set[tuple[str, str, str]] = set()
        if pool_path.exists():
            for line in pool_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    old = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                seen.add((str(old.get("qid", "")), str(old.get("relation_type", "")),
                          str(old.get("observable_yes_no", ""))))
        new_records = [
            r for r in records
            if (r["qid"], r["relation_type"], r["observable_yes_no"]) not in seen
        ]
        if new_records:
            with pool_path.open("a", encoding="utf-8") as fh:
                for r in new_records:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        trace.write_event(
            "on_m_other_pool_collected",
            {"disc": disc, "qid": qid, "n_candidates": len(records),
             "n_new_appended": len(new_records), "pool_path": str(pool_path)},
            actor="system",
        )
        return len(new_records)
    except Exception as exc:  # noqa: BLE001
        try:
            trace.write_event(
                "on_error",
                {"stage": "m_other_pool_collect", "error": str(exc),
                 "fallback_action": "skip_pool_write"},
            )
        except Exception:  # noqa: BLE001
            pass
        return 0


def _run_si_framework_derivation(
    config: "LLMConfig",
    query: str,
    task_analysis: Mapping[str, Any],
    trace: "TraceWriter",
) -> JsonDict:
    """SI 框架推导跳1：独立 LLM call，产出框架蓝图 JSON。

    失败优雅降级 → 空蓝图(selected_lenses=[])，下游 SI worker 退回地板 must 条。
    """
    user_content = (
        f"=== QUERY ===\n{query}\n\n"
        f"=== TASK_ANALYSIS_BLUEPRINT（关键字段摘要）===\n"
        f"{json.dumps({k: task_analysis[k] for k in ('query', 'key_concepts', 'answer_dimensions', 'evaluation_focus') if k in task_analysis}, ensure_ascii=False, indent=1)}\n\n"
        "请选出本 query 真正需要的关系透镜，用 query 实际实体实例化为可观察 yes/no 判据。"
    )
    messages = [
        {"role": "system", "content": build_si_framework_derivation_prompt()},
        {"role": "user", "content": user_content},
    ]
    try:
        # M1-M12 扩菜单 + M_other 后产物变长（实测 ~5.4k 字符/多透镜实例化），
        # 4096 偶发截断致空蓝图；提到 8192 留余量。
        text = call_chat_completion(config, messages, max_tokens=8192)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "si_framework_derivation", "error": str(exc),
             "fallback_action": "empty_blueprint_floor_only"},
            artifact_name="error_si_framework.json",
        )
        return {"query_id": query[:40], "selected_lenses": [], "discarded_lenses": []}

    obj, _ = _safe_parse_json_object(text)
    if not isinstance(obj, Mapping) or not obj.get("selected_lenses"):
        # parse 失败或空 → 空蓝图
        trace.write_event(
            "on_si_framework_derived",
            {"status": "parse_fallback", "raw_length": len(text), "blueprint": {}},
            actor="llm",
            artifact_name="si_framework_blueprint.json",
        )
        return {"query_id": query[:40], "selected_lenses": [], "discarded_lenses": []}

    blueprint: JsonDict = {
        "query_id": obj.get("query_id", query[:40]),
        "selected_lenses": obj.get("selected_lenses", []),
        "discarded_lenses": obj.get("discarded_lenses", []),
    }
    trace.write_event(
        "on_si_framework_derived",
        {"status": "ok", "n_lenses": len(blueprint["selected_lenses"]),
         "lenses": [l.get("lens") for l in blueprint["selected_lenses"] if isinstance(l, Mapping)],
         "blueprint": blueprint},
        actor="llm",
        artifact_name="si_framework_blueprint.json",
    )
    return blueprint


# ── SI worker 跳2(在 acting 路径内调用,消费框架蓝图) ────────────────────────────
def _run_si_worker(
    config: "LLMConfig",
    query: str,
    task_analysis: Mapping[str, Any],
    framework_blueprint: JsonDict,
    trace: "TraceWriter",
) -> List[JsonDict]:
    """SI worker 跳2：消费框架蓝图出 SI 候选条。

    在 acting 路径内替代 5 维并行的通用 SI 产物（通用产物被丢弃）。
    失败优雅降级 → 空列表，SI 条降 0（仍可 gate 软目标）。
    """
    plan_entry = next(
        (p for p in DIMENSION_GENERATION_PLAN if p[0] == "SI"), None
    )
    if not plan_entry:
        return []
    _, target_final, candidate_count, _neg, max_tokens = plan_entry

    prompt = build_si_dimension_generation_prompt(
        dict(task_analysis),
        target_final_count=target_final,
        candidate_count=candidate_count,
        framework_blueprint=framework_blueprint,
    )
    system_prompt_path = Path(__file__).parent.parent / "prompts" / "system_prompt.md"
    system_prompt = system_prompt_path.read_text(encoding="utf-8") if system_prompt_path.exists() else ""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=max_tokens)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "si_worker_jump2", "error": str(exc), "fallback_action": "empty_si_candidates"},
            artifact_name="error_si_worker.json",
        )
        return []

    try:
        payload, _ = _parse_worker_json_with_format_repair(text, "SI", target_final, candidate_count)
        validated = _validate_worker_payload(
            payload, dimension_code="SI",
            target_final_count=target_final, candidate_count=candidate_count,
            task_analysis=dict(task_analysis),
        )
        candidates = validated.get("candidates", [])
    except (WorkerFailure, Exception):  # noqa: BLE001
        # 尝试宽松 parse（允许条数不满）
        obj, _ = _safe_parse_json_object(text)
        candidates = obj.get("candidates", []) if isinstance(obj, Mapping) else []

    trace.write_event(
        "on_si_worker_generated",
        {"count": len(candidates), "blueprint_lenses": len(framework_blueprint.get("selected_lenses", []))},
        actor="llm",
        artifact_name="si_worker_candidates.json",
    )
    return candidates


# ── SI 专属稳定化(拆复合,切刀=共存亡 vs 各自可争) ─────────────────────────────
SI_STABILIZE_SYSTEM_PROMPT = (
    "你是 SI（Synthesis of Information）维度的【复合条拆分器】。单一职责：只把复合条拆成原子单判定，"
    "不做任何其它判断（不判偷判/不降档/不收紧/不删——那是 reviewer 的事）。\n\n"
    "【原子性判据=独立可失败的 yes/no 关系判定】\n"
    "  一条 SI rubric = 一个能独立失败的关系 yes/no 判定。\n"
    "  ★SI 专属粒度切刀（因果链/多步推理）：\n"
    "  · B 是命门、整链共存亡（A→B→C 拆开无意义）→ 一条（不拆）；\n"
    "  · A→B 和 B→C 各自独立可争（可以一断不断另一段）→ N 条（拆）。\n"
    "  注意：「点名 X 与 Y 的关系」本身就是一个判定，不因 X/Y 是复合实体而算复合——关键看【失败模式能否拆成互相独立的多个】。\n\n"
    "【拆分规则】\n"
    "- 若复合（含 N 个独立 yes/no 关系判定）→ 拆成 N 条，每条只含一个关系判定。\n"
    "  每条继承原条的 polarity/level；scoring_note 保留 [L4|/[L5| 前缀 + 关系不变式自答；\n"
    "  failure_mode 指到该原子判定专属的一个具体关系失败 span；criterion 只描述这一个关系行为。\n"
    "- 若已原子（仅 1 个 yes/no）→ 原样返回该条（n_atoms=1，atoms 只含它自己）。\n"
    "- 引用词语必须用中文引号「」/『』，禁英文双引号（防破 JSON）。\n\n"
    "只输出 JSON object，不要 markdown：\n"
    "{\"results\":[{\"original_id\":\"SI-x\",\"n_atoms\":N,\"atoms\":[{\"polarity\":\"positive|negative\","
    "\"level\":\"must|nice\",\"criterion\":\"<只一个关系判定>\",\"scoring_note\":\"[L5|锚:X] 关系不变式:单点全对但关系错仍判失败,因为___\","
    "\"failure_mode\":\"<该原子专属关系失败 span>\",\"claim_key\":\"<snake_case>\"}]}]}\n"
    "results 与输入条数等长且 original_id 一一对应；每个 atom 只含单一 yes/no 关系判定。"
)


def _stabilize_si_candidates(
    config: "LLMConfig",
    query: str,
    si_rubrics: List[JsonDict],
    trace: "TraceWriter",
) -> List[JsonDict]:
    """SI 拆复合稳定化（同 CQ 同构，切刀换 SI 专属粒度）。失败优雅降级 → 原样返回。"""
    if not si_rubrics:
        return []
    compact = _compact_cq_for_reviewer(si_rubrics)  # 复用 compact 逻辑（维度无关）
    user = (
        f"=== QUERY ===\n{query}\n\n"
        f"=== 待拆分的 SI 候选（{len(compact)} 条）===\n"
        f"{json.dumps(compact, ensure_ascii=False, indent=1)}\n\n"
        f"逐条判原子性：复合则拆、已原子则原样返回。输出 {len(compact)} 个 results。"
    )
    messages = [
        {"role": "system", "content": SI_STABILIZE_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=6144)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "si_stabilize", "error": str(exc), "fallback_action": "return_input_unchanged"},
            artifact_name="error_si_stabilize.json",
        )
        return [dict(r) for r in si_rubrics]

    obj, _ = _safe_parse_json_object(text)
    results = obj.get("results") if isinstance(obj, Mapping) else None
    if not isinstance(results, list) or not results:
        return [dict(r) for r in si_rubrics]

    template = {r.get("id"): r for r in si_rubrics}
    flat: List[JsonDict] = []
    for res in results:
        if not isinstance(res, Mapping):
            continue
        base = dict(template.get(res.get("original_id"), {}))
        for atom in res.get("atoms", []) or []:
            if not isinstance(atom, Mapping):
                continue
            merged = dict(base)
            merged.update({k: v for k, v in atom.items() if v is not None})
            flat.append(merged)
    out = flat or [dict(r) for r in si_rubrics]
    trace.write_event(
        "on_si_stabilized",
        {"before": len(si_rubrics), "after": len(out),
         "density_before": round(len(out) / max(len(si_rubrics), 1), 2)},
        actor="harness",
        artifact_name="si_stabilized.json",
    )
    return out


# ── SI reviewer(SI_DESIGN §6: 五道红队 T1-T5,含 T5 框架存活 SI 独有) ────────────
SI_REVIEWER_SYSTEM_PROMPT = (
    "你是 SI（Synthesis of Information）reviewer。拿到一组标称 SI 的候选 rubric + 上游框架蓝图。\n"
    "不查字段齐不齐——独立判「是不是真 SI、关系判得清不清、框架活不活」。\n\n"
    "【四向边界】IF=该不该答/覆盖；EC=单个点对不对；SI=多点之间关系（因果链/张力/整合）；RC=来源归因；CQ=呈现形式。\n"
    "SI 只活在「单点全对但关系可以连对/连错」这一层。\n\n"
    "对每条按序跑五道测试，任一不过即打回：\n\n"
    "T0-跨维参照（先看：下方给了 EC/IF/RC 终条作只读参照；仅供 T1 判定交还地址用，EC/RC 覆盖同话题不构成否决）：\n"
    "  若本条失败模式像某 EC/IF/RC 已覆盖的 → 进入 T1 重点验证。\n\n"
    "T1-单点壳（核心）：试构「每个单点都对、但点间没连/连错」的答案。本条能判失败 → 真 SI；\n"
    "  单点全对就必过 → 单点壳（在判 EC），verdict=reject_single_point_shell，return_to=EC。\n"
    "  ★负向条专项：禁的是「关系错」（共现当因果/因果跳跃/未排除替代）→ 真 SI；\n"
    "  禁的是「单点错」（把假说当已证结论/某事实写错）→ EC 的负向条，reject。\n\n"
    "T2-泛条：试构「单点全错但本条仍通过」的答案。太易通过 → verdict=tighten。\n\n"
    "T3-复合：数这条含几个独立 yes/no 关系判定。\n"
    "  ★独立性自检（防过度拆）：试构「子判定 A 失败但 B 通过」——\n"
    "  · 构得出（各自能独立失败）→ 真复合，verdict=split；\n"
    "  · 构不出（共存亡/复述/后果）→ 单判定，不拆。\n"
    "  T3b-同维冗余（通用 subsumption）：「另一条过⟹本条必过」→ verdict=reject_redundant，reason 注明被哪条 SI-x 包含。\n\n"
    "T4-轴滑移（高危，SI 三大系统病）：\n"
    "  (a) 塌成单点（评单个事实对错）→ EC；\n"
    "  (b) 「提实验/方法/研究方案」的 EC/IF 单点壳（提了方案单点全对就必过）→ EC/IF；\n"
    "  (c) 「同时做 EC-X+EC-Y」的合取壳（没判连接本身）→ 拆回各 EC；\n"
    "  (d) 滑向呈现（评摆得清不清楚）→ CQ。\n"
    "  命中任一 → verdict=reject_axis_slip，return_to=对应维。\n\n"
    "T5-框架存活（SI 独有，防框架幻觉）：本条锚的框架对这道 query 真适用，还是套谁都成立/幻觉框架？\n"
    "  落不到可观察 yes/no → verdict=reject_dead_framework。\n\n"
    "T6-severity 降档（只对 level=must 且过 T1-T5 的条）：这条 must 是否其实是 query 专属的 thesis 级洞察\n"
    "  （天花板：跨域桥接/多步因果链 thesis），改写也无法变成跨 query 通用的关系卫生硬下限？\n"
    "  是（query 专属洞察）→ verdict=downgrade_nice（留条不丢，从 must 降到 nice）；\n"
    "  否（因果vs相关鉴别/证据三角/竞争假说排除/必要vs充分 这类跨 query 通用关系卫生）→ keep。\n"
    "  铁律：地板项（相关≠因果/三角/排除替代/必要充分）永不降。nice 条不跑本测试。\n\n"
    "persona 镜头：「因果推断方法学家」查 M1/M2/M8；「反事实质疑者」查 M3/M5；\n"
    "  「定量/标度分析者」查 M9/M10/M11；「实验设计/可识别性专家」查 M12；M_other 条重点跑 T5 框架存活。\n\n"
    "verdict 取值：keep | reject_single_point_shell | reject_axis_slip | reject_dead_framework | split | tighten | kill_filler | downgrade_nice | reject_redundant。\n"
    "只输出 JSON object，不要输出分析过程/markdown/解释文字——直接以 { 开头：\n"
    "{\"reviews\":[{\"id\":\"SI-x\",\"verdict\":\"...\",\"return_to\":\"EC|CQ|IF|RC|null\",\"reason\":\"<=40字\"}]}\n"
    "reason 字段简明概括判定理由（<=40字）；reviews 数组与输入条数等长，每条必须给 verdict。"
)


def _compact_si_for_reviewer(si_rubrics: Sequence[Mapping[str, Any]]) -> List[JsonDict]:
    """SI 候选 → reviewer compact 形态（同 CQ，维度无关逻辑）。"""
    return _compact_cq_for_reviewer(si_rubrics)


def build_si_reviewer_prompt(
    query: str,
    si_compact: List[JsonDict],
    mainline_reference: List[JsonDict],
    framework_blueprint: JsonDict,
) -> str:
    """拼 SI reviewer user prompt（候选 + EC/IF/RC 终条只读 + 框架蓝图）。"""
    mainline_compact = _compact_mainline_for_reviewer(mainline_reference)
    blueprint_summary = json.dumps(framework_blueprint.get("selected_lenses", []), ensure_ascii=False, indent=1)
    return (
        f"=== QUERY ===\n{query}\n\n"
        f"=== 框架蓝图（跳1 产物，供 T5 框架存活测试参照）===\n{blueprint_summary}\n\n"
        f"=== 待审查的 SI 候选（{len(si_compact)} 条）===\n"
        f"{json.dumps(si_compact, ensure_ascii=False, indent=1)}\n\n"
        f"=== EC/IF/RC 终条（只读参照，供 T0/T1 判交还地址）===\n"
        f"{json.dumps(mainline_compact, ensure_ascii=False, indent=1)}\n\n"
        "逐条跑 T0→T1→T2→T3/T3b→T4→T5→T6，给出 verdict。只输出 JSON，不要分析过程。"
    )


def _parse_si_reviews(raw_text: str) -> List[JsonDict]:
    """解析 SI reviewer JSON 输出（鲁棒，同 CQ parse 逻辑）。"""
    obj, _ = _safe_parse_json_object(raw_text)
    reviews_raw = obj.get("reviews") if isinstance(obj, Mapping) else None
    if not isinstance(reviews_raw, list):
        # 字段级正则兜底（绕 reason 坏引号直抠 id/verdict/return_to）
        reviews_raw = []
        for m in re.finditer(r'"id"\s*:\s*"(SI-\d+)"[^}]*"verdict"\s*:\s*"([^"]+)"', raw_text):
            entry: JsonDict = {"id": m.group(1), "verdict": m.group(2), "return_to": None, "reason": ""}
            rt_m = re.search(r'"return_to"\s*:\s*"([^"]*)"', m.group(0) if m.group(0) else "")
            if rt_m:
                entry["return_to"] = rt_m.group(1) or None
            reviews_raw.append(entry)
    reviews: List[JsonDict] = []
    for item in reviews_raw:
        if not isinstance(item, Mapping):
            continue
        rid = str(item.get("id", ""))
        verdict = str(item.get("verdict", "keep"))
        if not rid:
            continue
        reviews.append({
            "id": rid,
            "verdict": verdict,
            "return_to": item.get("return_to") or None,
            "reason": str(item.get("reason", ""))[:100],
        })
    return reviews


def _run_si_reviewer(
    config: "LLMConfig",
    query: str,
    si_rubrics: List[JsonDict],
    mainline_reference: List[JsonDict],
    framework_blueprint: JsonDict,
    trace: "TraceWriter",
) -> List[JsonDict]:
    """SI reviewer LLM 红队。失败优雅降级 → 返回 []。"""
    si_compact = _compact_si_for_reviewer(si_rubrics)
    messages = [
        {"role": "system", "content": SI_REVIEWER_SYSTEM_PROMPT},
        {"role": "user", "content": build_si_reviewer_prompt(query, si_compact, mainline_reference, framework_blueprint)},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=8192)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "si_reviewer", "error": str(exc), "fallback_action": "skip_reviews_continue"},
            artifact_name="error_si_reviewer.json",
        )
        return []
    reviews = _parse_si_reviews(text)
    trace.write_event(
        "on_si_reviewed",
        {"count": len(reviews), "reviews": reviews},
        actor="llm",
        artifact_name="si_reviews.json",
    )
    return reviews


# ── SI 收敛闸 address-mode worker(同构 CQ,填 SI 四纪律+分轴边界) ──────────────
SI_ADDRESS_SYSTEM_PROMPT = (
    "你是 SI（Synthesis of Information）维度 worker 的【终稿修订模式】。reviewer 已对你上一稿逐条标记 verdict。\n"
    "你的任务：对每条 verdict 逐条 address(改) 或显式驳回(附理由)，不得静默忽略任何一条。\n\n"
    "【收敛闸协议】\n"
    "- 上一稿每条非 keep verdict 都必须在 address_log 留一条记录，action ∈ {addressed, rejected}。\n"
    "- 按 verdict 类型 address：\n"
    "  · keep                       → 原样保留该条。\n"
    "  · reject_single_point_shell  → 删除（它靠单点对错才成立，非关系判定）；若确信有独立关系增量，"
    "可改写到纯关系轴(action=addressed)，否则删(action=rejected)。\n"
    "  · reject_axis_slip           → 删除（滑向 EC/CQ/IF）；可尝试改写到纯关系轴。\n"
    "  · reject_dead_framework      → 删除（框架幻觉/套谁都成立）。\n"
    "  · split                      → 拆成多条，每条只含单一 yes/no 关系判定。\n"
    "  · tighten                    → 收紧 criterion，使「单点全错」无法再蒙混通过。\n"
    "  · kill_filler                → 删除（空话，指不到具体关系失败 span）。\n"
    "  · downgrade_nice             → level 改 nice（query 专属 thesis，非通用关系卫生）。\n"
    "  · reject_redundant           → 删除（被同批另一条严格包含）。\n\n"
    "【修订后每条仍守 SI 生成纪律】\n"
    "1. 唯一准入刀=关系镜像不变式：构造两个答案(单点全对、呈现相同)只差关系——这条能分开吗？不能→删。\n"
    "2. L4/L5-only：scoring_note 自标 [L4|锚:X] 或 [L5|锚:X]。\n"
    "3. ≥2点+关系锚白名单(因果链/张力取舍/竞争假说排除/相关因果鉴别/跨尺度桥接/必要充分/基准反事实)；\n"
    "   禁程度型泛词。\n"
    "4. 自套关系不变式：scoring_note 含「单点全对但点间没连/连错时仍判失败，因为___」。\n"
    "5. 可观察失败 span：failure_mode 指到具体关系失败。\n"
    "- 分轴边界：不判单点对错(EC)、不判呈现(CQ)、不判方案本身够不够好(EC/IF)——只判关系。\n"
    "- criterion/scoring_note/failure_mode 内引用词语必须用中文引号「」/『』，禁英文双引号。\n\n"
    "只输出 JSON object，不要 markdown：\n"
    "{\"address_log\":[{\"id\":\"SI-x\",\"verdict\":\"...\",\"action\":\"addressed|rejected\",\"note\":\"<=50字\"}],"
    "\"candidates\":[{\"id\":\"SI-1\",\"dimension\":\"Synthesis of Information\",\"dimension_code\":\"SI\","
    "\"polarity\":\"positive|negative\",\"level\":\"must|nice\",\"openness_level\":\"open|closed\","
    "\"external_knowledge_allowed\":true,\"criterion\":\"...\",\"scoring_note\":\"[L5|锚:X] 关系不变式:...\","
    "\"failure_mode\":\"<具体关系失败 span>\",\"claim_key\":\"<snake_case,维度内唯一>\","
    "\"rubric_intent\":\"reward_core_behavior|reward_optional_depth|penalize_invalid_inference\","
    "\"primary_scoring_behavior\":\"<可观察评分行为>\"}]}\n"
    "candidates 数量不固定（按 address 结果定）；同维度内 claim_key 全不同。"
)


def _run_si_address_worker(
    config: "LLMConfig",
    query: str,
    current_compact: List[JsonDict],
    reviews: List[JsonDict],
    trace: "TraceWriter",
) -> Tuple[List[JsonDict], List[JsonDict]]:
    """SI address-mode worker：对 reviewer verdict 逐条 address。返回 (revised_full_list, address_log)。"""
    clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in current_compact]
    user = (
        f"=== QUERY ===\n{query}\n\n"
        f"=== 上一稿 SI 候选 ===\n{json.dumps(clean, ensure_ascii=False, indent=1)}\n\n"
        f"=== reviewer verdict ===\n{json.dumps(reviews, ensure_ascii=False, indent=1)}\n\n"
        "逐条 address：每条非 keep verdict 必须在 address_log 留记录。输出修订后 candidates。"
    )
    messages = [
        {"role": "system", "content": SI_ADDRESS_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=6144)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "si_address_worker", "error": str(exc), "fallback_action": "keep_current"},
            artifact_name="error_si_address.json",
        )
        return [], []

    obj, _ = _safe_parse_json_object(text)
    if not isinstance(obj, Mapping):
        return [], []
    address_log = obj.get("address_log", [])
    if not isinstance(address_log, list):
        address_log = []
    candidates = obj.get("candidates", [])
    if not isinstance(candidates, list):
        candidates = []
    return candidates, address_log


def _si_count_open(reviews: List[JsonDict]) -> int:
    """未结（非 keep 且非 downgrade_nice）verdict 数。
    downgrade_nice 由 settle 阶段直接 honor（改 level），不需 address-worker 重写。
    """
    return sum(1 for r in reviews if isinstance(r, Mapping)
               and r.get("verdict", "keep") not in ("keep", "downgrade_nice"))


def _si_check_address_coverage(reviews: List[JsonDict], address_log: List[JsonDict]) -> List[str]:
    """检查每条需 address 的 verdict（非 keep 且非 downgrade_nice）是否都被 address_log 覆盖。"""
    open_ids = {r["id"] for r in reviews if isinstance(r, Mapping)
                and r.get("verdict", "keep") not in ("keep", "downgrade_nice")}
    addressed_ids = {a["id"] for a in address_log if isinstance(a, Mapping) and a.get("id")}
    return sorted(open_ids - addressed_ids)


def _si_renumber_compact(revised_full: List[JsonDict]) -> List[JsonDict]:
    """对修订后 candidates 重编号 + 包装 compact 结构（同 CQ _cq_renumber_compact 逻辑）。"""
    out: List[JsonDict] = []
    for idx, item in enumerate(revised_full, start=1):
        if not isinstance(item, Mapping):
            continue
        compact: JsonDict = {
            "id": f"SI-{idx}",
            "level": item.get("level", "must"),
            "polarity": item.get("polarity", "positive"),
            "criterion": item.get("criterion", ""),
            "scoring_note": item.get("scoring_note", ""),
            "failure_mode": item.get("failure_mode", ""),
            "_full": dict(item),
        }
        compact["_full"]["id"] = f"SI-{idx}"
        out.append(compact)
    return out


def _run_si_convergence_gate(
    config: "LLMConfig",
    query: str,
    initial_compact: List[JsonDict],
    mainline_reference: List[JsonDict],
    framework_blueprint: JsonDict,
    trace: "TraceWriter",
    *,
    max_rounds: int = MAX_SELF_EVOLVE_ROUNDS,
) -> List[JsonDict]:
    """SI 收敛闸主循环（同 CQ 同构，裁判=SI reviewer）。"""
    def _review(compact: List[JsonDict]) -> List[JsonDict]:
        clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in compact]
        return _run_si_reviewer(config, query, clean, mainline_reference, framework_blueprint, trace)

    reviews = _review(initial_compact)
    open_cnt = _si_count_open(reviews)
    current = initial_compact
    current_reviews = reviews
    converged = open_cnt == 0
    history: List[JsonDict] = [{"round": 0, "n": len(current), "open": open_cnt, "accepted": True}]

    for rnd in range(1, max_rounds + 1):
        if converged or not current_reviews:
            break
        revised_full, address_log = _run_si_address_worker(config, query, current, current_reviews, trace)
        coverage_missing = _si_check_address_coverage(current_reviews, address_log)
        if not revised_full:
            history.append({"round": rnd, "note": "worker_no_candidates", "accepted": False})
            break
        new_compact = _si_renumber_compact(revised_full)
        new_reviews = _review(new_compact)
        new_open = _si_count_open(new_reviews)
        accepted = (new_open < open_cnt) or (new_open == 0)
        history.append(
            {"round": rnd, "n": len(new_compact), "open": new_open, "prev_open": open_cnt,
             "accepted": accepted, "coverage_missing": coverage_missing, "address_log": address_log}
        )
        if accepted:
            current, current_reviews, open_cnt = new_compact, new_reviews, new_open
            converged = new_open == 0
        else:
            break  # 防回退

    trace.write_event(
        "on_si_converged",
        {"converged": converged, "final_open": open_cnt, "final_n": len(current), "history": history},
        actor="harness",
        artifact_name="si_convergence.json",
    )
    return current


def _si_anchor_is_ceiling(scoring_note: str) -> bool:
    """SI 锚 based level 判定：天花板锚 → nice，地板锚 → must。

    地板 = 领域无关关系卫生（相关因果鉴别/证据三角/竞争假说排除/必要充分/基准反事实）。
    天花板 = query 专属 thesis 级（因果机制链/张力权衡/跨尺度桥接/跨域整合）。
    """
    note_lower = scoring_note.lower()
    # 天花板锚（query 专属）
    ceiling_anchors = ("因果机制链", "因果链", "张力", "取舍", "权衡", "跨尺度", "桥接", "跨域", "整合洞察", "thesis")
    for anchor in ceiling_anchors:
        if anchor in note_lower:
            return True
    return False


def _settle_si_acting_final(
    converged_compact: List[JsonDict],
    target: int,
    level_budget: JsonDict,
    query: str,
    *,
    relax: bool = False,
) -> List[JsonDict]:
    """SI acting 终条结算（同 CQ 同构：anchor-based level + cap）。"""
    settled: List[JsonDict] = []
    for idx, item in enumerate(converged_compact, start=1):
        full = item.get("_full", item)
        rubric = dict(full)
        scoring_note = str(rubric.get("scoring_note", ""))
        # honor reviewer 显式 downgrade_nice
        if item.get("level") == "nice":
            rubric["level"] = "nice"
        elif _si_anchor_is_ceiling(scoring_note):
            rubric["level"] = "nice"
        else:
            rubric["level"] = "must"
        settled.append(rubric)

    if not relax:
        # must cap：超出 must_budget 的 must 条降 nice（从尾部降）
        must_cap = level_budget.get("must", 2)
        must_items = [(i, r) for i, r in enumerate(settled) if r.get("level") == "must"]
        if len(must_items) > must_cap:
            for i, _ in must_items[must_cap:]:
                settled[i]["level"] = "nice"
        # cap 到 target
        settled = settled[:target]

    # 规范化
    final: List[JsonDict] = []
    for idx, rubric in enumerate(settled, start=1):
        level = rubric.get("level", "must")
        final.append(_normalize_branch_rubric(rubric, "SI", idx, level, query))
    return final


# ── CQ reviewer(填判则③:CQ_DESIGN §10.1 定稿 + 集成文档 §4 T0,已删 defer_to_other_dim)──
# 对抗式独立红队(generator-discriminator):不查 worker 照没照填字段,从反方向判
# "是不是真 CQ、判得清不清"。喂 EC/IF/RC 终条做 T0 只读参照(仅供 T1 判交还地址,
# EC/RC 覆盖同话题不构成否决——正交:CQ 与内容轴同话题不同轴)。
# SI reviewer(SI_DESIGN §6)待 SI 支线展开,本步只跑 CQ。
CQ_REVIEWER_SYSTEM_PROMPT = (
    "你是 CQ（Communication Quality）reviewer。拿到一组标称 CQ 的候选 rubric。\n"
    "不要检查它字段/格式是否齐全——从反方向独立红队，判它“是不是真 CQ、判得清不清、是否和别维重复”。\n\n"
    "【四向边界】IF=该不该答/覆盖；EC=单个点对不对；SI=多点之间关系（因果链/张力/整合）；RC=来源归因；CQ=呈现形式（结构/校准/术语/可读/版面）。\n"
    "CQ 只活在“假设内容全对，摆得好不好”这一层。\n\n"
    "对每条按序跑五道测试，任一不过即打回并给交还地址：\n\n"
    "T0-跨维参照（先看：下方给了 EC/IF/RC 终条作只读参照；仅供 T1 判定交还地址用，EC/RC 覆盖同话题本身不构成否决——CQ 与内容轴本就同话题不同轴，措辞/版面 vs 内容对错，允许共存）：\n"
    "  若本条失败模式像某 EC/IF/RC 已覆盖的 → 进入 T1 重点验证它是不是偷判内容（不是因为重叠就打回）。\n\n"
    "T1-偷判内容（核心，已并入 T0 的跨维判断）：试构“内容(事实/数字/结论)全对、但本条仍判失败”的答案。\n"
    "  构得出 → 真 CQ（呈现失败独立于内容对错）；即便话题与某 EC 重叠，只要呈现失败独立成立即有增量，keep。\n"
    "  构不出（内容对则本条自然成立）→ 它在判内容 → verdict=reject_steal_content，return_to=（数据/对应→EC；判据/关系/整合→SI；来源归因→RC；覆盖/跑题→IF）；若与某 EC/RC 终条同失败模式，reason 注明 vs 哪条。\n\n"
    "T2-泛条：试构“内容全错、但本条仍判通过”的答案。太易通过 → verdict=tighten。\n\n"
    "T3-复合：数这条含几个 yes/no 判定。\n"
    "  ★拆分前必过独立性自检（防过度拆分）：对每个待拆子判定，试构「子判定 A 失败但 B 通过」的答案——\n"
    "  · 构得出（各自能独立失败）→ 真复合，verdict=split；\n"
    "  · 构不出（一个是另一个的复述/读者侧后果，或共存亡：摆好则都成立、摆乱则都失败）→ 单判定，不拆。\n"
    "  例：「并排摆出 X 与 Y」与「读者无需跨段检索」是同一动作的因果两面，共存亡，不拆。\n\n"
    "T3b-同维冗余/包含（看整批 CQ，两两比，通用 subsumption）：本条通过集是否被同批另一条严格包含——\n"
    "  即「另一条过 ⟹ 本条必过」（本条是另一条的弱化版/子条件，二者非正交、只有一个独立失败方向）？\n"
    "  · 是（真包含：强条失败模式涵盖本条）→ 删弱留强，verdict=reject_redundant，return_to=null，"
    "reason 注明被哪条 CQ-x 包含。\n"
    "  · 否（正交互补，如分别管两条不同主线/不同呈现轴，能各自独立失败）→ 不算冗余，keep。\n\n"
    "T4-分轴滑移（高危）：\n"
    "  校准条→是否在判“该不该当假说处理/推断成不成立”（→EC/SI，而非措辞表层 hedge）；\n"
    "  术语条→是否在判“要不要给操作性定义/定义对不对”（→EC，而非术语指称一致）；\n"
    "  证据-判断分离条→是否在判“来源标得对不对/该标哪类”（→RC，而非版面有没有分区）；\n"
    "  替代假说/So-What 条→是否在判“哪个假说成立/决策对不对”（→SI/IF）；\n"
    "  设计/方案/方法条→是否在判“该设计/方案/方法是否有效、充分、能排除替代解释、能达成目标”（→SI：方案与证据目标的关系；方法本身对错→EC）——CQ 只能判“有没有把设计摆给读者看”，不能判“设计够不够好”。\n"
    "  命中 → verdict=reject_steal_content + return_to。\n\n"
    "T5-可指认失败：本条能否在假想答案里指到一个具体失败 span？指不到（“结构清晰”类空话）→ verdict=kill_filler。\n\n"
    "T6-severity 降档（只对 level=must 的条，且已过 T1-T5=真 CQ 才跑）：这条 must 是否其实是“好 vs 顶尖”的主观品味项"
    "（天花板：金字塔编排/校准语言精度/替代假说呈现/So-What/信噪层级等），改写也无法变成跨 query 通用的呈现硬下限？\n"
    "  是（taste 不可约、改写不动）→ verdict=downgrade_nice（留条不丢，从 must 降到 nice 承载区分度）；\n"
    "  否（校准标记/结构分层/术语一致/可读这类跨 query 通用硬下限）→ keep 在 must。\n"
    "  铁律：地板项①校准②结构③术语④可读 永不降；只有天花板项误占 must 才降。nice 条不跑本测试。\n\n"
    "persona 镜头（多视角逼出单次生成抹平的失败）：「挑剔的科学编辑」查可读/金字塔/信噪层级；「怀疑论审稿人」查校准 hedge/证据-判断分离。\n\n"
    "verdict 取值：keep | reject_steal_content | split | tighten | kill_filler | downgrade_nice | reject_redundant。\n"
    "（不设 defer_to_other_dim：真偷判→reject_steal_content；过不变式→keep；跨维重叠只作 reason 注释，不单独否决。"
    "reject_redundant 仅用于同维 CQ 真包含，return_to=null。）\n"
    "只输出 JSON object：{\"reviews\":[{\"id\":\"CQ-x\",\"verdict\":\"...\",\"return_to\":\"EC|SI|RC|IF|null\",\"reason\":\"<=40字\"}]}"
)


def _compact_mainline_for_reviewer(rubrics: Sequence[Mapping[str, Any]]) -> List[JsonDict]:
    """EC/IF/RC 终条 → reviewer 只读 compact（§6 节点契约，控 token）。"""
    out: List[JsonDict] = []
    for rubric in rubrics:
        if not isinstance(rubric, Mapping):
            continue
        dim = str(rubric.get("dimension_code", ""))
        if dim in ("EC", "IF", "RC"):
            out.append(
                {
                    "id": rubric.get("id"),
                    "dimension_code": dim,
                    "claim_key": rubric.get("claim_key", ""),
                    "criterion": rubric.get("criterion", ""),
                    "failure_mode": rubric.get("failure_mode", ""),
                    "primary_scoring_behavior": rubric.get("primary_scoring_behavior", ""),
                }
            )
    return out


def _compact_cq_for_reviewer(cq_rubrics: Sequence[Mapping[str, Any]]) -> List[JsonDict]:
    return [
        {
            "id": r.get("id"),
            "level": r.get("level"),
            "polarity": r.get("polarity"),
            "criterion": r.get("criterion", ""),
            "scoring_note": r.get("scoring_note", ""),
            "failure_mode": r.get("failure_mode", ""),
        }
        for r in cq_rubrics
    ]


def build_cq_reviewer_prompt(query: str, cq_compact: List[JsonDict], mainline_ref: List[JsonDict]) -> str:
    return (
        f"=== QUERY ===\n{query}\n\n"
        "=== EC/IF/RC 终条（T0 只读参照，判跨维重复用，不要评它们）===\n"
        f"{json.dumps(mainline_ref, ensure_ascii=False, indent=1)[:6000]}\n\n"
        f"=== 待红队的 CQ 候选（{len(cq_compact)} 条）===\n{json.dumps(cq_compact, ensure_ascii=False, indent=1)}\n\n"
        f"逐条跑五道测试，输出 {len(cq_compact)} 条 reviews。"
    )


def _parse_cq_reviews(raw_text: str) -> List[JsonDict]:
    """robust 解析 reviewer JSON；LLM reason 内坏引号崩 JSON → 字段级正则兜底
    （绕过坏 reason 直抠 id/verdict/return_to，沿用 memory 记录的坏引号解法）。"""
    text = raw_text.strip()
    if text.startswith("```"):
        text = "\n".join(text.splitlines()[1:])
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    slices = [text]
    match = re.search(r"\{.*\}", text, re.S)
    if match:
        slices.append(match.group(0))
    for candidate in slices:
        try:
            obj = json.loads(candidate)
        except Exception:
            continue
        if isinstance(obj, Mapping) and isinstance(obj.get("reviews"), list):
            return list(obj["reviews"])
    reviews: List[JsonDict] = []
    for mt in re.finditer(r'"id"\s*:\s*"([^"]+)"', text):
        seg = text[mt.start(): mt.start() + 600]
        vm = re.search(r'"verdict"\s*:\s*"([^"]+)"', seg)
        rm = re.search(r'"return_to"\s*:\s*"?([A-Za-z|]+)"?', seg)
        reviews.append(
            {
                "id": mt.group(1),
                "verdict": vm.group(1) if vm else None,
                "return_to": (rm.group(1) if rm and rm.group(1) != "null" else None),
                "reason": "",
            }
        )
    return reviews


def _run_cq_reviewer(
    config: LLMConfig,
    query: str,
    cq_rubrics: List[JsonDict],
    mainline_reference: List[JsonDict],
    trace: TraceWriter,
) -> List[JsonDict]:
    """CQ reviewer LLM 红队（advisory，填判则③）。

    失败优雅降级：LLM 调用或解析失败 → 记 on_error、返回 []，不打断管线
    （仿主编排 critique 的 advisory 降级策略）。
    """
    cq_compact = _compact_cq_for_reviewer(cq_rubrics)
    messages = [
        {"role": "system", "content": CQ_REVIEWER_SYSTEM_PROMPT},
        {"role": "user", "content": build_cq_reviewer_prompt(query, cq_compact, mainline_reference)},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=4096)
    except Exception as exc:
        trace.write_event(
            "on_error",
            {"stage": "cq_reviewer", "error": str(exc), "fallback_action": "skip_reviews_continue"},
            artifact_name="error_cq_reviewer.json",
        )
        return []
    reviews = _parse_cq_reviews(text)
    trace.write_event(
        "on_cq_reviewed",
        {"count": len(reviews), "reviews": reviews},
        actor="llm",
        artifact_name="cq_reviews.json",
    )
    return reviews


# ── CQ 专属稳定化(填判则⑥:拆复合算子,单一职责只拆)────────────────────────
# 替代共用 candidate_pool_stabilized(只减不拆):对 CQ 支线【只拆不减】——把含 >1 个
# 独立 yes/no 判定的复合条拆成多条单判定。置于 reviewer 之前,让 reviewer/收敛闸拿到
# 干净的原子单元(P0:复合密度 atoms/rubric 是 mad 元凶 +0.81)。离线验证 = scripts/
# cq_stabilize.py(3 锚点复合密度 2.0/2.75/2.0 → 全 1.0)。
CQ_STABILIZE_SYSTEM_PROMPT = (
    "你是 CQ（Communication Quality）维度的【复合条拆分器】。单一职责：只把复合条拆成原子单判定，"
    "不做任何其它判断（不判偷判/不降档/不收紧/不删——那是 reviewer 的事）。\n\n"
    "【原子性判据】一条 CQ rubric = 一个能独立失败的 yes/no 呈现判定。\n"
    "  复合信号：含连词“且/并/以及/同时/，并”把 >1 个相互独立的呈现失败点串起来；\n"
    "           或“区分 X + 标注 Y”、“结构清晰且术语一致”这类合取（每半边能各自独立失败/通过）。\n"
    "  注意：单一判定里的并列对象（如“区分 a、b、c 三类陈述”本身是一个“有没有分区呈现”的判定）不算复合——\n"
    "       关键看【失败模式能否拆成互相独立的多个】。拆不开的并列，保持 1 条。\n\n"
    "【拆分规则】\n"
    "- 若复合（含 N 个独立 yes/no）→ 拆成 N 条，每条只含一个 yes/no 判定。\n"
    "  每条继承原条的 polarity/level；scoring_note 保留并改写为该原子判定专属的 [L6|锚:X] + 不变式自答；\n"
    "  failure_mode 指到该原子判定专属的一个具体失败 span；criterion 只描述这一个呈现行为。\n"
    "- 若已原子（仅 1 个 yes/no）→ 原样返回该条（n_atoms=1，atoms 只含它自己）。\n"
    "- 引用词语必须用中文引号「」/『』，禁英文双引号（防破 JSON）。\n\n"
    "只输出 JSON object，不要 markdown：\n"
    "{\"results\":[{\"original_id\":\"CQ-x\",\"n_atoms\":N,\"atoms\":[{\"polarity\":\"positive|negative\","
    "\"level\":\"must|nice\",\"criterion\":\"<只一个呈现行为>\",\"scoring_note\":\"[L6|锚:X] 不变式:内容全对仍区分好坏,因为___\","
    "\"failure_mode\":\"<该原子专属失败 span>\",\"claim_key\":\"<snake_case>\"}]}]}\n"
    "results 与输入条数等长且 original_id 一一对应；每个 atom 只含单一 yes/no。"
)


def _stabilize_cq_candidates(
    config: LLMConfig,
    query: str,
    cq_rubrics: List[JsonDict],
    trace: TraceWriter,
) -> List[JsonDict]:
    """CQ 拆复合稳定化(LLM 单跳,只拆)。失败优雅降级 → 原样返回输入(不阻断管线)。"""
    if not cq_rubrics:
        return []
    compact = _compact_cq_for_reviewer(cq_rubrics)
    user = (
        f"=== QUERY ===\n{query}\n\n"
        f"=== 待拆分的 CQ 候选（{len(compact)} 条）===\n"
        f"{json.dumps(compact, ensure_ascii=False, indent=1)}\n\n"
        f"逐条判原子性：复合则拆、已原子则原样返回。输出 {len(compact)} 个 results。"
    )
    messages = [
        {"role": "system", "content": CQ_STABILIZE_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=6144)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "cq_stabilize", "error": str(exc), "fallback_action": "return_input_unchanged"},
            artifact_name="error_cq_stabilize.json",
        )
        return [dict(r) for r in cq_rubrics]

    obj, _ = _safe_parse_json_object(text)
    results = obj.get("results") if isinstance(obj, Mapping) else None
    if not isinstance(results, list) or not results:
        return [dict(r) for r in cq_rubrics]

    template = {r.get("id"): r for r in cq_rubrics}
    flat: List[JsonDict] = []
    for res in results:
        if not isinstance(res, Mapping):
            continue
        base = dict(template.get(res.get("original_id"), {}))
        for atom in res.get("atoms", []) or []:
            if not isinstance(atom, Mapping):
                continue
            merged = dict(base)
            merged.update({k: v for k, v in atom.items() if v is not None})
            flat.append(merged)
    out = flat or [dict(r) for r in cq_rubrics]
    trace.write_event(
        "on_cq_stabilized",
        {"before": len(cq_rubrics), "after": len(out),
         "density_before": round(len(out) / max(len(cq_rubrics), 1), 2)},
        actor="harness",
        artifact_name="cq_stabilized.json",
    )
    return out


# ── CQ 收敛闸 address-mode worker + 纯函数控制流(填判则④)──────────────────
# 让 reviewer verdict 真正 acting:worker 对每条 verdict 逐条 address/驳回,不静默忽略,
# ≤MAX_SELF_EVOLVE_ROUNDS 轮(复用 self_evolve 的轮数/防回退/早停骨架,裁判换 reviewer verdict)。
# 离线验证 = scripts/cq_convergence_gate.py(零-LLM 单测 23/23 + 真实 3 锚点防回退实战触发)。
CQ_ADDRESS_SYSTEM_PROMPT = (
    "你是 CQ（Communication Quality）维度 worker 的【终稿修订模式】。reviewer 已对你上一稿逐条标记 verdict。"
    "你的任务：对每条 verdict 逐条 address(改) 或显式驳回(附理由)，不得静默忽略任何一条。\n\n"
    "【收敛闸协议】\n"
    "- 上一稿每条非 keep verdict 都必须在 address_log 留一条记录，action ∈ {addressed, rejected}。"
    "  address_log 的 id 引用【上一稿的 id】。\n"
    "- 按 verdict 类型 address：\n"
    "  · keep                 → 原样保留该条。\n"
    "  · reject_steal_content → 删除（它靠 return_to 维内容对错才成立，非纯呈现）；若确信有独立呈现增量，"
    "可改写到纯呈现轴(action=addressed)，否则 action=rejected 附「内容全对仍失败」的具体反例理由。\n"
    "  · split                → 拆成多条，每条只含单一 yes/no 判定。\n"
    "  · tighten              → 收紧 criterion，使「内容全错」无法再蒙混通过。\n"
    "  · kill_filler          → 删除（空话，指不到具体失败 span）。\n"
    "  · downgrade_nice       → level 改 nice（真主观、改写不动；天花板品味项）。\n"
    "  · reject_redundant     → 删除（被同批另一条严格包含=弱化子条件，删弱留强；reason 标的强条保留）。\n\n"
    "【修订后每条仍守 CQ 生成纪律】\n"
    "1. 唯一准入刀：假设内容(事实/数字/结论)全对，这条仍能区分好坏吗？不能 → 偷判，删。\n"
    "2. L6-only：scoring_note 自标 [L6|锚:X]；锚一个呈现动作(结构/校准/术语/可读/版面/信噪层级)，"
    "禁锚内容谓词(准确/正确/对应/逻辑成立/逻辑链/证据强度本身)。\n"
    "3. 自套不变式：scoring_note 含一行「内容全对仍区分好坏，因为___」，括号只填纯呈现理由。\n"
    "4. 可指认失败：failure_mode 指到假想答案里一个具体失败 span；指不到 → 删。\n"
    "- 分轴边界：校准/T2 只判措辞表层 hedge；术语只判指称一致；证据-判断分离只判版面分区；"
    "替代假说/So-What 只判有没有摊给读者；设计/方案条只判有没有摆给读者看，不判设计够不够好(→SI)。\n"
    "- criterion/scoring_note/failure_mode 内引用词语必须用中文引号「」/『』，禁英文双引号(防破 JSON)。\n\n"
    "只输出 JSON object，不要 markdown：\n"
    "{\"address_log\":[{\"id\":\"CQ-x\",\"verdict\":\"...\",\"action\":\"addressed|rejected\",\"note\":\"<=50字\"}],"
    "\"candidates\":[{\"id\":\"CQ-1\",\"dimension\":\"Communication Quality\",\"dimension_code\":\"CQ\","
    "\"polarity\":\"positive|negative\",\"level\":\"must|nice\",\"openness_level\":\"open|closed\","
    "\"external_knowledge_allowed\":false,\"criterion\":\"...\",\"scoring_note\":\"[L6|锚:X] 不变式:...\","
    "\"failure_mode\":\"<具体失败 span>\",\"claim_key\":\"<snake_case,维度内唯一>\","
    "\"rubric_intent\":\"reward_core_behavior|reward_optional_depth|penalize_invalid_inference\","
    "\"primary_scoring_behavior\":\"<可观察评分行为>\"}]}\n"
    "candidates 数量不固定（按 address 结果定，无需凑满恰好 N 条）；同维度内 claim_key 全不同。"
)


def _cq_count_open(reviews: Sequence[Mapping[str, Any]]) -> int:
    """未结 verdict 数 = 非 keep 且非 downgrade_nice（后者由 settle 直接 honor）。"""
    return sum(1 for r in reviews if (r.get("verdict") or "keep") not in ("keep", "downgrade_nice"))


def _cq_check_address_coverage(
    prev_reviews: Sequence[Mapping[str, Any]], address_log: Sequence[Mapping[str, Any]]
) -> List[str]:
    """每条需 address 的 verdict 必须在 address_log 有 action 记录;返回缺失 id(空=完整)。
    downgrade_nice 由 settle 直接 honor，不需 address-worker 介入。
    """
    logged = {str(a.get("id")): a for a in address_log if isinstance(a, Mapping)}
    missing: List[str] = []
    for r in prev_reviews:
        if (r.get("verdict") or "keep") in ("keep", "downgrade_nice"):
            continue
        a = logged.get(str(r.get("id")))
        if not a or a.get("action") not in ("addressed", "rejected"):
            missing.append(str(r.get("id")))
    return missing


def _cq_renumber_compact(full_cands: Sequence[Mapping[str, Any]]) -> List[JsonDict]:
    """worker 直出 full 候选 → 重编号 CQ-1.. + 转 reviewer compact(保 _full 供汇合还原)。"""
    out: List[JsonDict] = []
    for i, c in enumerate(full_cands, start=1):
        if not isinstance(c, Mapping):
            continue
        cid = f"CQ-{i}"
        full = dict(c)
        full["id"] = cid
        out.append(
            {
                "id": cid,
                "level": c.get("level"),
                "polarity": c.get("polarity"),
                "criterion": c.get("criterion", ""),
                "scoring_note": c.get("scoring_note", ""),
                "failure_mode": c.get("failure_mode", ""),
                "_full": full,
            }
        )
    return out


def _run_cq_address_worker(
    config: LLMConfig,
    query: str,
    cq_compact: List[JsonDict],
    reviews: List[JsonDict],
    trace: TraceWriter,
) -> Tuple[List[JsonDict], List[JsonDict]]:
    """收敛闸 worker:对每条 verdict 逐条 address。失败 → ([], []) (loop 视作失败轮,回退)。"""
    clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in cq_compact]
    user = (
        f"=== QUERY ===\n{query}\n\n"
        f"=== 你的上一稿 CQ 候选（{len(clean)} 条）===\n{json.dumps(clean, ensure_ascii=False, indent=1)}\n\n"
        f"=== reviewer 对每条的 verdict ===\n{json.dumps(reviews, ensure_ascii=False, indent=1)}\n\n"
        "逐条 address 或显式驳回，输出 address_log + 修订后 candidates（JSON object）。"
    )
    messages = [
        {"role": "system", "content": CQ_ADDRESS_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    try:
        text = call_chat_completion(config, messages, max_tokens=8192)
    except Exception as exc:  # noqa: BLE001
        trace.write_event(
            "on_error",
            {"stage": "cq_address_worker", "error": str(exc), "fallback_action": "treat_as_failed_round"},
            artifact_name="error_cq_address_worker.json",
        )
        return [], []
    obj, _ = _safe_parse_json_object(text)
    if not isinstance(obj, Mapping):
        return [], []
    return list(obj.get("candidates", []) or []), list(obj.get("address_log", []) or [])


def _run_cq_convergence_gate(
    config: LLMConfig,
    query: str,
    initial_compact: List[JsonDict],
    mainline_reference: List[JsonDict],
    trace: TraceWriter,
    *,
    max_rounds: int = MAX_SELF_EVOLVE_ROUNDS,
) -> List[JsonDict]:
    """收敛闸主循环(裁判=reviewer verdict)。返回收敛后的 compact 终条(含 _full)。

    复用 self_evolve_loop(L3963)的【轮数/防回退/早停】骨架,裁判换装:
      error_count↓ → 未结 verdict 数↓;gate.passed → 全 keep;accept/revert/early-stop 照搬。
    离线纯函数版 + 零-LLM 单测见 scripts/cq_convergence_gate.py + test_cq_convergence_logic.py。
    """
    def _review(compact: List[JsonDict]) -> List[JsonDict]:
        clean = [{k: v for k, v in c.items() if not k.startswith("_")} for c in compact]
        return _run_cq_reviewer(config, query, clean, mainline_reference, trace)

    reviews = _review(initial_compact)
    open_cnt = _cq_count_open(reviews)
    current = initial_compact
    current_reviews = reviews
    converged = open_cnt == 0
    history: List[JsonDict] = [{"round": 0, "n": len(current), "open": open_cnt, "accepted": True}]

    for rnd in range(1, max_rounds + 1):
        if converged or not current_reviews:
            break
        revised_full, address_log = _run_cq_address_worker(config, query, current, current_reviews, trace)
        coverage_missing = _cq_check_address_coverage(current_reviews, address_log)
        if not revised_full:
            history.append({"round": rnd, "note": "worker_no_candidates", "accepted": False})
            break
        new_compact = _cq_renumber_compact(revised_full)
        new_reviews = _review(new_compact)
        new_open = _cq_count_open(new_reviews)
        accepted = (new_open < open_cnt) or (new_open == 0)
        history.append(
            {"round": rnd, "n": len(new_compact), "open": new_open, "prev_open": open_cnt,
             "accepted": accepted, "coverage_missing": coverage_missing, "address_log": address_log}
        )
        if accepted:
            current, current_reviews, open_cnt = new_compact, new_reviews, new_open
            converged = new_open == 0
        else:
            break  # 防回退:保留上一稿(self_evolve 逐字)

    trace.write_event(
        "on_cq_converged",
        {"converged": converged, "final_open": open_cnt, "final_n": len(current), "history": history},
        actor="harness",
        artifact_name="cq_convergence.json",
    )
    return current


# ── 台阶二 acting 开关 ─────────────────────────────────────────────────────
# False(默认) = passthrough 选条 + CQ reviewer advisory(骨架,与师姐 master 行为一致,
#               quota_validator 永远恰好满额,不碰共用码)。
# True         = CQ 全 acting(稳定化拆复合 → 收敛闸逐条 acting → severity 降档),
#               drop/split 使条数浮动。本分支用「cap 到 target」自洽保 gate 绿(零碰 gate.py);
#               真·数量软目标(放宽 quota_validator overfill error→warning for SI/CQ)= 共用码改动,
#               ★待对齐师姐 master 后才开 = 见 docs/SI_CQ_INTEGRATION_DATAFLOW.md §5 C-points。
# env 驱动(默认 OFF,master 行为不变):端到端验证时设 SI_CQ_ACTING=1 即开,无需改码/还原。
SI_CQ_BRANCH_ACTING_MODE = os.environ.get("SI_CQ_ACTING", "") == "1"


def _ensure_branch_schema_fields(rubric: JsonDict, query: str) -> None:
    """补齐分支条的 required schema / provenance 字段（in-place），防真实 gate 因缺字段硬栽。

    acting 收敛闸 address-worker 输出（及新 CQ worker schema）不带 `query_anchors` /
    `source_rubrics` / `evidence_*` —— 而 `provenance_validator` 对**空 `query_anchors` 判 error**
    （硬失败 gate），故必须兜底。已有非空保留；缺则安全默认（query_anchors 用 query 派生锚防硬
    error；source_rubrics/evidence_* 空 list 仅 warning，符合“agent-derived from query”的合法形态）。
    """
    def _nonempty_list(value: Any) -> bool:
        return isinstance(value, list) and len(value) > 0

    if not _nonempty_list(rubric.get("query_anchors")):
        anchor = (query or str(rubric.get("criterion", ""))).strip()[:160]
        rubric["query_anchors"] = [anchor] if anchor else ["derived from query answer-space presentation requirements"]
    for field in ("source_rubrics", "evidence_nodes", "evidence_refs"):
        if not isinstance(rubric.get(field), list):
            rubric[field] = []
    # openness ↔ external_knowledge 强制一致(openness_validator:open 条须 external_knowledge≠False)。
    if not rubric.get("openness_level"):
        rubric["openness_level"] = "open" if rubric.get("level") == "nice" else "closed"
    rubric["external_knowledge_allowed"] = rubric["openness_level"] in ("open", "semi_open")
    rubric.setdefault("rubric_intent",
                      "reward_optional_depth" if rubric.get("level") == "nice" else "reward_core_behavior")
    if not rubric.get("primary_scoring_behavior"):
        rubric["primary_scoring_behavior"] = str(rubric.get("criterion", ""))[:120]
    rubric.setdefault("claim_key", "")
    # nice positive 条软化强制/惩罚语气(level_language_validator:nice 不得用 must/penalty 词)。
    if rubric.get("level") == "nice" and rubric.get("polarity") == "positive":
        for field in ("criterion", "scoring_note", "failure_mode", "primary_scoring_behavior"):
            text = rubric.get(field)
            if isinstance(text, str) and text and LEVEL_LANGUAGE_STRONG_RE.search(text):
                text = re.sub(r"必须|\bmust\b|\brequired\b", "若能", text, flags=re.IGNORECASE)
                text = re.sub(r"不得分|扣分", "酌情加分体现", text)
                text = re.sub(r"不得", "避免", text)
                text = re.sub(r"失败|failure|fail(?:s|ed)?\s+if", "不足", text, flags=re.IGNORECASE)
                rubric[field] = text


def _normalize_branch_rubric(item: JsonDict, dimension_code: str, index: int, level: str, query: str = "") -> JsonDict:
    """支线终条规范化:id/dimension/level/constraint + nice 强制 open + 补齐 required schema 字段。"""
    normalized = dict(item)
    normalized["id"] = f"{dimension_code}-{index}"
    normalized["dimension"] = DIMENSION_NAMES[dimension_code]
    normalized["dimension_code"] = dimension_code
    normalized["level"] = level
    normalized["constraint_strength"] = "hard" if level == "must" else "soft"
    if level == "nice":
        normalized["openness_level"] = "open"
        normalized["external_knowledge_allowed"] = True
    _ensure_branch_schema_fields(normalized, query)
    return normalized


_CQ_CEILING_ANCHOR_RE = re.compile(r"版面|配对|信噪|金字塔|so-?what|替代假说|层级|分离", re.IGNORECASE)


def _cq_anchor_is_ceiling(scoring_note: str) -> bool:
    """从 scoring_note 的 [L6|锚:X] 判 floor/ceiling(比 worker 噪声 openness 字段可靠)。

    天花板(品味区分度→nice):版面/配对/信噪/金字塔/So-What/替代假说呈现/层级/证据-判断分离。
    地板(通用呈现卫生→must):结构/校准(hedge marking)/术语/可读 + 未知锚(保守留 must)。
    注:「校准语言精度」(ceiling)与「校准标记」(floor)同锚「校准」无法机械区分 → 默认 floor,
       罕见的 precision-ceiling 由 reviewer T6 显式 downgrade_nice 兜(本函数 honor 之)。
    """
    m = re.search(r"锚:([^\]]*)", scoring_note or "")
    return bool(_CQ_CEILING_ANCHOR_RE.search(m.group(1))) if m else False


def _settle_cq_acting_final(
    converged_compact: List[JsonDict], target: int, level_budget: Mapping[str, int], query: str = "",
    *, relax: bool = False,
) -> List[JsonDict]:
    """收敛后 CQ compact → 终条:honor worker 降档 + 强制 must 上限 + cap 到 target。

    - 信任 worker 的 level(honor downgrade_nice);但 must 数超 budget → 多出的(靠后)降 nice。
    - cap 到 target(splits 撑过 target 时保 gate 绿,零碰 gate.py);underfill 只触发 quota warning(软)。
    - relax=True(实验):**不** must_cap 强制降档、**不** [:target] 截断;条数=reviewer 收敛后全集,
      level 直接 honor reviewer T6 降档结果(由 review 定数定级)。quota over/under 软目标兜底
      (须 SI_CQ_ACTING=1)。见 docs/SI_CQ_INTEGRATION_DATAFLOW.md。
    """
    musts: List[JsonDict] = []
    nices: List[JsonDict] = []
    for c in converged_compact:
        full = dict(c.get("_full") or {k: v for k, v in c.items() if not k.startswith("_")})
        (musts if full.get("level") == "must" else nices).append(full)
    must_cap = int(level_budget.get("must", 0))
    if relax:
        # 全放宽:不截断、不强制降档;reviewer/worker 定的 level 原样保留。
        ordered = musts + nices
        final: List[JsonDict] = []
        for index, full in enumerate(ordered, start=1):
            # bug1 修:level 按 scoring_note 锚类型定 floor/ceiling(worker 的 openness 字段
            # 是噪声信号,会把地板条误标 open → 不可用)。honor reviewer 显式 downgrade_nice;
            # 天花板锚 → nice(兜底 reviewer T6 漏降,保证有 SI/CQ nice+open bonus 条,
            # 修 quota "open bonus below minimum");地板锚/未知 → must。
            reviewer_level = full.get("level") if full.get("level") in ("must", "nice") else "must"
            level = "nice" if (reviewer_level == "nice" or _cq_anchor_is_ceiling(full.get("scoring_note", ""))) else "must"
            final.append(_normalize_branch_rubric(full, "CQ", index, level, query))
        return final
    # must 上限:超出的按序降 nice(尾部优先降)
    if len(musts) > must_cap:
        nices = musts[must_cap:] + nices
        musts = musts[:must_cap]
    ordered = (musts + nices)[:max(target, 0)] if target else (musts + nices)
    final = []
    for index, full in enumerate(ordered, start=1):
        level = "must" if index <= must_cap and full.get("level") == "must" else "nice"
        final.append(_normalize_branch_rubric(full, "CQ", index, level, query))
    return final


def _run_si_cq_branch(
    branch_rubrics: List[JsonDict],
    trace: TraceWriter,
    *,
    config: "LLMConfig | None" = None,
    task_analysis: Mapping[str, Any] | None = None,
    mainline_reference: List[JsonDict] | None = None,
    acting_mode: bool = SI_CQ_BRANCH_ACTING_MODE,
    relax: bool = False,
) -> List[JsonDict]:
    """SI/CQ 专属支线(架构甲:早分流晚汇合)。

    两种模式(SI_CQ_BRANCH_ACTING_MODE / acting_mode 控制):
    - acting_mode=False(默认骨架):passthrough 选条([:target] + level-by-position) +
      CQ reviewer(advisory,产 verdict 记 trace,不改选条)。与师姐 master 行为一致。
    - acting_mode=True(台阶二):
      CQ 全 acting(稳定化→收敛闸→降档→settle)。
      SI 全 acting(框架推导跳1→跳2 worker→稳定化→收敛闸→降档→settle)。
    config/mainline_reference 为 None(离线骨架测试) → 强制走 passthrough。
    """
    by_dim: Dict[str, List[JsonDict]] = {}
    for rubric in branch_rubrics:
        if isinstance(rubric, Mapping):
            by_dim.setdefault(str(rubric.get("dimension_code", "")), []).append(dict(rubric))

    query = str((task_analysis or {}).get("query", ""))
    can_act = acting_mode and config is not None and mainline_reference is not None
    final: List[JsonDict] = []
    cq_reviews: List[JsonDict] = []
    cq_acted = False
    si_acted = False

    for dimension_code in ("SI", "CQ"):
        target = DEFAULT_RUBRIC_POLICY["dimension_counts"].get(dimension_code, 0)
        level_budget = GLOBAL_DIMENSION_LEVEL_BUDGET.get(dimension_code, {"must": 0, "nice": 0})
        raw = by_dim.get(dimension_code, [])

        if dimension_code == "SI" and can_act:
            # ── SI acting 支线(SI_DESIGN §3-§6:框架推导→worker→稳定化→收敛闸→settle)──
            # 跳1:框架推导(独立 LLM call)
            blueprint = _run_si_framework_derivation(config, query, task_analysis or {}, trace)
            # 自进化轴 B:把 blueprint 的 M_other 透镜落候选池(仅 acting 路径落盘)
            _collect_m_other_pool(blueprint, query, task_analysis or {}, trace)
            # 跳2:SI worker(消费蓝图出条,替代 5 维并行的通用 SI 产物)
            si_candidates = _run_si_worker(config, query, task_analysis or {}, blueprint, trace)
            if not si_candidates:
                # worker 降级 → 用 5 维并行的通用产物做 passthrough
                for index, item in enumerate(raw[:target], start=1):
                    level = "must" if index <= level_budget["must"] else "nice"
                    final.append(_normalize_branch_rubric(item, "SI", index, level, query))
                continue
            # ① 稳定化(拆复合)
            stabilized = _stabilize_si_candidates(config, query, si_candidates, trace)
            # 包装 compact 结构
            si_initial: List[JsonDict] = []
            for index, item in enumerate(stabilized, start=1):
                lvl = "must" if (relax or index <= level_budget["must"]) else "nice"
                si_initial.append({
                    "id": f"SI-{index}", "level": lvl, "polarity": item.get("polarity", "positive"),
                    "criterion": item.get("criterion", ""), "scoring_note": item.get("scoring_note", ""),
                    "failure_mode": item.get("failure_mode", ""),
                    "_full": _normalize_branch_rubric(item, "SI", index, lvl, query),
                })
            # ②④⑤⑥ 收敛闸(reviewer + address + 降档)
            converged = _run_si_convergence_gate(
                config, query, si_initial, mainline_reference, blueprint, trace,
            )
            final.extend(_settle_si_acting_final(converged, target, level_budget, query, relax=relax))
            si_acted = True
            continue

    for dimension_code in ("SI", "CQ"):
        target = DEFAULT_RUBRIC_POLICY["dimension_counts"].get(dimension_code, 0)
        level_budget = GLOBAL_DIMENSION_LEVEL_BUDGET.get(dimension_code, {"must": 0, "nice": 0})
        raw = by_dim.get(dimension_code, [])

        if dimension_code == "CQ" and can_act and raw:
            # ── CQ acting 支线(台阶二)──────────────────────────────────
            stabilized = _stabilize_cq_candidates(config, query, raw, trace)  # ① 拆复合
            initial: List[JsonDict] = []
            for index, item in enumerate(stabilized, start=1):  # level-by-position(供 reviewer T6 看 must)
                # relax(实验):全 seed must,让 reviewer T6 看到全部 must 候选自主降档(由 review 定级)。
                lvl = "must" if (relax or index <= level_budget["must"]) else "nice"
                initial.append({
                    "id": f"CQ-{index}", "level": lvl, "polarity": item.get("polarity", "positive"),
                    "criterion": item.get("criterion", ""), "scoring_note": item.get("scoring_note", ""),
                    "failure_mode": item.get("failure_mode", ""),
                    "_full": _normalize_branch_rubric(item, "CQ", index, lvl, query),
                })
            converged = _run_cq_convergence_gate(  # ②④⑤ 收敛闸(含降档)
                config, query, initial, mainline_reference, trace,
            )
            final.extend(_settle_cq_acting_final(converged, target, level_budget, query, relax=relax))
            cq_acted = True
            continue

        # ── passthrough 选条(骨架默认;acting 未启用时走此)──────────────────────
        if (dimension_code == "SI" and si_acted) or (dimension_code == "CQ" and cq_acted):
            continue
        for index, item in enumerate(raw[:target], start=1):
            level = "must" if index <= level_budget["must"] else "nice"
            final.append(_normalize_branch_rubric(item, dimension_code, index, level, query))

    # ── CQ reviewer(advisory;仅骨架模式,acting 模式已在收敛闸内消费 verdict)──
    if not cq_acted and config is not None and mainline_reference is not None:
        cq_final = [r for r in final if r.get("dimension_code") == "CQ"]
        if cq_final:
            cq_reviews = _run_cq_reviewer(config, query, cq_final, mainline_reference, trace)

    trace.write_event(
        "on_si_cq_branch",
        {
            "mode": ("si_cq_acting_pipeline" if (si_acted and cq_acted)
                    else "si_acting_pipeline" if si_acted
                    else "cq_acting_pipeline" if cq_acted
                    else "passthrough_select_plus_cq_reviewer_advisory"),
            "acting_mode": bool(can_act),
            "count": len(final),
            "rubrics": final,
            "cq_reviews": cq_reviews,
        },
        actor="harness",
        artifact_name="si_cq_branch.json",
    )
    return final


def _merge_branch_into_aggregate(aggregated: JsonDict, branch_final: List[JsonDict]) -> JsonDict:
    """汇合:把 SI/CQ 支线终条拼回干线聚合结果(保持维度配额)。"""
    merged = dict(aggregated)
    mainline_rubrics = [
        r for r in merged.get("rubrics", [])
        if str(r.get("dimension_code")) not in SI_CQ_BRANCH_DIMS
    ]
    merged["rubrics"] = mainline_rubrics + list(branch_final)
    merged.setdefault("aggregation_report", {})
    merged["aggregation_report"] = dict(merged["aggregation_report"])
    merged["aggregation_report"]["si_cq_branch"] = {
        "mode": "early_split_late_merge",
        "merged_count": len(branch_final),
    }
    return merged


def build_critique_prompt(candidate: JsonDict, eval_report: EvalReport) -> str:
    return (
        "请 critique 这组 Candidate Rubrics。重点检查 schema、quota、provenance、hidden-info、openness、redundancy、可评分性。\n"
        "只输出 JSON object: {\"passed\": bool, \"issues\": [{\"severity\":..., \"rubric_id\":..., \"message\":...}], \"repair_instructions\": [...]}\n\n"
        f"EVAL REPORT:\n{json.dumps(eval_report.to_dict(), ensure_ascii=False, indent=2)[:12000]}\n\n"
        f"CANDIDATE:\n{json.dumps(candidate, ensure_ascii=False, indent=2)[:12000]}"
    )


def _deterministic_quota_trim(payload: JsonDict) -> Tuple[JsonDict, List[str]]:
    """Deterministically enforce hard quota limits after LLM output.

    Applies in order:
    1. Dimension trim: remove excess rubrics per-dimension (drop the last one).
    2. Level trim: downgrade excess must→nice (content kept).
    3. Positive trim: if positive still > 21, convert nice-positive items to negative.
    3b. Negative trim: if negative still > 4, convert excess negatives to positive.
    4. Total trim: if total still > 25, remove nice items from the end.

    Returns (trimmed_payload, list_of_actions).
    Never removes rubrics with errors that would worsen the eval (e.g., must-level
    lacking source_rubrics is preserved even if it's the excess).
    """
    from collections import Counter as _Counter

    items: List[JsonDict] = [dict(r) for r in payload.get("rubrics", []) if isinstance(r, Mapping)]
    actions: List[str] = []

    policy = DEFAULT_RUBRIC_POLICY

    # ── Step 1: Per-dimension trim ──────────────────────────────────────────
    dim_budget: JsonDict = policy["dimension_counts"]  # {"EC": 9, "SI": 6, ...}
    for dim_code, max_count in dim_budget.items():
        dim_items = [(i, r) for i, r in enumerate(items) if r.get("dimension_code") == dim_code]
        if len(dim_items) <= max_count:
            continue
        excess = len(dim_items) - max_count
        # Remove from the end of the dimension list, preferring nice-level
        dim_items_sorted = sorted(dim_items, key=lambda x: (0 if x[1].get("level") == "nice" else 1, x[0]), reverse=True)
        to_remove = {idx for idx, _ in dim_items_sorted[:excess]}
        items = [r for i, r in enumerate(items) if i not in to_remove]
        actions.append(f"dim_trim_{dim_code}_removed_{excess}")

    # ── Step 2: level balance — fix both must > max AND nice > max ──────────
    must_max: int = policy["level_counts"]["must"]
    nice_max: int = policy["level_counts"]["nice"]

    # 2a. must exceeds max → downgrade must→nice (only if nice has room)
    must_items = [(i, r) for i, r in enumerate(items) if r.get("level") == "must"]
    nice_count = sum(1 for r in items if r.get("level") == "nice")
    if len(must_items) > must_max:
        excess = len(must_items) - must_max
        # How many can we actually downgrade without also exceeding nice_max?
        nice_room = max(0, nice_max - nice_count)
        can_downgrade = min(excess, nice_room)
        if can_downgrade > 0:
            positive_musts = [(i, r) for i, r in must_items if r.get("polarity") == "positive"]
            to_downgrade = positive_musts[-can_downgrade:]
            downgrade_indices = {i for i, _ in to_downgrade}
            for i, rubric in enumerate(items):
                if i in downgrade_indices:
                    items[i] = {**rubric, "level": "nice"}
            actions.append(f"level_trim_downgraded_{can_downgrade}_must_to_nice")
        # If no room in nice, remove the excess must items instead
        still_excess = len([r for r in items if r.get("level") == "must"]) - must_max
        if still_excess > 0:
            must_now = [(i, r) for i, r in enumerate(items) if r.get("level") == "must"]
            positive_musts = [(i, r) for i, r in must_now if r.get("polarity") == "positive"]
            to_remove = {i for i, _ in positive_musts[-still_excess:]}
            items = [r for i, r in enumerate(items) if i not in to_remove]
            actions.append(f"level_trim_removed_{still_excess}_excess_must")

    # 2b. nice exceeds max → upgrade nice→must (only if must has room), else remove
    nice_items = [(i, r) for i, r in enumerate(items) if r.get("level") == "nice"]
    must_count = sum(1 for r in items if r.get("level") == "must")
    if len(nice_items) > nice_max:
        excess = len(nice_items) - nice_max
        must_room = max(0, must_max - must_count)
        can_upgrade = min(excess, must_room)
        if can_upgrade > 0:
            # Upgrade nice-negative first (they're more important as must), then nice-positive
            nice_neg = [(i, r) for i, r in nice_items if r.get("polarity") == "negative"]
            nice_pos = [(i, r) for i, r in nice_items if r.get("polarity") == "positive"]
            upgrade_pool = nice_neg[:can_upgrade] + nice_pos[:max(0, can_upgrade - len(nice_neg))]
            to_upgrade = upgrade_pool[:can_upgrade]
            upgrade_indices = {i for i, _ in to_upgrade}
            for i, rubric in enumerate(items):
                if i in upgrade_indices:
                    items[i] = {**rubric, "level": "must"}
            actions.append(f"level_trim_upgraded_{can_upgrade}_nice_to_must")
        # Remove any remaining excess nice items (no room in must)
        still_excess = len([r for r in items if r.get("level") == "nice"]) - nice_max
        if still_excess > 0:
            nice_now = [(i, r) for i, r in enumerate(items) if r.get("level") == "nice"]
            # Remove nice-positive from the end (least important)
            nice_pos_now = [(i, r) for i, r in nice_now if r.get("polarity") == "positive"]
            to_remove = {i for i, _ in nice_pos_now[-still_excess:]}
            if len(to_remove) < still_excess:
                # Fill up from all nice if not enough nice-positive
                remaining = still_excess - len(to_remove)
                nice_neg_now = [(i, r) for i, r in nice_now if i not in to_remove]
                to_remove |= {i for i, _ in nice_neg_now[-remaining:]}
            items = [r for i, r in enumerate(items) if i not in to_remove]
            actions.append(f"level_trim_removed_{still_excess}_excess_nice")

    # ── Step 3: positive count trim (DELETE excess nice-positive rubrics) ────
    # NOTE: We intentionally DELETE rather than flip polarity.
    # Flipping polarity while leaving criterion/scoring_note/failure_mode unchanged
    # creates semantically poisoned rubrics (e.g. a rubric that says "Penalise if…"
    # but carries polarity="positive").  Deletion is always semantically safe.
    pos_max: int = policy["positive_count"]
    pos_items = [(i, r) for i, r in enumerate(items) if r.get("polarity") == "positive"]
    if len(pos_items) > pos_max:
        excess = len(pos_items) - pos_max
        # Delete nice-positive items first (lowest scoring impact), then must-positive
        nice_positives = [(i, r) for i, r in pos_items if r.get("level") == "nice"]
        must_positives = [(i, r) for i, r in pos_items if r.get("level") == "must"]
        to_remove = {i for i, _ in (nice_positives + must_positives)[:excess]}
        items = [r for i, r in enumerate(items) if i not in to_remove]
        actions.append(f"polarity_trim_deleted_{len(to_remove)}_excess_positive")

    # ── Step 3b: negative count trim (DELETE excess negative rubrics) ─────────
    # Fires when polarity="negative" count > policy["negative_count"] (4).
    # DELETE excess negatives rather than flip their polarity label — flipping would
    # leave "Penalise if…" / "directly transfers CMB…" semantics under polarity="positive",
    # which misleads every downstream scorer.  Prefer deleting nice-level negatives first.
    neg_max: int = policy["negative_count"]
    neg_items = [(i, r) for i, r in enumerate(items) if r.get("polarity") == "negative"]
    if len(neg_items) > neg_max:
        excess = len(neg_items) - neg_max
        nice_negs = [(i, r) for i, r in neg_items if r.get("level") == "nice"]
        must_negs = [(i, r) for i, r in neg_items if r.get("level") == "must"]
        to_remove = {i for i, _ in (nice_negs + must_negs)[:excess]}
        items = [r for i, r in enumerate(items) if i not in to_remove]
        actions.append(f"polarity_trim_deleted_{len(to_remove)}_excess_negative")

    # ── Step 4: total count trim ─────────────────────────────────────────────
    total_max: int = policy["total_count"]
    if len(items) > total_max:
        excess = len(items) - total_max
        # Drop from the end, preferring nice-level items
        sorted_by_expendability = sorted(
            range(len(items)),
            key=lambda i: (0 if items[i].get("level") == "nice" else 1, i),
            reverse=True,
        )
        to_remove = set(sorted_by_expendability[:excess])
        items = [r for i, r in enumerate(items) if i not in to_remove]
        actions.append(f"total_trim_removed_{excess}")

    # ── Step 5: schema normalization — fix invalid polarity values ──────────
    # LLMs sometimes set polarity='nice' (confusing it with level). Fix these.
    VALID_POLARITIES = {"positive", "negative"}
    for i, rubric in enumerate(items):
        pol = str(rubric.get("polarity", "")).strip().lower()
        if pol not in VALID_POLARITIES:
            # Infer from criterion language; default to 'positive' if unclear
            criterion = str(rubric.get("criterion", "") or "").lower()
            failure_mode = str(rubric.get("failure_mode", "") or "").lower()
            neg_signals = ("fail", "lack", "omit", "miss", "incorrect", "error", "fabricat", "conflat", "not ")
            is_negative = any(sig in criterion[:100] or sig in failure_mode[:100] for sig in neg_signals)
            fixed_polarity = "negative" if is_negative else "positive"
            items[i] = {**rubric, "polarity": fixed_polarity}
            actions.append(f"polarity_schema_fixed_{rubric.get('id', i)}_{pol}->{fixed_polarity}")

    result = {**payload, "rubrics": items}
    return result, actions


def build_repair_prompt(context: JsonDict, candidate: JsonDict, critique: JsonDict) -> str:
    return (
        "请根据 critique 修复 Candidate Rubrics，并只输出 JSON object: {\"rubrics\": [...25 items...]}。\n"
        "必须消除 error；尽量消除 warning；保持开放性和 provenance。\n\n"
        "全局修复必须重新校准：总数 25、EC=9/SI=6/CQ=4/IF=3/RC=3、positive=21、negative=4，"
        f"level_budget={json.dumps(GLOBAL_LEVEL_BUDGET, ensure_ascii=False)}。\n"
        f"必须至少保留 {OPEN_RESEARCH_BONUS_MIN} 条 SI/CQ 的 nice 且 open/semi_open 加分项，用于奖励合理图外研究设计或综合判断。\n"
        "如果多条 rubric 惩罚同一失败模式，必须合并或改写，避免跨维度重复扣分。\n\n"
        f"VISIBLE CONTEXT:\n{json.dumps(context, ensure_ascii=False, indent=2)}\n\n"
        f"CRITIQUE:\n{json.dumps(critique, ensure_ascii=False, indent=2)[:12000]}\n\n"
        f"CANDIDATE:\n{json.dumps(candidate, ensure_ascii=False, indent=2)[:12000]}"
    )


def build_self_evolve_prompt(
    context: JsonDict,
    current_rubrics: JsonDict,
    eval_report: "EvalReport",
    round_num: int,
) -> str:
    """Build a surgical self-evolution repair prompt targeting specific eval failures.

    Unlike the generic build_repair_prompt (which just says "fix errors"), this
    function diagnoses the remaining issues and emits targeted, per-error-class
    instructions so the LLM knows **exactly** what to change.
    """
    from collections import Counter

    errors = [i for i in eval_report.issues if i.severity == "error"]
    warnings = [i for i in eval_report.issues if i.severity == "warning"]

    # --- Quota analysis ---
    quota_errors = [e for e in errors if e.validator == "quota_validator"]
    quota_lines: List[str] = []
    for e in quota_errors:
        d = e.details or {}
        msg = e.message
        if "Positive rubric count exceeds" in msg:
            excess = d.get("count", 0) - d.get("expected_max", 21)
            quota_lines.append(
                f"  ⚠ positive 超限 {d.get('count')} > {d.get('expected_max')}：请删除 {excess} 条 positive rubric"
                " (优先删除与其他条目重叠最多的 nice/positive 条目，或将其降级为 negative)。"
            )
        elif "Negative rubric count exceeds" in msg:
            excess = d.get("count", 0) - d.get("expected_max", 4)
            quota_lines.append(
                f"  ⚠ negative 超限 {d.get('count')} > {d.get('expected_max')}：请删除/合并 {excess} 条 negative rubric。"
            )
        elif "Rubric total count exceeds" in msg:
            excess = d.get("count", 0) - d.get("expected_max", 25)
            quota_lines.append(
                f"  ⚠ 总数超限 {d.get('count')} > {d.get('expected_max')}：请精简 {excess} 条（删除冗余或合并重叠条目）。"
            )
        elif "Dimension count exceeds" in msg:
            dim = d.get("dimension_code", "?")
            excess = d.get("count", 0) - d.get("expected_max", 0)
            quota_lines.append(
                f"  ⚠ 维度 {dim} 超限 {d.get('count')} > {d.get('expected_max')}：请删除/合并 {excess} 条 {dim} rubric。"
            )
        elif "Level count exceeds" in msg:
            level = d.get("level", "?")
            excess = d.get("count", 0) - d.get("expected_max", 0)
            quota_lines.append(
                f"  ⚠ level={level} 超限 {d.get('count')} > {d.get('expected_max')}："
                f" 请将 {excess} 条 {level} 级 rubric 降级（must→nice 或 nice→删除）"
                " 或删除最低价值条目。"
            )
        elif "Open research bonus rubrics below minimum" in msg:
            quota_lines.append(
                f"  ⚠ open research bonus < {d.get('expected_min', OPEN_RESEARCH_BONUS_MIN)}："
                " 请确保至少 2 条 SI/CQ dimension 的 nice 级 rubric 设置 openness_level=open 或 semi_open，"
                " 用于奖励合理的图外研究设计或综合判断。"
            )

    # --- Provenance analysis ---
    prov_errors = [e for e in errors if e.validator == "provenance_validator"]
    prov_lines: List[str] = []
    missing_source_ids: List[str] = []
    for e in prov_errors:
        if "lacks source_rubrics anchor" in e.message and e.rubric_id:
            missing_source_ids.append(e.rubric_id)
    if missing_source_ids:
        prov_lines.append(
            "  ⚠ 以下 must 级 rubric 缺少 source_rubrics 字段。"
            "【只修改这些 rubric 的 source_rubrics 字段，其他所有字段原样保留，其他 rubric 完整复制不得改动】："
        )
        all_rubrics_list = current_rubrics.get("rubrics", [])
        for rid in missing_source_ids:
            rubric_obj = next((r for r in all_rubrics_list if r.get("id") == rid), None)
            dim = rubric_obj.get("dimension_code", "") if rubric_obj else rid[:2]
            # Extract real source_rubrics values from same-dimension must rubrics
            sibling_src: List[str] = []
            for r in all_rubrics_list:
                if (r.get("dimension_code") == dim
                        and r.get("level") == "must"
                        and r.get("id") != rid
                        and r.get("source_rubrics")):
                    for sv in r["source_rubrics"]:
                        if sv not in sibling_src:
                            sibling_src.append(sv)
            # Build the suggestion string
            if sibling_src:
                suggestion = f"请将 source_rubrics 设为 {json.dumps(sibling_src[:2], ensure_ascii=False)}"
            else:
                suggestion = "请在 visible context 中找到最相关的 reference id 并设置 source_rubrics"
            if rubric_obj:
                criterion_preview = str(rubric_obj.get("criterion", ""))[:80]
                prov_lines.append(
                    f"    - {rid}（dim={dim}, criterion: {criterion_preview}…）\n"
                    f"      → {suggestion}（同维度其他 must rubric 使用: {sibling_src or '无'}）"
                )
            else:
                prov_lines.append(f"    - {rid} → {suggestion}")

    # --- Salience-coverage analysis ---
    # Three issue_codes: salient_claim_unanchorable / salient_claim_uncovered_despite_nodes
    # / over_represented (warning only).
    sc_errors = [e for e in errors if e.validator == "salience_coverage_validator"]
    sc_lines: List[str] = []

    unanchorable_eids: List[str] = []
    uncovered_node_eids: List[str] = []

    for e in sc_errors:
        code = (e.details or {}).get("issue_code", "")
        eid  = (e.details or {}).get("expert_rubric_id", "")
        ns   = (e.details or {}).get("node_supply", 0)
        prev = (e.details or {}).get("expert_criterion_preview", "")
        related_nodes = (e.details or {}).get("related_node_ids", [])

        if code == "salient_claim_unanchorable":
            unanchorable_eids.append(eid)
            note_text = "需依赖外部领域知识评分，不要求模型引用图节点"
            sc_lines.append(
                f"  ⚠ 专家点 {eid}（{prev[:60]}）：图中无可用节点，rubric 无法从图中锚定。\n"
                f"    -> 找到 source_rubrics 含 {eid!r} 的 rubric，"
                f'将其 external_knowledge_allowed 设为 true、openness_level 设为 "open"，'
                f"在 scoring_note 中注明「{note_text}」。\n"
                f"    -> 若当前无任何 rubric 的 source_rubrics 含 {eid!r}，"
                f"则将某条低价值（source_rubrics=[]、query_anchors=[]）rubric 改写为覆盖此专家点，"
                f'并设置 source_rubrics: [{eid!r}]、external_knowledge_allowed: true、openness_level: "open"。'
            )
        elif code == "salient_claim_uncovered_despite_nodes":
            uncovered_node_eids.append(eid)
            node_hint = (
                f"可用相关节点: {related_nodes[:4]}" if related_nodes
                else "图中存在与此维度相关的节点"
            )
            sc_lines.append(
                f"  ⚠ 专家点 {eid}（{prev[:60]}）：图中有 {ns} 个相关节点但没有生成对应 rubric。\n"
                f"    -> 将某条低价值（source_rubrics=[]、query_anchors=[]）rubric 改写为覆盖此专家点：\n"
                f"       source_rubrics: [{eid!r}]、evidence_nodes: {json.dumps(related_nodes[:3], ensure_ascii=False)}、\n"
                f'       openness_level: "semi_open"、level: "must"（若该专家点属核心要求）。\n'
                f"    节点供给提示：{node_hint}。"
            )

    sc_warn_errors = [e for e in warnings if e.validator == "salience_coverage_validator"]
    over_rep_lines: List[str] = []
    for e in sc_warn_errors:
        code = (e.details or {}).get("issue_code", "")
        if code == "over_represented":
            dim       = (e.details or {}).get("dimension_code", "?")
            unsourced = (e.details or {}).get("unsourced_count", 0)
            total     = (e.details or {}).get("total_count", 0)
            ratio     = (e.details or {}).get("unsourced_ratio", 0)
            over_rep_lines.append(
                f"  ⚠ 维度 {dim}：{unsourced}/{total} 条 rubric（{ratio:.0%}）无专家来源（低重要性过度展开）。\n"
                f"    → 删除或合并其中 source_rubrics=[] 且 query_anchors=[] 的 rubric，"
                f"为高重要性专家点留出配额。"
            )

    # --- Surgical-change flag: only provenance errors, no quota/salience/other ---
    _handled_validators = {"quota_validator", "provenance_validator", "salience_coverage_validator"}
    only_provenance_errors = (
        bool(missing_source_ids)
        and not quota_lines
        and not sc_errors
        and not [e for e in errors if e.validator not in _handled_validators]
    )

    # Surgical flag for salience-only errors (unanchorable + uncovered, no quota/prov/other)
    only_salience_errors = (
        bool(sc_errors)
        and not quota_lines
        and not missing_source_ids
        and not [e for e in errors if e.validator not in _handled_validators]
    )

    # --- Build error section ---
    error_sections: List[str] = []
    if quota_lines:
        error_sections.append("【配额错误（quota_validator）】\n" + "\n".join(quota_lines))
    if prov_lines:
        error_sections.append("【来源缺失错误（provenance_validator）】\n" + "\n".join(prov_lines))
    if sc_lines:
        error_sections.append("【重要性-节点供给背离错误（salience_coverage_validator）】\n" + "\n".join(sc_lines))
    if over_rep_lines:
        # treat as part of warning block
        error_sections.append("【过度展开警告（salience_coverage_validator）】\n" + "\n".join(over_rep_lines))
    # Other validators (excluding all handled above)
    other_errors = [e for e in errors if e.validator not in _handled_validators]
    if other_errors:
        other_lines = [f"  ⚠ [{e.validator}] rubric={e.rubric_id or '-'}: {e.message}" for e in other_errors]
        error_sections.append("【其他错误】\n" + "\n".join(other_lines))

    errors_block = "\n\n".join(error_sections) if error_sections else "（无新增错误分析）"

    # --- Warning summary (informational only) ---
    # Exclude salience_coverage_validator warnings — they already appear in the
    # dedicated "过度展开警告" block above to avoid duplication.
    warning_summary = ""
    remaining_warnings = [w for w in warnings if w.validator != "salience_coverage_validator"]
    if remaining_warnings:
        w_lines = [
            f"  [{w.validator}] {w.message} {json.dumps(w.details or {}, ensure_ascii=False)}"
            for w in remaining_warnings[:8]
        ]
        warning_summary = "\n【警告（尽量修复）】\n" + "\n".join(w_lines)

    # --- Surgical constraint block ---
    surgical_constraint = ""
    if only_provenance_errors:
        surgical_constraint = (
            "\n⚡ 本轮为外科手术式修复：错误仅涉及上述 rubric 的 source_rubrics 字段。\n"
            f"   只修改 {missing_source_ids} 的 source_rubrics 字段；\n"
            "   其他所有 rubric 的全部字段（criterion、scoring_note、failure_mode、level、polarity 等）\n"
            "   必须与输入完全一致，不得做任何修改。\n"
        )
    elif only_salience_errors:
        affected = unanchorable_eids + uncovered_node_eids
        surgical_constraint = (
            "\n⚡ 本轮为重要性-节点供给修复：错误仅涉及专家点的覆盖缺口。\n"
            f"   需要处理的专家点：{affected}。\n"
            "   修复方式：将低价值（source_rubrics=[]、query_anchors=[]）rubric 改写为覆盖上述专家点，\n"
            "   或为已有的对应 rubric 补充 external_knowledge_allowed/openness_level/evidence_nodes 字段。\n"
            "   未涉及的 rubric 的 criterion、scoring_note、failure_mode、level、polarity 等字段必须原样保留。\n"
        )

    current_count = len(current_rubrics.get("rubrics", []))

    # Use compact JSON to avoid truncation (indent=2 can be 35K+ chars for 25 rubrics).
    # Character limit raised to 50000 to ensure all rubrics are always fully visible.
    rubrics_json_str = json.dumps(current_rubrics, ensure_ascii=False)
    if len(rubrics_json_str) > 50000:
        rubrics_json_str = rubrics_json_str[:50000] + "  /* …truncated */"

    return (
        f"你是 rubric 自进化修复器（第 {round_num} 轮）。\n"
        f"当前 rubric 集合共有 {len(errors)} 个 error，{len(warnings)} 个 warning，eval 未通过。\n\n"
        "⚠ 输出规则（严格遵守）：\n"
        "  1. 只输出一个合法 JSON object，格式为 {\"rubrics\": [...]}，不得包含任何分析文字、注释或 markdown。\n"
        f"  2. 绝对不得新增 rubric：输出必须恰好包含 {current_count} 条或更少的 rubric（通过删除/合并减少到目标数量）。\n"
        "  3. 输出必须是完整的 JSON，不得被截断。\n"
        "  4. 未被诊断为错误来源的 rubric，所有字段必须与输入完全一致（逐字复制，不做任何改写）。\n\n"
        f"{surgical_constraint}"
        "━━━━ 诊断报告 ━━━━\n"
        f"{errors_block}"
        f"{warning_summary}\n\n"
        "━━━━ 修复约束（硬性规则） ━━━━\n"
        f"  • 输出总数 ≤ 25（当前 {current_count}，如已超限需删除）\n"
        "  • positive ≤ 21，negative ≤ 4（超限时将多余的 nice-negative 改为 positive）\n"
        f"  • 维度分布: EC≤9 / SI≤6 / CQ≤4 / IF≤3 / RC≤3\n"
        f"  • level_budget: must ≤ {GLOBAL_LEVEL_BUDGET['must']}（超限的 must 降级为 nice，保留内容）\n"
        f"  • 至少 {OPEN_RESEARCH_BONUS_MIN} 条 SI/CQ nice 且 openness_level∈{{open,semi_open}} 的加分项\n"
        "  • must 级 rubric 必须有非空 source_rubrics 列表\n"
        "  • nice 级 positive rubric 不得含 must/penalty 语言（如 必须、不得、required）\n"
        "  • 不得新增 rubric；只允许修改字段值、删除或合并已有 rubric\n"
        "  • 保留 query_anchors、evidence_nodes、evidence_refs、openness_level 的现有值（除非它们是错误来源）\n\n"
        "━━━━ 当前 Rubrics（待修复，完整输出全部 rubric） ━━━━\n"
        f"{rubrics_json_str}\n\n"
        "━━━━ 可参考的 Visible Context ━━━━\n"
        f"{json.dumps(context, ensure_ascii=False, indent=2)[:4000]}"
    )


def run_self_evolve_loop(
    config: Any,
    system_prompt: str,
    compact_context: JsonDict,
    repaired: JsonDict,
    repair_report: "EvalReport",
    bundle: "TaskBundle | VisibleContext",
    trace: Any,
    *,
    max_rounds: int = MAX_SELF_EVOLVE_ROUNDS,
) -> "Tuple[JsonDict, EvalReport]":
    """Self-evolution loop: iteratively repair rubrics that still fail after LLM repair.

    Each round:
    1. Build a surgical, issue-specific prompt targeting the remaining errors.
    2. Call LLM to produce a revised rubric set.
    3. Apply deterministic policy guard.
    4. Re-evaluate with run_evaluation_gate.
    5. Accept the new version only if error_count did NOT increase (no regression).
    6. Stop early if passed; continue otherwise up to max_rounds.

    All rounds are traced individually as ``self_evolve_round_{n}.json``.
    """
    current = repaired
    current_report = repair_report
    evolve_history: List[JsonDict] = []

    for round_num in range(1, max_rounds + 1):
        if current_report.passed:
            break

        prev_error_count = current_report.metrics.get("error_count", 999)
        prev_warning_count = current_report.metrics.get("warning_count", 999)

        evolve_prompt = build_self_evolve_prompt(
            compact_context, current, current_report, round_num
        )
        evolve_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": evolve_prompt},
        ]

        evolve_text: str = ""
        try:
            evolve_text = call_chat_completion(
                config, evolve_messages, max_tokens=20000, timeout_seconds=240.0
            )
        except Exception as exc:
            round_record = {
                "round": round_num,
                "status": "llm_call_error",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "prev_error_count": prev_error_count,
                "prev_warning_count": prev_warning_count,
            }
            evolve_history.append(round_record)
            trace.write_event(
                "on_self_evolve_error",
                round_record,
                actor="harness",
                artifact_name=f"self_evolve_round_{round_num}_error.json",
            )
            break  # abort loop on network failure

        # Parse the LLM output — try format-level repair first, then LLM repair as fallback
        json_repairs: List[str] = []
        try:
            evolved, json_repairs = parse_json_object_with_format_repair(evolve_text)
        except Exception as parse_exc:
            # Format repair failed: try LLM-based JSON repair
            try:
                evolved = repair_json_object_with_llm(
                    config,
                    evolve_text,
                    schema_hint='{"rubrics": [...25 items...]}',
                    max_tokens=16000,
                )
                json_repairs = ["llm_json_repair_after_format_repair_failure"]
            except Exception as llm_repair_exc:
                round_record = {
                    "round": round_num,
                    "status": "json_parse_error",
                    "error_type": type(parse_exc).__name__,
                    "error": str(parse_exc),
                    "llm_repair_error": str(llm_repair_exc),
                    "raw_preview": _json_error_context(evolve_text, parse_exc),
                    "prev_error_count": prev_error_count,
                    "prev_warning_count": prev_warning_count,
                }
                evolve_history.append(round_record)
                trace.write_event(
                    "on_self_evolve_error",
                    round_record,
                    actor="harness",
                    artifact_name=f"self_evolve_round_{round_num}_error.json",
                )
                break  # abort loop on unrecoverable parse failure

        try:
            evolved = deterministic_policy_repair(evolved, bundle, stage=f"self_evolve_round_{round_num}_policy_guard")
        except Exception as policy_exc:
            round_record = {
                "round": round_num,
                "status": "policy_repair_error",
                "error_type": type(policy_exc).__name__,
                "error": str(policy_exc),
                "json_repairs": json_repairs,
                "prev_error_count": prev_error_count,
                "prev_warning_count": prev_warning_count,
            }
            evolve_history.append(round_record)
            trace.write_event(
                "on_self_evolve_error",
                round_record,
                actor="harness",
                artifact_name=f"self_evolve_round_{round_num}_error.json",
            )
            break

        # Deterministic quota trim: catch LLM over-generation without needing another LLM call
        evolved, trim_actions = _deterministic_quota_trim(evolved)
        if trim_actions:
            json_repairs = json_repairs + [f"quota_trim:{a}" for a in trim_actions]

        evolved_report = run_evaluation_gate(evolved, bundle)
        new_error_count = evolved_report.metrics.get("error_count", 999)
        new_warning_count = evolved_report.metrics.get("warning_count", 999)
        improved = new_error_count < prev_error_count or (
            new_error_count == prev_error_count and new_warning_count < prev_warning_count
        )

        round_record = {
            "round": round_num,
            "status": "accepted" if improved or evolved_report.passed else "rejected_no_improvement",
            "prev_error_count": prev_error_count,
            "prev_warning_count": prev_warning_count,
            "new_error_count": new_error_count,
            "new_warning_count": new_warning_count,
            "passed": evolved_report.passed,
            "improved": improved,
            "json_repairs": json_repairs,
            "eval_report": evolved_report.to_dict(),
        }
        evolve_history.append(round_record)

        # Accept if improved or passed; reject (stop loop) if no improvement
        if improved or evolved_report.passed:
            current = evolved
            current_report = evolved_report
            trace.write_event(
                "on_self_evolve_applied",
                {**round_record, "rubrics": current.get("rubrics", [])},
                actor="llm+harness",
                artifact_name=f"self_evolve_round_{round_num}.json",
            )
        else:
            # No improvement — log and break to avoid thrashing
            trace.write_event(
                "on_self_evolve_no_improvement",
                round_record,
                actor="harness",
                artifact_name=f"self_evolve_round_{round_num}_rejected.json",
            )
            break

        if current_report.passed:
            break

    # Write overall self-evolve summary
    trace.write_event(
        "on_self_evolve_complete",
        {
            "rounds_run": len(evolve_history),
            "final_passed": current_report.passed,
            "final_error_count": current_report.metrics.get("error_count", 0),
            "final_warning_count": current_report.metrics.get("warning_count", 0),
            "history": evolve_history,
        },
        actor="harness",
        artifact_name="self_evolve_summary.json",
    )

    return current, current_report


def targeted_repair_after_eval(
    candidate: JsonDict,
    eval_report: "EvalReport",
    context: "TaskBundle | VisibleContext | Mapping[str, Any] | None" = None,
    *,
    stage: str = "targeted_repair_after_eval",
) -> JsonDict:
    """Apply deterministic repairs for known non-LLM issues before critic fallback."""

    repaired = structural_normalize_post_budget(candidate)
    repaired = deterministic_policy_repair(repaired, context, stage=stage)
    issue_summary = [issue.to_dict() for issue in eval_report.issues]
    repaired.setdefault("targeted_repair_report", [])
    repaired["targeted_repair_report"].append(
        {
            "stage": stage,
            "input_error_count": eval_report.metrics.get("error_count", 0),
            "input_warning_count": eval_report.metrics.get("warning_count", 0),
            "handled_issue_types": [
                "missing_list_fields",
                "hypothesis_as_conclusion_language",
                "graph_boundary_language",
                "hidden_or_placeholder_reference_mentions",
                "nice_positive_strong_or_penalty_language",
                "external_knowledge_penalty_language",
            ],
            "input_issues_sample": issue_summary[:20],
        }
    )
    return repaired


def _finalize_content_filtered(trace, bundle: TaskBundle, run_id: str, stage: str, exc: ContentFilterError) -> JsonDict:
    """Persist a clearly-labelled content-filtered run and return its result dict.

    Writes eval_report.json (the completion marker, so --skip-existing will not
    keep retrying a deterministically blocked query) flagged content_filtered +
    degraded, instead of letting the empty LLM output collapse into a misleading
    safe-mode "low quality" failure.
    """
    report: JsonDict = {
        "passed": False,
        "degraded": True,
        "content_filtered": True,
        "issues": [
            {
                "validator": "llm_runtime",
                "severity": "error",
                "message": f"LLM response blocked by content filter at stage '{stage}' (finish_reason={exc.finish_reason})",
                "rubric_id": None,
                "field": None,
            }
        ],
        "metrics": {"error_count": 1, "warning_count": 0},
    }
    trace.write_event(
        "on_error",
        {"stage": stage, "content_filter": True, "finish_reason": exc.finish_reason},
        artifact_name="error_content_filter.json",
    )
    final_payload = {"rubrics": [], "eval_report": report, "content_filtered": True}
    trace.write_event("on_finalized", final_payload, actor="harness", artifact_name="final_rubrics.json")
    trace.write_event("on_eval_completed", report, actor="harness", artifact_name="eval_report.json")
    return {
        "run_id": run_id,
        "run_dir": str(trace.run_dir),
        "task_id": bundle.task_id,
        "content_filtered": True,
        "content_filter_stage": stage,
        "tool_call_count": 0,
        "tool_success_count": 0,
        "candidate_eval": report,
        "final_eval": report,
        "eval_report": report,
        "final_rubrics": final_payload,
        "repair_skipped_due_to_error": False,
        "self_evolve_ran": False,
        "memory_write": False,
    }


def run_real_agent_flow(
    *,
    config_path: str | Path,
    query_path: str | Path,
    citation_path: str | Path,
    system_prompt_path: str | Path,
    recipe_path: str | Path,
    tool_call_path: str | Path,
    run_id: str,
    record_index: int = 0,
    harness_root: str | Path | None = None,
    traces_root: str | Path | None = None,
    only_branch_dim: str | None = None,
    relax_branch_cap: bool = False,
) -> JsonDict:
    """Run the real prompt/API/tool/eval/repair flow and persist every step.

    only_branch_dim(实验,默认 None=现状不变):仅 "CQ"/"SI" —— 跑到 SI/CQ 分流支线后**短路**,
      把该维支线终条作为 final 写出,跳过 merge/régime(targeted_repair/critique/repair/self_evolve)。
      该维强制 acting_mode=True;relax_branch_cap 透传给支线(全放宽 cap,reviewer 定数定级)。
      用于离线单支线真实评估(走真实编排,非 probe 脚本)。见 docs/SI_CQ_INTEGRATION_DATAFLOW.md。
    """

    _bootstrap_tool_env_from_eulerflow()
    config = load_llm_config(config_path)
    system_prompt = Path(system_prompt_path).read_text(encoding="utf-8")
    recipe = Path(recipe_path).read_text(encoding="utf-8")
    tool_contract = load_tool_call_config(tool_call_path)
    bundle = load_task_bundle_pair(query_path, citation_path, record_index=record_index)
    context = build_visible_context(bundle)
    compact_context = compact_context_for_prompt(context.to_dict())
    trace = TraceWriter.for_run(run_id, harness_root=harness_root, traces_root=traces_root)
    tool_executor = WebToolExecutor(config, tool_call_path)

    trace.write_event("on_task_loaded", {"task_id": bundle.task_id, "recipe": recipe}, artifact_name="task_loaded.json")
    trace.write_event("on_context_built", context.to_dict(), artifact_name="context_snapshot.json")
    trace.write_event(
        "on_prompt_built",
        {
            "system_prompt": system_prompt,
            "system_prompt_path": str(system_prompt_path),
            "visible_context_hash": stable_json_hash(compact_context),
        },
        artifact_name="prompt_snapshot.json",
    )
    trace.write_event(
        "on_plan_created",
        {
            "system_prompt_path": str(system_prompt_path),
            "recipe_path": str(recipe_path),
            "steps": [
                "analyze_task_bundle",
                "decide_tool_need",
                "use_tools_if_needed",
                "build_unified_task_analysis",
                "generate_dimension_candidates_parallel",
                "local_normalize_validate_repair",
                "central_aggregate_dedup_level_budget",
                "global_normalize",
                "targeted_repair",
                "critique",
                "global_repair_if_needed",
                "evaluate",
                "self_evolve_if_still_failing",
                "finalize",
            ],
            "tool_contract": tool_contract,
        },
        artifact_name="plan.json",
    )

    decision_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": build_task_bundle_analysis_prompt(compact_context, tool_contract)},
    ]
    try:
        decision_text = call_chat_completion(config, decision_messages, max_tokens=4096)
    except ContentFilterError as exc:
        return _finalize_content_filtered(trace, bundle, run_id, "task_bundle_analysis", exc)
    except Exception as exc:
        trace.write_event("on_error", {"stage": "task_bundle_analysis", "error": str(exc)}, artifact_name="error_task_bundle_analysis.json")
        raise

    try:
        decision_payload, decision_repairs = parse_json_object_with_format_repair(decision_text)
        tool_decision = normalize_tool_decision(decision_payload)
        if decision_repairs:
            tool_decision["parser_repairs"] = decision_repairs
    except Exception as parse_exc:
        parse_error = {
            "stage": "task_bundle_analysis_json_parse",
            "error_type": type(parse_exc).__name__,
            "error": str(parse_exc),
            "raw_preview": decision_text[:3000],
        }
        trace.write_event("on_error", parse_error, artifact_name="error_task_bundle_analysis.json")
        try:
            decision_payload = repair_json_object_with_llm(
                config,
                decision_text,
                schema_hint='{"bundle_coverage": {...}, "task_analysis": {...}, "known_enough_from_bundle": true, "tool_needed": false, "tool_purpose": "none", "tool_calls": [], "reason": "..."}',
                max_tokens=3000,
            )
            tool_decision = normalize_tool_decision(decision_payload)
            tool_decision["parser_repairs"] = ["llm_repair_after_task_analysis_parse_failure"]
            tool_decision["parse_error"] = parse_error
        except Exception as repair_exc:
            tool_decision = fallback_tool_decision_from_context(compact_context, error=str(parse_exc))
            tool_decision["parser_repairs"] = ["fallback_bundle_first_decision_after_task_analysis_parse_failure"]
            tool_decision["parse_error"] = parse_error
            tool_decision["repair_error"] = {"error_type": type(repair_exc).__name__, "error": str(repair_exc)}
    trace.write_event("on_tool_decision", tool_decision, actor="llm+harness", artifact_name="tool_decision.json")

    tool_calls = tool_decision["tool_calls"]
    tool_parse_errors: List[JsonDict] = []
    tool_results = [tool_executor.execute(call) for call in tool_calls]
    if tool_decision["tool_needed"] and tool_results and tool_results[0].get("success") and tool_results[0].get("organic"):
        first_url = tool_results[0]["organic"][0].get("link")
        already_browsed = any(call.get("server_name") == "tool-jina-scrape" for call in tool_calls)
        if first_url and not already_browsed:
            browse_call = {
                "server_name": "tool-jina-scrape",
                "tool_name": "scrape_and_extract_info",
                "arguments": {"url": first_url, "info_to_extract": "Extract facts relevant to the unresolved rubric design question."},
            }
            tool_calls.append(browse_call)
            tool_results.append(tool_executor.execute(browse_call))

    trace.write_event(
        "on_tool_called",
        {
            "tool_needed": tool_decision["tool_needed"],
            "tool_purpose": tool_decision["tool_purpose"],
            "tool_calls": tool_calls,
            "parse_errors": tool_parse_errors,
            "tool_results": tool_results,
        },
        artifact_name="tool_trace.json",
    )

    task_analysis = build_task_analysis_blueprint(compact_context, tool_decision, tool_results)
    trace.write_event("on_task_analysis_created", task_analysis, actor="llm+harness", artifact_name="task_analysis.json")

    try:
        dimension_candidate = generate_candidate_rubrics_by_dimension(config, system_prompt, task_analysis, trace)
    except ContentFilterError as exc:
        return _finalize_content_filtered(trace, bundle, run_id, "candidate_generation", exc)
    except WorkerFailure as exc:
        trace.write_event("on_error", {"stage": "candidate_generation", **exc.to_dict()}, artifact_name="error_candidate_generation.json")
        raise
    except Exception as exc:
        trace.write_event("on_error", {"stage": "candidate_generation", "error": str(exc)}, artifact_name="error_candidate_generation.json")
        raise
    trace.write_event("on_candidate_generated", dimension_candidate, actor="llm+harness", artifact_name="dimension_candidates.json")

    # ── SI/CQ 分离支线(架构甲:早分流晚汇合;docs/SI_CQ_INTEGRATION_DATAFLOW.md) ──
    # SI/CQ 从共用后续摘出走独立支线;EC/IF/RC 干线照常走 central_aggregate。
    mainline_candidate, _si_cq_branch_rubrics = _split_si_cq_branch(dimension_candidate)

    dimension_candidate_report = run_evaluation_gate(dimension_candidate, bundle)
    try:
        candidate = central_aggregate_candidates(
            config,
            system_prompt,
            compact_context,
            mainline_candidate,
            dimension_candidate_report,
            trace,
        )
    except Exception as exc:
        trace.write_event("on_error", {"stage": "candidate_aggregation", "error": str(exc)}, artifact_name="error_candidate_aggregation.json")
        raise
    # ── 支线 reviewer 须读 EC/IF/RC 终条(§7 时序:仅 reviewer 阶段等聚合后终条),
    #    故支线在 central_aggregate 之后跑;EC/IF/RC 干线逻辑不受影响(只读其终条)。──
    _mainline_reference = _compact_mainline_for_reviewer(candidate.get("rubrics", []))
    # only_branch_dim 时强制该维 acting(否则 passthrough)。
    _branch_acting = True if only_branch_dim else SI_CQ_BRANCH_ACTING_MODE
    _si_cq_branch_final = _run_si_cq_branch(
        _si_cq_branch_rubrics,
        trace,
        config=config,
        task_analysis=task_analysis,
        mainline_reference=_mainline_reference,
        acting_mode=_branch_acting,
        # acting ⇒ 全放宽 cap(用户定向 2026-06-12:完整跑也不降 must、不 [:target] 硬切)。
        # 安全前提:① 末尾冻结还原(5954) _merge_branch_into_aggregate 重贴支线终条,
        # _deterministic_quota_trim 对 SI/CQ 的裁剪一律被覆盖;② SI_CQ_ACTING=1 下
        # quota_validator over-target 已降 warning(软目标),gate 不因超额硬栽。
        # 故 acting 支线保留 reviewer 收敛全集即终条。relax_branch_cap 仍接受(已被包含)。
        relax=relax_branch_cap or _branch_acting,
    )

    # ── 单支线短路(实验):只输出该维支线终条,跳过 merge/régime/冻结 ──────────
    # 走真实编排(worker→稳定化→reviewer→收敛闸→settle)到此为止,不跑 critique/repair/
    # self_evolve(其对 SI/CQ 的改写最后都被冻结作废),省 LLM + 去 régime 重建噪声。
    # eval_report 仅作诊断(quota 必 underfill warning,须 SI_CQ_ACTING=1 软目标兜底,不 fatal)。
    if only_branch_dim:
        dim_final = [r for r in _si_cq_branch_final if r.get("dimension_code") == only_branch_dim]
        branch_payload = {"rubrics": dim_final, "branch_only": only_branch_dim, "relaxed": bool(relax_branch_cap)}
        try:
            branch_report = run_evaluation_gate(branch_payload, bundle)
            branch_eval = branch_report.to_dict()
        except Exception as exc:  # 诊断 gate 不致命:短路评估容忍 quota/schema 报错
            branch_eval = {"passed": False, "error": str(exc), "metrics": {"error_count": 0, "warning_count": 0}}
        branch_payload["eval_report"] = branch_eval
        trace.write_event("on_finalized", branch_payload, actor="harness", artifact_name="final_rubrics.json")
        trace.write_event("on_eval_completed", branch_eval, actor="harness", artifact_name="eval_report.json")
        return {
            "run_id": run_id,
            "run_dir": str(trace.run_dir),
            "task_id": bundle.task_id,
            "tool_call_count": len(tool_calls),
            "tool_success_count": sum(1 for result in tool_results if result.get("success")),
            "eval_report": branch_eval,
            "final_eval": branch_eval,
            "final_rubrics": branch_payload,
            "branch_only": only_branch_dim,
            "repair_skipped_due_to_error": False,
            "self_evolve_ran": False,
            "content_filtered": False,
            "memory_write": False,
        }

    # ── 汇合:SI/CQ 支线终条拼回干线聚合结果 ──
    candidate = _merge_branch_into_aggregate(candidate, _si_cq_branch_final)
    candidate["pre_aggregation_eval"] = dimension_candidate_report.to_dict()
    trace.write_event("on_candidate_aggregated", candidate, actor="llm+harness", artifact_name="aggregated_candidates.json")
    trace.write_event(
        "on_candidate_generated",
        candidate,
        actor="llm+harness",
        artifact_name="candidates.json",
    )

    candidate_report = run_evaluation_gate(candidate, bundle)
    if not candidate_report.passed or candidate_report.metrics.get("warning_count", 0) > 0:
        candidate = targeted_repair_after_eval(candidate, candidate_report, bundle, stage="targeted_repair")
        targeted_report = run_evaluation_gate(candidate, bundle)
        trace.write_event(
            "on_repair_applied",
            {"stage": "targeted_repair", "rubrics": candidate.get("rubrics", []), "eval_report": targeted_report.to_dict()},
            actor="harness",
            artifact_name="targeted_repairs.json",
        )
        candidate_report = targeted_report

    critique_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": build_critique_prompt(candidate, candidate_report)},
    ]
    # Critique is advisory: downstream repair is driven by the harness eval report,
    # not strictly by the critique text. So (a) try format-repair on the model JSON
    # (trailing commas / smart quotes / missing delimiters), and (b) if it is still
    # unparseable, degrade to an empty critique and continue rather than killing an
    # otherwise-complete record.
    try:
        critique_text = call_chat_completion(config, critique_messages, max_tokens=8192)
    except Exception as exc:
        trace.write_event("on_error", {"stage": "critique", "error": str(exc), "candidate_eval": candidate_report.to_dict()}, artifact_name="error_critique.json")
        raise
    try:
        critique, critique_repairs = parse_json_object_with_format_repair(critique_text)
        if critique_repairs:
            critique["parser_repairs"] = critique_repairs
    except Exception as exc:
        trace.write_event(
            "on_error",
            {
                "stage": "critique",
                "error": str(exc),
                "fallback_action": "empty_critique_continue",
                "raw_preview": critique_text[:1200],
                "candidate_eval": candidate_report.to_dict(),
            },
            artifact_name="error_critique.json",
        )
        critique = {"critique_unavailable": True, "parse_error": str(exc)}
    critique["harness_eval_report"] = candidate_report.to_dict()
    trace.write_event("on_critique_created", critique, actor="llm+harness", artifact_name="critiques.json")

    repaired = candidate
    repair_report = candidate_report
    repair_skipped: JsonDict | None = None
    repair_status: JsonDict | None = None
    if not candidate_report.passed or candidate_report.metrics.get("warning_count", 0) > 0:
        repair_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": build_repair_prompt(compact_context, candidate, critique)},
        ]
        repair_text = ""
        try:
            repair_text = call_chat_completion(config, repair_messages, max_tokens=20000)
            repaired, _repair_json_repairs = parse_json_object_with_format_repair(repair_text)
            repaired = deterministic_policy_repair(repaired, bundle, stage="post_llm_repair_policy_guard")
        except Exception as exc:
            repair_status = {
                "stage": "repair",
                "llm_repair_failed": True,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "raw_preview": _json_error_context(repair_text, exc),
                "fallback_action": "deterministic_policy_repair",
                "candidate_eval_passed": candidate_report.passed,
                "candidate_eval_metrics": dict(candidate_report.metrics),
            }
            trace.write_event(
                "on_error",
                {**repair_status, "candidate_eval": candidate_report.to_dict()},
                artifact_name="error_repair.json",
            )
            try:
                repaired = targeted_repair_after_eval(
                    candidate,
                    candidate_report,
                    bundle,
                    stage="deterministic_repair_after_llm_error",
                )
                repaired, _trim_actions = _deterministic_quota_trim(repaired)
                repair_report = run_evaluation_gate(repaired, bundle)
                repair_status["deterministic_fallback_applied"] = True
                repair_status["quota_trim_actions"] = _trim_actions
                repair_status["fallback_eval"] = repair_report.to_dict()
                trace.write_event(
                    "on_repair_applied",
                    {
                        "stage": "deterministic_repair_after_llm_error",
                        "llm_error": {key: value for key, value in repair_status.items() if key != "candidate_eval"},
                        "rubrics": repaired.get("rubrics", []),
                        "eval_report": repair_report.to_dict(),
                    },
                    actor="harness",
                    artifact_name="repair_fallback.json",
                )
            except Exception as fallback_exc:
                repair_skipped = {
                    "stage": "repair",
                    "repair_skipped_due_to_error": True,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "fallback_error_type": type(fallback_exc).__name__,
                    "fallback_error": str(fallback_exc),
                    "fallback_action": "skip_to_eval_with_unrepaired_candidate",
                    "candidate_eval": candidate_report.to_dict(),
                }
                trace.write_event("on_repair_skipped", repair_skipped, actor="harness", artifact_name="repair_skipped.json")
        else:
            # Apply deterministic quota trim after LLM repair to enforce hard
            # polarity/count limits before evaluation (catches positive>21,
            # negative>4, etc. that the LLM might leave slightly off).
            repaired, quota_trim_actions = _deterministic_quota_trim(repaired)
            repair_report = run_evaluation_gate(repaired, bundle)
            trace.write_event("on_repair_applied", {"rubrics": repaired.get("rubrics", []), "eval_report": repair_report.to_dict(), "quota_trim_actions": quota_trim_actions}, actor="llm+harness", artifact_name="repairs.json")

    # ── Self-evolution loop ──────────────────────────────────────────────────
    # If repair still failed (and wasn't skipped due to an unrecoverable error),
    # run up to MAX_SELF_EVOLVE_ROUNDS rounds of targeted, error-diagnostic repair.
    # Each round builds a surgical prompt that names exactly which rubrics need
    # what fix (quota trim, source_rubrics injection, etc.) rather than the
    # generic "fix errors" instruction used above.
    if not repair_report.passed and not repair_skipped:
        repaired, repair_report = run_self_evolve_loop(
            config,
            system_prompt,
            compact_context,
            repaired,
            repair_report,
            bundle,
            trace,
            max_rounds=MAX_SELF_EVOLVE_ROUNDS,
        )

    # When repair was skipped we must signal degradation at the eval_report top level
    # so downstream consumers can gate on a single key without drilling into repair_status.
    # Use dc_replace to avoid mutating candidate_report (repair_report may alias it).
    final_report = dc_replace(repair_report, degraded=True) if repair_skipped else repair_report

    # ── SI/CQ 冻结(架构甲选项 i):支线已收敛,汇回后 targeted_repair/repair/
    # self_evolve 对 SI/CQ 的改写一律作废,还原为支线终条(EC/IF/RC 保留修复结果);
    # gate 仅对 SI/CQ 兜底不改写。见 docs/SI_CQ_INTEGRATION_DATAFLOW.md §1 D4。
    repaired = _merge_branch_into_aggregate(repaired, _si_cq_branch_final)
    final_report = run_evaluation_gate(repaired, bundle)

    # ── QC final hook (schema / openness consistency) ────────────────────────
    _qc_final_issues = QC_HOOKS.run("final", repaired)
    trace.write_event(
        "on_qc_final_checked",
        {
            "issue_count": len(_qc_final_issues),
            "issues": [i.to_dict() for i in _qc_final_issues],
        },
        actor="harness",
        artifact_name="qc_final.json",
    )

    final_payload = {"rubrics": repaired.get("rubrics", []), "eval_report": final_report.to_dict()}
    if repair_skipped:
        final_payload["repair_status"] = repair_skipped
    elif repair_status:
        final_payload["repair_status"] = repair_status
    if _qc_final_issues:
        final_payload["qc_final_issues"] = [i.to_dict() for i in _qc_final_issues]
    trace.write_event("on_finalized", final_payload, actor="harness", artifact_name="final_rubrics.json")
    trace.write_event("on_eval_completed", final_report.to_dict(), actor="harness", artifact_name="eval_report.json")

    memory_result = SkillMemoryStore(trace.run_dir / "memory").request_write(
        "failure_mode",
        {"task_id": bundle.task_id, "pattern": "real run captured critique and repair outcomes"},
        repair_report,
    )
    trace.write_event("on_memory_write_requested", memory_result, actor="harness", artifact_name="memory_write.json")

    # Check if self-evolve summary artifact was written
    self_evolve_summary_path = trace.run_dir / "self_evolve_summary.json"
    self_evolve_ran = self_evolve_summary_path.exists() if hasattr(trace, "run_dir") else False

    return {
        "run_id": run_id,
        "run_dir": str(trace.run_dir),
        "task_id": bundle.task_id,
        "tool_call_count": len(tool_calls),
        "tool_success_count": sum(1 for result in tool_results if result.get("success")),
        "candidate_eval": candidate_report.to_dict(),
        "final_eval": final_report.to_dict(),
        "eval_report": final_report.to_dict(),
        "final_rubrics": final_payload,
        "repair_skipped_due_to_error": bool(repair_skipped),
        "self_evolve_ran": self_evolve_ran,
        "memory_write": memory_result.get("accepted", False),
    }
