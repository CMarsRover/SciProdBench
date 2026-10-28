"""Bounded, read-only views of one task's sandbox records and copied artifacts."""

import json
import os
import stat
import struct
from pathlib import Path, PurePosixPath

RECORD_BYTES = 2 * 1024 * 1024
TEXT_BYTES = 64 * 1024
DOWNLOAD_BYTES = 16 * 1024 * 1024
TEXT_EXTENSIONS = {'.txt', '.md', '.csv', '.tsv', '.json', '.jsonl', '.py', '.r', '.tex', '.yaml', '.yml', '.log'}
PRIVATE_EXTENSIONS = {'.key', '.pem', '.p12', '.pfx', '.crt', '.env'}


def _safe_name(path):
    return all(part and not part.startswith('.') and ':' not in part and
               part.lower() not in {'credentials', 'secrets', 'id_rsa', 'id_ed25519'}
               and Path(part).suffix.lower() not in PRIVATE_EXTENSIONS
               for part in path.parts)


def _contained(path, root):
    root = root.resolve()
    absolute = Path(os.path.abspath(path))
    if absolute != root and not absolute.is_relative_to(root):
        raise ValueError('Path is outside task storage')
    current = absolute
    while current != root:
        linked = current.is_symlink() or (hasattr(current, 'is_junction') and current.is_junction())
        if linked:
            raise ValueError('Links are not served')
        current = current.parent
    if not absolute.resolve().is_relative_to(root):
        raise ValueError('Path is outside task storage')
    return absolute


def _opened_path(fd, fallback):
    if os.name == 'nt':
        import ctypes
        import msvcrt
        buffer = ctypes.create_unicode_buffer(32768)
        function = ctypes.windll.kernel32.GetFinalPathNameByHandleW
        function.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
        length = function(msvcrt.get_osfhandle(fd), buffer, len(buffer), 0)
        if not length or length >= len(buffer):
            raise ValueError('Cannot verify artifact handle')
        name = buffer.value
        if name.startswith('\\\\?\\UNC\\'):
            name = '\\\\' + name[8:]
        elif name.startswith('\\\\?\\'):
            name = name[4:]
        return Path(name).resolve()
    proc = Path(f'/proc/self/fd/{fd}')
    return proc.resolve() if proc.exists() else fallback.resolve()


def _read(path, root, limit, *, tail=False):
    path = _contained(path, root)
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0))
    try:
        if not _opened_path(fd, path).is_relative_to(root.resolve()) or not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('Invalid artifact')
        size = os.fstat(fd).st_size
        if size > limit and not tail:
            raise ValueError('Artifact exceeds download limit')
        offset = max(0, size - limit) if tail else 0
        os.lseek(fd, offset, os.SEEK_SET)
        chunks = []
        remaining = min(size, limit)
        while remaining:
            part = os.read(fd, min(remaining, 65536))
            if not part:
                break
            chunks.append(part)
            remaining -= len(part)
        data = b''.join(chunks)
        if tail and offset:
            data = data.partition(b'\n')[2]
        return data, size > limit
    finally:
        os.close(fd)


def _run(log_dir, logs_root):
    run = _contained(Path(log_dir), Path(logs_root))
    if run == Path(logs_root).resolve():
        raise ValueError('Task run directory required')
    return run


def _text(value):
    if isinstance(value, list):
        value = ''.join(item for item in value if isinstance(item, str))
    return value.encode('utf-8')[:TEXT_BYTES].decode('utf-8', errors='ignore') if isinstance(value, str) else ''


