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

    for f in config_dir.rglob("agent*.yaml"):
        configs.append(str(f.relative_to(config.project_root)).replace("\\", "/"))

    # Sort but put default first
    configs = sorted(configs)
    if config.web_configs:
        # Only the configurations the page is meant to offer, in their given order.
        configs = [c for c in config.web_configs if (config.project_root / c).is_file()]
    default = config.default_config if config.default_config in configs else (configs[0] if configs else config.default_config)
    if default in configs:
        configs.remove(default)
        configs.insert(0, default)

    return ConfigListResponse(configs=configs, default=default)
