"""Serialize Web executions while legacy tools inherit process environment paths."""

import os
import threading
from contextlib import contextmanager

_SLOT = threading.Lock()
_PATH_KEYS = ('PLAN_FILE_PATH', 'EULER_TRACES_DIR', 'EULER_SANDBOX_EXEC_JSONL',
              'EULER_CONSOLE_MD', 'SANDBOX_REGISTRY_DIR', 'SANDBOX_ARCHIVE_DIR',
              'SANDBOX_TMPFILES_DIR')


@contextmanager
def execution_slot(cancelled):
    while not _SLOT.acquire(timeout=0.1):
        if cancelled():
            yield False
            return
    original = {key: os.environ.get(key) for key in _PATH_KEYS}
    cwd = os.getcwd()
    try:
        yield not cancelled()
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        os.chdir(cwd)
        _SLOT.release()
