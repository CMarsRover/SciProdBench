import asyncio
import threading
from types import SimpleNamespace

from web_app.core.config import AppConfig
from web_app.core.session_manager import SessionManager
from web_app.core.task_executor import TaskExecutor

TASK_ID = 'task_' + '2' * 12


def executor(tmp_path):
    manager = SessionManager(tmp_path / 'sessions')
    manager.create_task(TASK_ID, 'test', 'config/agent_baseline_search.yaml')
    return TaskExecutor(AppConfig(), manager)


def test_pause_pending_prevents_start_and_resume_waits_for_previous_thread(tmp_path, monkeypatch):
    runner = executor(tmp_path)
    assert runner.pause_task(TASK_ID)
    assert runner.session_manager.get_task(TASK_ID).status == 'paused'
    release = threading.Event()
    thread = threading.Thread(target=lambda: release.wait(3))
    runner._running_tasks[TASK_ID] = thread
    thread.start()
    assert not runner.resume_task(TASK_ID, 'test', 'config/agent_baseline_search.yaml')
    assert runner.session_manager.get_task(TASK_ID).status == 'paused'
    release.set()
    thread.join(3)
    submissions = []
    monkeypatch.setattr(runner, 'submit_task', lambda *args: submissions.append(args))
    assert runner.resume_task(TASK_ID, 'test', 'config/agent_baseline_search.yaml')
    assert len(submissions) == 1


def test_cancel_is_idempotent_and_worker_does_not_delete_new_registration(tmp_path, monkeypatch):
    runner = executor(tmp_path)
    calls = []
    runner._task_loops[TASK_ID] = (SimpleNamespace(call_soon_threadsafe=lambda callback: calls.append(callback)),
                                  SimpleNamespace(cancel=lambda: None))
    assert runner.cancel_task(TASK_ID)
    assert runner.cancel_task(TASK_ID)
    assert len(calls) == 1
    runner.session_manager.update_task(TASK_ID, {'status': 'pending'})
    newer_thread = threading.Thread()
    runner._running_tasks[TASK_ID] = newer_thread
    monkeypatch.setattr(runner, '_execute_task_sync', lambda *args: None)
    runner._run_task_sync(TASK_ID, 'test', 'config/agent_baseline_search.yaml', None)
    assert runner._running_tasks[TASK_ID] is newer_thread


def test_repeated_cancellation_does_not_interrupt_resource_cleanup(tmp_path, monkeypatch):
    runner = executor(tmp_path)
    runner.session_manager.update_task(TASK_ID, {'status': 'paused'})

    async def scenario():
        entered, release, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def close(*args):
            entered.set()
            await release.wait()
            finished.set()

        monkeypatch.setattr(runner, '_finish_resources', close)
        task = asyncio.create_task(runner._run_task(TASK_ID, 'test', 'config/agent_baseline_search.yaml', None))
        await entered.wait()
        task.cancel()
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done() and not finished.is_set()
        release.set()
        await task
        assert finished.is_set()

    asyncio.run(scenario())
