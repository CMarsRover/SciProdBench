#!/usr/bin/env python3
"""EulerBench 逐-rubric 评测 — 路径 / judge / 环境 配置。

设计目标：数据零搬运。本模块只声明"两棵树"在哪里、judge 怎么配，
发现器(index.py)按 (subject, query_id) 做 join，新加的 batch / 模型 / 题目
只要落进约定目录，重跑即自动纳入。
"""

from __future__ import annotations

import os
from pathlib import Path

# ── 路径根 ────────────────────────────────────────────────────────────────────
# eval_rubric/ 位于 EulerFlow/ 下；EulerFlow/ 是 EULER_ROOT；其上是 repo 根。
EULER_ROOT = Path(__file__).resolve().parent.parent           # .../EulerFlow
REPO_ROOT = EULER_ROOT.parent                                 # .../DRA-EulerFlow

# 题目 + rubric 树：data/eulerbench/finaltasksNew/<subject>/<qid>/rubrics.json
# finaltasksNew = 去重已物理落地的数据集（四科全覆盖，被删 rubric 已从文件移除，physics 已升 v6 schema）；
# 无需代码层再去重。旧 data/eulerbench/finaltasks 为去重前全量，保留作 diff/考古。
TASKS_ROOT = REPO_ROOT / "data" / "eulerbench" / "finaltasksNew"

# 报告产物树：logs/.../<subject>/batch_<ts>/<model>/<qid>/<run_id>/workspace/report/report_<qid>.md
REPORTS_ROOT = EULER_ROOT / "logs" / "eulerbench_search_8models"

# 评测产物根：统一放在本模块目录下 eval_rubric/results/<subject>/，与程序、文档同处。
# （cache/ 布局与 stability_pipeline.py 兼容，写在 <RESULT_ROOT>/<subject>/）
RESULT_ROOT = Path(__file__).resolve().parent / "results"

# 复用 researchrubrics 的稳定性分析器
RESEARCHRUBRICS_ROOT = REPO_ROOT / "researchrubrics"
STABILITY_PIPELINE = RESEARCHRUBRICS_ROOT / "scripts" / "stability_pipeline.py"
# 凭证与 EulerFlow 主程序统一走 EulerFlow/.env（LLM_* 优先，缺省回退 OPENAI_*）
DEFAULT_ENV_FILE = EULER_ROOT / ".env"

SUBJECTS = ("physics", "chemistry", "computerscience", "biology")

# 报告质量门：< 此字节数视为退化产物（handoff §9：空报告/短轮提前终止）
DEFAULT_MIN_REPORT_BYTES = 2000

# ── 报告模型（被评测对象）标签 ────────────────────────────────────────────────
# 目录名即模型 key；新增模型只要 batch 目录里出现即被发现，标签缺失则回退原名。
REPORT_LABEL = {
    "qwen": "Qwen",
    "deepseek": "DeepSeek",
    "kimi25": "Kimi-2.5",
    "glm51": "GLM-5.1",
    "glm52": "GLM-5.2",
    "gpt55": "GPT-5.5",
    "claude47": "Claude-Opus-4.7",
    "claude48": "Claude-Opus-4.8",
}
REPORT_ORDER = ["qwen", "deepseek", "kimi25", "glm51", "glm52", "gpt55", "claude47", "claude48"]

# ── Judge 模型（评测者）配置 ──────────────────────────────────────────────────
# 端点已从旧中转切到 aigateway.paperbypass.com（见 EulerFlow/.env）。
# litellm 的 "openai/" 前缀 = 走 OpenAI 兼容协议，其后才是发给网关的真实模型名；
# 新网关要求带厂商前缀（google/...），故 gemini = openai/google/gemini-3.1-pro-preview。
# 其余 judge 别名仍是旧端点的模型名，未在新网关验证过（主线只用 gemini）。
JUDGE_MODELS = {
    "claude": "openai/claude-opus-4-7",
    "gemini": "openai/google/gemini-3.1-pro-preview",
    "gpt": "openai/gpt-5.5",
    "deepseek": "openai/deepseek-v4-pro",
    "sonnet": "openai/claude-sonnet-4-6",
    "gpt52": "openai/gpt-5.2",
    "gemini3": "openai/gemini-3-pro-preview",
}
# 旧 35 中转的命名覆盖：只有 gemini 在两端名字不同（新网关要求 google/ 厂商前缀），
# 其余别名两端同名。judge_model() 按 base_url 运行时选择，切网关无需改代码。
JUDGE_MODELS_35_OVERRIDE = {
    "gemini": "openai/gemini-3.1-pro-preview",
}


def judge_model(judge: str, base_url: str | None) -> str:
    """按当前网关解析 judge 的 litellm 模型串（pb 网关带厂商前缀，35 中转用旧名）。"""
    if base_url and "paperbypass" not in base_url:
        return JUDGE_MODELS_35_OVERRIDE.get(judge, JUDGE_MODELS[judge])
    return JUDGE_MODELS[judge]
JUDGE_GROUP_1 = ["claude", "gemini", "gpt", "deepseek"]
JUDGE_GROUP_2 = ["sonnet", "gpt52", "gemini3", "deepseek"]
JUDGE_ORDER = JUDGE_GROUP_1 + [j for j in JUDGE_GROUP_2 if j not in JUDGE_GROUP_1]
JUDGE_LABEL = {
    "claude": "Claude Opus 4.7",
    "gemini": "Gemini 3.1 Pro",
    "gpt": "GPT-5.5",
    "deepseek": "DeepSeek V4 Pro",
    "sonnet": "Sonnet 4.6",
    "gpt52": "GPT-5.2",
    "gemini3": "Gemini 3 Pro",
}

# Judge 专属推理/温度参数（依据各模型官方文档，见 evaluate_all_reports.py 注释）。
JUDGE_PARAMS: dict[str, dict] = {
    "claude": {},
    "gemini": {"temperature": 0.2, "extra_body": {"thinking_config": {"thinking_level": "low"}}},
    "gpt": {"extra_body": {"reasoning_effort": "none"}},
    "deepseek": {"temperature": 0.0, "extra_body": {"thinking": {"type": "disabled"}}},
    "sonnet": {"temperature": 0.0, "extra_body": {"thinking": {"type": "disabled"}}},
    "gpt52": {"temperature": 0.0, "extra_body": {"reasoning_effort": "none"}},
    "gemini3": {"temperature": 0.2, "extra_body": {"thinking_config": {"thinking_level": "low"}}},
}


# ── .env ──────────────────────────────────────────────────────────────────────
def load_env(env_file: Path = DEFAULT_ENV_FILE) -> tuple[str | None, str | None]:
    """加载 base_url / api_key；已存在的环境变量不覆盖。返回 (base_url, api_key)。

    变量名 LLM_BASE_URL / LLM_API_KEY 优先，缺失时回退 EulerFlow 主程序的
    OPENAI_BASE_URL / OPENAI_API_KEY，故两边可共用同一份 EulerFlow/.env。
    """
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    base_url = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    return base_url, api_key
