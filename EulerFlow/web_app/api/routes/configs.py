# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Configuration listing endpoint."""

from fastapi import APIRouter, Depends

from ...core.config import AppConfig
from ...models.task import ConfigListResponse
from ..dependencies import get_config

router = APIRouter(prefix="/api/configs", tags=["configs"])


@router.get("", response_model=ConfigListResponse)
async def list_configs(
    config: AppConfig = Depends(get_config),
) -> ConfigListResponse:
    """List available agent configuration files."""
    configs = []
    config_dir = config.configs_dir

    for name in ('agent_baseline_search.yaml', 'agent_multi_deep_research.yaml', 'agent_multi_deep_research_compute.yaml', 'euler_deep_research_compute_docker.yaml'):
        f = config_dir / name
        if not f.is_file():
            continue
        configs.append(str(f.relative_to(config.project_root)).replace("\\", "/"))

    # Sort but put default first
    configs = sorted(configs)
    default = config.default_config
    if default in configs:
        configs.remove(default)
        configs.insert(0, default)

    return ConfigListResponse(configs=configs, default=default)
