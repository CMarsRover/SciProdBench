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
