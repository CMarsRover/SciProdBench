import hashlib
import json
from types import SimpleNamespace

from eulerflow.utils import sandbox_cleanup as cleanup


def test_plan_notes_never_authorize_container_deletion(tmp_path, monkeypatch):
    plan = tmp_path / 'plan.json'
    plan.write_text(json.dumps({'items': [{'notes': 'sandbox_id=unrelated-host-container'}]}))
    commands = []
    monkeypatch.setattr(cleanup.subprocess, 'run', lambda *args, **kwargs: commands.append(args))
    result = cleanup.cleanup_task_sandboxes(plan_file=plan, output_dir=tmp_path / 'output',
                                          report_path=None, registry_path=tmp_path / 'registry.json')
    assert result['destroyed'] == []
    assert commands == []


def test_cleanup_requires_task_scope_container_identity_and_labels(tmp_path, monkeypatch):
    sid = 'sbx_' + '1' * 12
    full_id = 'a' * 64
    registry = tmp_path / 'registry.json'
    registry.write_text(json.dumps({sid: {'sandbox_id': sid, 'container_name': sid, 'container_id': full_id[:12]}}))
    scope = hashlib.sha256(str(tmp_path.resolve()).encode()).hexdigest()
    labels = {'eulerflow.sandbox': '1', 'eulerflow.sandbox_id': sid, 'eulerflow.registry_scope': 'another-task'}
    commands = []

    def docker(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout=json.dumps([{'Id': full_id, 'Name': '/' + sid, 'Config': {'Labels': labels}}]), stderr='')

    monkeypatch.setattr(cleanup.subprocess, 'run', docker)
    kwargs = dict(plan_file=tmp_path / 'plan.json', output_dir=tmp_path / 'out', report_path=None, registry_path=registry)
    assert cleanup.cleanup_task_sandboxes(**kwargs)['destroyed'] == []
    assert not any(command[1] == 'rm' for command in commands)

    labels['eulerflow.registry_scope'] = scope
    destroyed = []
    monkeypatch.setattr(cleanup, '_container_alive', lambda _: False)
    monkeypatch.setattr(cleanup, '_destroy_container', lambda identity: destroyed.append(identity) or True)
    result = cleanup.cleanup_task_sandboxes(**kwargs)
    assert result['destroyed'] == [sid]
    assert destroyed == [full_id]


def test_unsafe_registry_ids_and_preexisting_entries_are_not_candidates(tmp_path):
    registry = tmp_path / 'registry.json'
    sid = 'sbx_' + '1' * 12
    registry.write_text(json.dumps({'--help': {}, '../../outside': {}, sid: {}}))
    assert cleanup._collect_sandbox_ids(registry, tmp_path / 'plan.json', {sid}) == []


def test_artifact_copy_rejects_non_basename_task_directories(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(cleanup.subprocess, 'run', lambda *args, **kwargs: calls.append(args))
    cleanup._copy_artifacts('a' * 64,
                            ['task_\\..\\..\\outside', 'task_../outside', 'task_..', 'task_C:', 'task_0', 'task_plot'],
                            tmp_path / 'artifacts')
    assert len(calls) == 2
    assert calls[0][0][3].endswith('task_0')
    assert calls[1][0][3].endswith('task_plot')


def test_nonempty_registry_sweep_only_prunes_verified_stopped_containers(tmp_path, monkeypatch):
    registry = tmp_path / 'registry.json'
    scope = hashlib.sha256(str(tmp_path.resolve()).encode()).hexdigest()
    handles = {}
    inspected = {}
    for digit, running, owner in [('1', False, scope), ('2', True, scope), ('3', False, 'foreign-scope')]:
        sid = 'sbx_' + digit * 12
        identity = digit * 64
        handles[sid] = {'container_name': sid, 'container_id': identity[:12]}
        inspected[identity[:12]] = {'Id': identity, 'Name': '/' + sid, 'State': {'Running': running},
                                  'Config': {'Labels': {'eulerflow.sandbox': '1', 'eulerflow.sandbox_id': sid,
                                                        'eulerflow.registry_scope': owner}}}
    registry.write_text(json.dumps(handles))
    state_queries = []

    def docker(command, **kwargs):
        if command[2] == '-f':
            state_queries.append(command[-1])
            state = inspected[command[-1][:12]]['State']['Running']
            return SimpleNamespace(returncode=0, stdout='true' if state else 'false', stderr='')
        return SimpleNamespace(returncode=0, stdout=json.dumps([inspected[command[-1]]]), stderr='')

    monkeypatch.setattr(cleanup.subprocess, 'run', docker)
    assert cleanup.sweep_orphan_registrations(registry) == ['sbx_' + '1' * 12]
    assert set(json.loads(registry.read_text())) == {'sbx_' + '2' * 12, 'sbx_' + '3' * 12}
    assert state_queries == ['1' * 64, '2' * 64]


def test_registry_sweep_retains_entries_when_state_is_not_confirmed(tmp_path, monkeypatch):
    sid, identity = 'sbx_' + '1' * 12, 'a' * 64
    registry = tmp_path / 'registry.json'
    contents = json.dumps({sid: {'container_name': sid, 'container_id': identity[:12]}})
    registry.write_text(contents)
    monkeypatch.setattr(cleanup, '_verified_container', lambda *args: identity)
    monkeypatch.setattr(cleanup.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout='', stderr='unavailable'))
    assert cleanup.sweep_orphan_registrations(registry) == []
    assert registry.read_text() == contents
