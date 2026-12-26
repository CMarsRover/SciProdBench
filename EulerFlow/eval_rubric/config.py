"""Environment-based configuration for the report judge."""
import os

SUBJECTS = ("biology", "chemistry", "computerscience", "physics")
JUDGE_PARAMS = {
    "gemini": {
        "temperature": 0.2,
        "extra_body": {"thinking_config": {"thinking_level": "low"}},
    },
}


def judge_model(judge: str, base_url: str | None = None) -> str:
    if judge != "gemini":
        raise ValueError("This evaluator uses the frozen Gemini report-judge protocol")
    return os.environ.get("JUDGE_MODEL", "openai/gemini-3.1-pro-preview")


def load_env() -> tuple[str | None, str | None]:
    return os.environ.get("JUDGE_BASE_URL"), os.environ.get("JUDGE_API_KEY")
