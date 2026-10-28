import json

import pytest

from web_app.core.sandbox import artifact_bytes, sandbox_snapshot


def test_empty_run_never_invents_execution(tmp_path):
    run = tmp_path / 'run'
    run.mkdir()
    assert sandbox_snapshot(run, tmp_path)['executions'] == []
    assert sandbox_snapshot(run, tmp_path)['files'] == []


def test_records_are_read_only_bounded_and_inert(tmp_path):
    run = tmp_path / 'run'
    traces = run / 'traces'
    traces.mkdir(parents=True)
    record = {'execution_count': 1, 'kind': 'python', 'source': 'print(2)',
              'sandbox_id': 'sb', 'exit_code': 0, 'outputs': [
                  {'type': 'stream', 'name': 'stdout', 'text': '2\n'},
                  {'type': 'display_data', 'data': {'text/html': '<script>x</script>', 'text/plain': 'value'}},
              ]}
    (traces / 'sandbox_exec.jsonl').write_text(json.dumps(record) + '\n{partial', encoding='utf-8')
    result = sandbox_snapshot(run, tmp_path)
    assert result['executions'][0]['stdout'] == '2\n'
    assert result['executions'][0]['result'] == 'value'
    assert '<script>' not in json.dumps(result)


def test_artifacts_reject_traversal_sensitive_files_and_active_preview(tmp_path):
    run = tmp_path / 'run'
    files = run / 'workspace' / 'artifacts'
    files.mkdir(parents=True)
    (files / 'result.csv').write_text('x,y\n1,2\n', encoding='utf-8')
    (files / '.env').write_text('ignored', encoding='utf-8')
    (files / 'page.html').write_text('<script>ignored</script>', encoding='utf-8')
    assert [item['path'] for item in sandbox_snapshot(run, tmp_path)['files']] == ['page.html', 'result.csv']
    assert artifact_bytes(run, tmp_path, 'result.csv', preview=True)[0].startswith(b'x,y')
    assert artifact_bytes(run, tmp_path, 'page.html', preview=False)[1] == 'application/octet-stream'
    for name in ['../result.csv', '/result.csv', 'C:/result.csv', '.env', 'a\\b', 'a/../result.csv']:
        with pytest.raises(ValueError):
            artifact_bytes(run, tmp_path, name)
    with pytest.raises(ValueError):
        artifact_bytes(run, tmp_path, 'page.html', preview=True)


def test_artifacts_reject_symlinks_and_foreign_run(tmp_path):
    run = tmp_path / 'run'
    files = run / 'workspace' / 'artifacts'
    files.mkdir(parents=True)
    outside = tmp_path / 'outside.txt'
    outside.write_text('private', encoding='utf-8')
    try:
        (files / 'link.txt').symlink_to(outside)
    except OSError:
        pytest.skip('This Windows account cannot create symbolic links')
    assert sandbox_snapshot(run, tmp_path)['files'] == []
    with pytest.raises(ValueError):
        artifact_bytes(run, tmp_path, 'link.txt')
    with pytest.raises(ValueError):
        sandbox_snapshot(tmp_path.parent, tmp_path)


def test_long_execution_text_is_bounded_and_explicitly_marked(tmp_path):
    run = tmp_path / 'run'
    traces = run / 'traces'
    traces.mkdir(parents=True)
    (traces / 'sandbox_exec.jsonl').write_text(json.dumps({'kind': 'python', 'source': 'x' * 70000}) + '\n')
    view = sandbox_snapshot(run, tmp_path)
    assert len(view['executions'][0]['source'].encode()) == 65536
    assert view['truncated'] is True
