"""Exercise the Harbor launchers without real credentials, Docker or model calls."""
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT.parents[2]
TASK = "harborformat/chemistry/q_909fa571"
CLI = ROOT / "eval/run_eval.sh"
pytestmark = pytest.mark.skipif(
    not (WORKSPACE / TASK / "task.toml").exists(), reason="requires the Harbor workspace"
)


@pytest.fixture
def launch(tmp_path):
    settings = tmp_path / "test.env"
    settings.write_text(
        "OPENAI_BASE_URL=https://example.invalid/v1\n"
        "OPENAI_API_KEY='local $test=value'\n"
        "EULERFLOW_MODEL=fixture-model\n"
        "SERPER_API_KEY=search-fixture\n"
    )
    env = {
        "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
        "HOME": str(tmp_path),
        "EULERFLOW_ENV": str(settings),
        "HARBOR_BIN": str(tmp_path / "harbor"),
    }
    # A foreground job polls for completion. Skip real sleeps in this fixture.
    for name, body in {
        "sleep": "exit 0",
        "harbor": r"""
set -eu
test "$SERPER_API_KEY" = search-fixture
test "$OPENAI_API_KEY" = 'local $test=value'
test "$EULERFLOW_TOOL_PROTOCOL" = openai
test "$EULERFLOW_REVIEWER_LLM" = config/llm/base_claude48.yaml
while (($#)); do
    case "$1" in
        --jobs-dir) jobs="$2"; shift ;;
        --job-name) job="$2"; shift ;;
        --model) test "$2" = "$MODEL"; shift ;;
    esac
    shift
done
mkdir -p "$jobs/$job/q_909fa571__test/verifier"
echo 1 > "$jobs/$job/q_909fa571__test/verifier/reward.txt"
echo "$EULERFLOW_HARBOR_CONFIG $MODEL" >> "$HOME/invocations"
""",
        "tmux": r"""
case " $* " in
    *" list-windows "*) exit 1 ;;
    *" new-session "*) bash -c "${!#}" ;;
esac
""",
    }.items():
        executable = tmp_path / name
        executable.write_text("#!/bin/bash\n" + body + "\n")
        executable.chmod(0o700)

    def run(*args, ok=True):
        result = subprocess.run(
            [str(CLI), *args, "--logs", str(tmp_path / "logs")],
            env=env, cwd=WORKSPACE, capture_output=True, text=True, timeout=15
        )
        output = result.stdout + result.stderr
        assert "local $test" not in output and "reviewer-fixture" not in output
        assert (result.returncode == 0) == ok, output
        return output

    return run, settings


@pytest.mark.parametrize("args,arm", [
    (["single"], "baseline"), (["multi"], "full"),
    (["multi", "--review", "none"], "none"),
    (["multi", "--review", "coordinator"], "coordinator"),
    (["review"], "full"), (["baseline"], "baseline"),
    (["coordinator"], "coordinator"), (["none"], "none"),
])
def test_modes_and_legacy_aliases(launch, tmp_path, args, arm):
    run, settings = launch
    settings.unlink()
    assert f"arm={arm} " in run(*args, "--task", TASK, "--dry-run")
    tasks = tmp_path / "tasks.txt"
    tasks.write_text(TASK + "\n")
    assert f"({arm})" in run(*args, "--tasks", str(tasks), "--dry-run")


def test_single_and_multi_share_openai_endpoint(launch, tmp_path):
    run, settings = launch
    run("single", "--task", TASK)
    assert "baseline_search_code_harbor.yaml openai/fixture-model" in (tmp_path/"invocations").read_text()
    run("multi", "--task", TASK)
    run("multi", "--review", "none", "--task", TASK)
    assert "review_none.yaml" in (tmp_path/"invocations").read_text()
    run("single", "--review", "full", "--dry-run", ok=False)


def test_launcher_accepts_only_openai_tools(launch, tmp_path):
    run, settings = launch
    for alias in ("openai", "native"):
        run("multi", "--model", "claude-opus-4-8", "--protocol", alias, "--task", TASK)
    for removed in ("text", "text_harbor", "xml"):
        run("multi", "--protocol", removed, "--task", TASK, ok=False)
    run("multi", "--model", "claude-opus-4-8-anthropic", "--task", TASK, ok=False)
    with settings.open("a") as out:
        out.write("EULERFLOW_REVIEWER_LLM=config/llm/missing.yaml\n")
    assert "Missing reviewer config" in run("multi", "--task", TASK, ok=False)
    assert len((tmp_path / "invocations").read_text().splitlines()) == 2


def test_batch_worker_inherits_model_and_selects_config(launch, tmp_path):
    run, settings = launch
    tasks = tmp_path/"tasks.txt"
    tasks.write_text(TASK+"\n")
    run("ablation", "--parallel", "1", "--tasks", str(tasks), "--model", "cli-model")
    records = (tmp_path/"invocations").read_text().splitlines()
    assert len(records) == 3 and all(r.endswith(" openai/cli-model") for r in records)
    for suffix in ("review_full.yaml", "review_none.yaml", "baseline_search_code_harbor.yaml"):
        assert any(suffix in r for r in records)


def test_provider_pairs_and_web_defaults(tmp_path):
    from eval.launch_env import launch_settings

    path = tmp_path / ".env"
    path.write_text(
        "OPENAI_API_KEY=general\nOPENAI_BASE_URL=https://general.invalid\n"
        "EULERFLOW_OPENAI_API_KEY=scoped\nEULERFLOW_OPENAI_BASE_URL=https://scoped.invalid\n"
        "ANTHROPIC_API_KEY=independent\nANTHROPIC_BASE_URL=https://review.invalid/v1/\n"
    )
    for scope in ("web", "full"):
        values = launch_settings(scope, path, {})
        assert values["OPENAI_API_KEY"] == "scoped"
        assert values["OPENAI_BASE_URL"] == "https://scoped.invalid"
        assert "ANTHROPIC_BASE_URL" not in values
    assert launch_settings("reviewer", path, {})["OPENAI_API_KEY"] == "scoped"
    with pytest.raises(SystemExit, match="OPENAI_BASE_URL"):
        launch_settings("main", path, {"OPENAI_API_KEY": "unpaired"})
    shell = {"OPENAI_API_KEY": "shell", "OPENAI_BASE_URL": "https://shell.invalid"}
    assert launch_settings("main", path, shell)["OPENAI_API_KEY"] == "shell"


def test_template_contains_no_credentials():
    from dotenv import dotenv_values

    template = dotenv_values(ROOT / ".env.template", interpolate=False)
    assert template["OPENAI_API_KEY"] == template["OPENAI_BASE_URL"] == ""
    assert "ANTHROPIC_API_KEY" not in template
    assert not any(value for key, value in template.items() if key.endswith("_API_KEY"))
    assert not template.get("ACTIVE_LLM_CONFIG")
