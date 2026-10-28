import os
import threading

import pytest

from web_app.core.execution_scope import execution_slot


def test_execution_paths_are_serialized_and_restored(monkeypatch):
    monkeypatch.setenv('EULER_SANDBOX_EXEC_JSONL', 'original-path')
    first_entered, release = threading.Event(), threading.Event()
    second_started, second_entered = threading.Event(), threading.Event()
    observed = []

    def first():
        with execution_slot(lambda: False) as acquired:
            assert acquired
            os.environ['EULER_SANDBOX_EXEC_JSONL'] = 'first-run'
            first_entered.set()
            release.wait(3)
            observed.append(os.environ['EULER_SANDBOX_EXEC_JSONL'])

    def second():
        second_started.set()
        with execution_slot(lambda: False) as acquired:
            assert acquired
            observed.append(os.environ['EULER_SANDBOX_EXEC_JSONL'])
            second_entered.set()

    a, b = threading.Thread(target=first), threading.Thread(target=second)
    a.start()
    assert first_entered.wait(2)
    b.start()
    assert second_started.wait(2)
    assert not second_entered.wait(0.15)
    release.set()
    a.join(3)
    b.join(3)
    assert not a.is_alive() and not b.is_alive()
    assert observed == ['first-run', 'original-path']
    assert os.environ['EULER_SANDBOX_EXEC_JSONL'] == 'original-path'


def test_exception_restores_paths(monkeypatch):
    monkeypatch.delenv('EULER_CONSOLE_MD', raising=False)
    with pytest.raises(RuntimeError), execution_slot(lambda: False):
        os.environ['EULER_CONSOLE_MD'] = 'temporary-path'
        raise RuntimeError('test')
    assert 'EULER_CONSOLE_MD' not in os.environ


def test_waiting_cancel_does_not_wait_for_running_task():
    result = []
    with execution_slot(lambda: False):
        def wait():
            with execution_slot(lambda: True) as acquired:
                result.append(acquired)
        thread = threading.Thread(target=wait)
        thread.start()
        thread.join(2)
        assert not thread.is_alive()
    assert result == [False]
