"""The review harness config and the configs derived from it."""

import pathlib

import hydra
from hydra.core.global_hydra import GlobalHydra
from omegaconf import OmegaConf

CONFIG_DIR = pathlib.Path(__file__).resolve().parents[2] / "config"
HARNESS = "eulerbench/agent_multi_deep_research_compute_harbor_review"
ARM = "eulerbench/ablation/multi_deep_research_compute_phased_review_{}"


def compose(name: str) -> dict:
    GlobalHydra.instance().clear()
    try:
        hydra.initialize_config_dir(config_dir=str(CONFIG_DIR), version_base=None)
        return OmegaConf.to_container(hydra.compose(config_name=name), resolve=True)
    finally:
        GlobalHydra.instance().clear()


def phase_machine(cfg: dict) -> dict:
    return next(m for m in cfg["main_agent"]["middleware"] if m["type"] == "PhaseMachineMiddleware")


def test_harness_has_every_review_layer_on():
    cfg = compose(HARNESS)
    main = cfg["main_agent"]
    assert main["subtask_contract"]["check"] == "harbor"
    assert main["subtask_contract"]["auto_resume"] == 1
    assert main["subtask_review"]["enabled"] is True
    assert main["subtask_review"]["agent"]["name"] == "reviewer"
    assert phase_machine(cfg)["review"] is True and phase_machine(cfg)["revision"] is True
    # The phase machine has to see the model's reply after every other middleware.
    after_model = [m["type"] for m in main["middleware"] if m["type"] not in ("ParallelWorkerMiddleware", "MetricsMiddleware")]
    assert after_model[-1] == "PhaseMachineMiddleware"
    assert cfg["reviewer"]["llm"]["pin_base"] is True
    assert any(m["type"] == "TurnClockMiddleware" for m in cfg["reviewer"]["middleware"])


def test_full_arm_is_the_harness():
    assert compose(ARM.format("full")) == compose(HARNESS)


def test_none_arm_only_turns_review_off():
    harness, none = compose(HARNESS), compose(ARM.format("none"))
    main = none["main_agent"]
    assert main["subtask_contract"]["check"] == "none"
    assert main["subtask_contract"]["auto_resume"] == 0
    assert main["subtask_review"]["enabled"] is False
    assert phase_machine(none)["review"] is False and phase_machine(none)["revision"] is False

    # With the switches put back, nothing else differs: same delegation, same budgets.
    none["review_layers"] = harness["review_layers"]
    main["subtask_contract"].update(check="harbor", auto_resume=1)
    main["subtask_review"]["enabled"] = True
    phase_machine(none).update(review=True, revision=True)
    assert none == harness


def test_coordinator_arm_only_drops_the_independent_reviewer():
    harness, arm = compose(HARNESS), compose(ARM.format("coordinator"))
    assert arm["main_agent"]["subtask_review"]["enabled"] is False
    arm["review_layers"]["independent"] = True
    arm["main_agent"]["subtask_review"]["enabled"] = True
    assert arm == harness


def test_all_agent_configs_resolve_to_openai_tools(monkeypatch):
    from miroflow.llm.factory import build_llm_client
    from miroflow.llm.gpt5_openai import GPT5OpenAIClient

    monkeypatch.delenv("ACTIVE_LLM_CONFIG", raising=False)
    monkeypatch.delenv("EULERFLOW_REVIEWER_LLM", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(GPT5OpenAIClient, "_create_client", lambda *args: None)
    paths = [*CONFIG_DIR.glob("agent*.yaml"), *(CONFIG_DIR / "eulerbench").rglob("*.yaml")]
    for path in paths:
        cfg = compose(str(path.relative_to(CONFIG_DIR).with_suffix("")))
        assert cfg["entrypoint"] in cfg
        for role in cfg.values():
            if not isinstance(role, dict) or "llm" not in role:
                continue
            client = build_llm_client(role["llm"])
            assert isinstance(client, GPT5OpenAIClient) and client.tool_protocol.name == "openai"
            for resource in [role["prompt"], *role.get("tools", [])]:
                assert (CONFIG_DIR.parent / resource).is_file(), (path, resource)
    for path in (CONFIG_DIR / "llm").glob("*.yaml"):
        client = build_llm_client({"_base_": str(path)})
        assert client.use_tool_calls and client.tool_protocol.name == "openai"
