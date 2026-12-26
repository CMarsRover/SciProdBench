"""Read EulerFlow launch settings for _llm_env.sh. Output is private to the shell."""
import os
from pathlib import Path
import sys

from dotenv import dotenv_values
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REVIEWER = "config/llm/base_claude48.yaml"


def launch_settings(scope, path, env):
    """Select complete provider pairs, keeping keys tied to their own endpoint."""
    if scope not in {"main", "full", "reviewer", "web"}:
        raise SystemExit("Unknown EulerFlow launch scope")
    file = dotenv_values(path, interpolate=False)

    def setting(key, default=""):
        return env.get(key) or file.get(key) or default

    def fail(message):
        raise SystemExit(f"{message}. Check {path} (see EulerFlow/.env.template).")

    model = (env.get("MODEL") or setting("EULERFLOW_MODEL", "deepseek-v4-pro-0813")).removeprefix("openai/")
    reviewer = setting("EULERFLOW_REVIEWER_LLM", DEFAULT_REVIEWER)
    protocol = setting("EULERFLOW_TOOL_PROTOCOL", "openai")
    if protocol not in ("openai", "native"):
        fail("EulerFlow requires OpenAI function tools (EULERFLOW_TOOL_PROTOCOL=openai)")
    if model.removesuffix("-thinking") == "claude-opus-4-8-anthropic":
        fail("Use claude-opus-4-8 via the OpenAI-compatible endpoint")
    if scope in ("full", "reviewer", "web"):
        config = ROOT / reviewer
        if not config.is_file():
            fail("Missing reviewer config " + reviewer)
        cfg = yaml.safe_load(config.read_text())
        if (cfg.get("provider_class") != "GPT5OpenAIClient"
                or cfg.get("tool_protocol", "openai") not in ("openai", "native")
                or cfg.get("use_tool_calls", True) is not True
                or cfg.get("native_tool_calls", True) is not True):
            fail("Reviewer must use OpenAI function tools")

    values = {"MODEL": "openai/" + model, "EULERFLOW_REVIEWER_LLM": reviewer}
    if scope in ("main", "full"):
        # A legacy .env may still set ACTIVE_LLM_CONFIG. Keep the Harbor
        # adapter's per-role --model selection when dotenv is loaded again.
        values["ACTIVE_LLM_CONFIG"] = ""
    # Prefer a complete environment pair over file settings. Never mix sources.
    for source in (env, file):
        for prefix in ("EULERFLOW_OPENAI", "OPENAI"):
            key, url = source.get(prefix + "_API_KEY"), source.get(prefix + "_BASE_URL")
            if key or url:
                if not key or not url:
                    fail(f"Set {prefix}_API_KEY and {prefix}_BASE_URL together")
                values.update(OPENAI_API_KEY=key, OPENAI_BASE_URL=url)
                break
        if "OPENAI_API_KEY" in values:
            break
    else:
        fail("Set OPENAI_API_KEY and OPENAI_BASE_URL together")
    values["EULERFLOW_TOOL_PROTOCOL"] = "openai"

    for name in ("SERPER_API_KEY", "SERPER_BASE_URL", "JINA_API_KEY", "JINA_BASE_URL",
                 "SUMMARY_LLM_BASE_URL", "SUMMARY_LLM_API_KEY", "SUMMARY_LLM_MODEL_NAME",
                 "NO_PROXY", "no_proxy", "EULERFLOW_WEB_MODEL"):
        if setting(name):
            values[name] = setting(name)
    if any(any(c in v for c in "\r\n\0") for v in values.values()):
        fail("Launch settings must be single-line values")
    return values


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.environ.get("EULERFLOW_ENV") or sys.stdout.isatty():
        sys.exit("Start EulerFlow with eval/run_eval.sh or web_app/run_review_web.sh.")
    settings = launch_settings(sys.argv[1], Path(os.environ["EULERFLOW_ENV"]), os.environ)
    for name, value in settings.items():
        print(f"{name}={value}")
