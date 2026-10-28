from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from web_app.api.dependencies import get_session_manager, get_task_executor
from web_app.core.config import config
from web_app.core.session_manager import SessionManager
from web_app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'sessions_dir', tmp_path / 'sessions')
    monkeypatch.setattr(config, 'uploads_dir', tmp_path / 'uploads')
    monkeypatch.setattr(config, 'logs_dir', tmp_path / 'runs')
    monkeypatch.setattr(config, 'max_upload_size_mb', 1)
    manager = SessionManager(config.sessions_dir)
    app.dependency_overrides[get_session_manager] = lambda: manager
    app.dependency_overrides[get_task_executor] = lambda: SimpleNamespace(submit_task=lambda **kw: None)
    try:
        with TestClient(app, base_url='http://127.0.0.1:8000') as connection:
            yield connection, manager
    finally:
        app.dependency_overrides.clear()


def test_unknown_configuration_never_starts_task(client):
    connection, manager = client
    response = connection.post('/api/tasks', json={'task_description': 'test', 'config_path': '../../outside.yaml'})
    assert response.status_code == 422
    assert manager.list_tasks()[1] == 0


def test_upload_limit_and_filename_are_enforced_before_retention(client):
    connection, _ = client
    assert connection.post('/api/upload', files={'file': ('../outside.txt', b'data')}).status_code == 400
    assert connection.post('/api/upload', files={'file': ('data.txt', b'x' * (1024 * 1024 + 1))}).status_code == 413
    assert not any(config.uploads_dir.iterdir())


def test_sandbox_empty_and_task_owned_download(client, tmp_path):
    connection, manager = client
    task_id = 'task_' + '1' * 12
    manager.create_task(task_id, 'test', 'config/agent_baseline_search.yaml')
    response = connection.get(f'/api/tasks/{task_id}/sandbox')
    assert response.status_code == 200
    assert response.json()['executions'] == []
    run = config.logs_dir / 'one'
    artifact = run / 'workspace' / 'artifacts' / 'result.csv'
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b'x\n1\n')
    manager.update_task(task_id, {'log_path': str(run)})
    response = connection.get(f'/api/tasks/{task_id}/sandbox/file', params={'path': 'result.csv'})
    assert response.status_code == 200
    assert response.content == b'x\n1\n'
    assert response.headers['content-disposition'].startswith('attachment;')
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert connection.get(f'/api/tasks/{task_id}/sandbox/file', params={'path': '../../sessions/a.json'}).status_code == 404
    assert connection.get(f'/api/tasks/{task_id}/logs').status_code == 404


def test_session_identifier_cannot_escape_directory(tmp_path):
    manager = SessionManager(tmp_path)
    with pytest.raises(ValueError):
        manager.get_task('../../outside')
