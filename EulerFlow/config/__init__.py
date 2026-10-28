# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

import os
import pathlib
import threading
from datetime import datetime

import hydra
import omegaconf
from hydra.core.global_hydra import GlobalHydra

_hydra_lock = threading.Lock()


def load_config(config_path: str, *overrides) -> omegaconf.DictConfig:
    """Initialize Hydra and load configuration with timestamped output directory."""

    config_name = config_path.replace("\\", "/")
    if config_name.startswith("config/"):
        config_name = config_name[7:]
    if config_name.endswith((".yaml", ".yml")):
        config_name = os.path.splitext(config_name)[0]

    output_dir_override = None
    for override in overrides:
        if override.startswith("output_dir="):
            output_dir_override = override.split("=", 1)[1]
            break

    with _hydra_lock:
        GlobalHydra.instance().clear()
        try:
            hydra.initialize_config_dir(
                config_dir=str(pathlib.Path(__file__).parent.absolute()),
                version_base=None,
            )
            cfg = hydra.compose(config_name=config_name, overrides=list(overrides))
            cfg = omegaconf.OmegaConf.create(
                omegaconf.OmegaConf.to_container(cfg, resolve=True)
            )
        finally:
            GlobalHydra.instance().clear()

    if output_dir_override is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = pathlib.Path(cfg.output_dir) / f"{config_name}_{timestamp}"
        output_dir.mkdir(parents=True, exist_ok=True)
        cfg.output_dir = str(output_dir)
    else:
        output_dir = pathlib.Path(cfg.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        cfg.output_dir = str(output_dir)

    return cfg
