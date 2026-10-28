from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

docker = pytest.importorskip("docker.errors")

from eulerflow.tool.mcp_servers import code_sandbox_docker as sandbox


@pytest.mark.asyncio
async def test_created_kernel_is_bound_only_to_loopback(monkeypatch):
    from docker.utils import convert_port_bindings

    bindings = []
    labels = []
    container = SimpleNamespace(name="offline", id="offline-container")

    def create(**kwargs):
        bindings.append(convert_port_bindings(kwargs["ports"]))
        labels.append(kwargs["labels"])
        return container

    monkeypatch.setattr(sandbox, "_docker", lambda: SimpleNamespace(containers=SimpleNamespace(run=create)))
    monkeypatch.setattr(sandbox, "_ensure_initialized", AsyncMock())
    monkeypatch.setattr(sandbox, "_wait_gateway_ready", AsyncMock())
    monkeypatch.setattr(sandbox, "_create_kernel", AsyncMock(return_value="offline-kernel"))
    monkeypatch.setattr(sandbox, "_persist_registry", AsyncMock())
    monkeypatch.setattr(sandbox, "_container_host_port", lambda _: 54321)
    monkeypatch.setattr(sandbox, "_G", SimpleNamespace(registry={}))
    create_sandbox = getattr(sandbox.create_sandbox, "fn", sandbox.create_sandbox)

    result = await create_sandbox()

    assert "Sandbox created" in result
    assert bindings[0]["8888/tcp"][0]["HostIp"] == "127.0.0.1"

    assert labels[0]['eulerflow.registry_scope'] == sandbox.REGISTRY_SCOPE


@pytest.mark.asyncio
async def test_discovery_never_adopts_or_removes_another_scope(monkeypatch):
    remove = AsyncMock()
    foreign = SimpleNamespace(labels={'eulerflow.sandbox': '1', 'eulerflow.registry_scope': 'foreign-task'},
                              status='exited', remove=remove)
    filters_seen = []

    def containers(**options):
        filters_seen.append(options['filters'])
        return [foreign]

    monkeypatch.setattr(sandbox, '_docker', lambda: SimpleNamespace(containers=SimpleNamespace(list=containers)))
    monkeypatch.setattr(sandbox, '_load_registry_sync', lambda: {})
    monkeypatch.setattr(sandbox, '_persist_registry', AsyncMock())
    monkeypatch.setattr(sandbox, '_G', SimpleNamespace(registry={}))
    await sandbox._adopt_orphan_containers()
    remove.assert_not_called()
    assert sandbox._G.registry == {}
    assert f'eulerflow.registry_scope={sandbox.REGISTRY_SCOPE}' in filters_seen[0]['label']