def _execution(record):
    stdout, stderr, result = [], [], []
    for item in record.get('outputs', [])[:100] if isinstance(record.get('outputs'), list) else []:
        if not isinstance(item, dict):
            continue
        kind = item.get('type', item.get('output_type'))
        if kind == 'stream':
            (stderr if item.get('name') == 'stderr' else stdout).append(_text(item.get('text')))
        elif kind == 'error':
            stderr.append(_text(item.get('ename')) + ': ' + _text(item.get('evalue')))
        elif kind in {'display_data', 'execute_result'} and isinstance(item.get('data'), dict):
            result.append(_text(item['data'].get('text/plain')))
    return {'execution_count': record.get('execution_count') if type(record.get('execution_count')) is int else None,
            'sandbox_id': _text(record.get('sandbox_id')), 'kind': record.get('kind') if isinstance(record.get('kind'), str) and record['kind'] in {'python', 'command'} else 'unknown',
            'source': _text(record.get('source')), 'stdout': _text(''.join(stdout)),
            'stderr': _text('\n'.join(stderr)), 'result': _text('\n'.join(result)),
            'exit_code': record.get('exit_code') if type(record.get('exit_code')) is int else None,
            'ts': _text(record.get('ts'))}


def sandbox_snapshot(log_dir, logs_root):
    run = _run(log_dir, logs_root)
    executions, files, truncated = [], [], False
    try:
        data, truncated = _read(run / 'traces' / 'sandbox_exec.jsonl', run, RECORD_BYTES, tail=True)
        for line in data.splitlines():
            try:
                record = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if isinstance(record, dict):
                executions.append(_execution(record))
    except (OSError, ValueError):
        pass
    root = run / 'workspace' / 'artifacts'
    try:
        _contained(root, run)
        visited = 0
        for current, directories, names in os.walk(root, followlinks=False):
            visited += 1
            if visited > 1000:
                truncated = True
                break
            directories[:] = sorted(name for name in directories if _safe_name(Path(name)) and not (Path(current) / name).is_symlink())
            for name in sorted(names):
                path = Path(current) / name
                relative = path.relative_to(root)
                if not _safe_name(relative):
                    continue
                try:
                    _contained(path, root)
                    info = path.stat()
                    if not stat.S_ISREG(info.st_mode) or info.st_size > DOWNLOAD_BYTES:
                        continue
                except (OSError, ValueError):
                    continue
                files.append({'path': relative.as_posix(), 'size': info.st_size,
                              'preview': path.suffix.lower() in TEXT_EXTENSIONS | {'.png'}})
                if len(files) >= 100:
                    truncated = True
                    break
            if len(files) >= 100:
                break
    except (OSError, ValueError):
        pass
    clipped_text = any(len(item[field].encode('utf-8')) >= TEXT_BYTES
                       for item in executions for field in ('source', 'stdout', 'stderr', 'result'))
    return {'executions': executions[-200:], 'files': files, 'truncated': truncated or clipped_text or len(executions) > 200,
            'text_limit': TEXT_BYTES, 'download_limit': DOWNLOAD_BYTES}


def artifact_bytes(log_dir, logs_root, relative, *, preview=False):
    if not isinstance(relative, str) or '\\' in relative or len(relative) > 1024:
        raise ValueError('Invalid artifact path')
    path = PurePosixPath(relative)
    if path.is_absolute() or '..' in path.parts or not _safe_name(path):
        raise ValueError('Invalid artifact path')
    run = _run(log_dir, logs_root)
    root = _contained(run / 'workspace' / 'artifacts', run)
    file = root.joinpath(*path.parts)
    limit = TEXT_BYTES if preview and file.suffix.lower() in TEXT_EXTENSIONS else DOWNLOAD_BYTES
    data, _ = _read(file, root, limit)
    if not preview:
        return data, 'application/octet-stream'
    if file.suffix.lower() in TEXT_EXTENSIONS:
        return data.decode('utf-8', errors='replace').encode('utf-8'), 'text/plain; charset=utf-8'
    if file.suffix.lower() == '.png' and data[:8] == b'\x89PNG\r\n\x1a\n' and data[12:16] == b'IHDR' and len(data) >= 24:
        width, height = struct.unpack('>II', data[16:24])
        if width and height and width * height <= 16000000:
            return data, 'image/png'
    raise ValueError('This artifact is download-only')
