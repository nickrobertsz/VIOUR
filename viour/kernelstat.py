import os
from pathlib import Path


def _read_file(root: str, rel: str) -> str:
    path = Path(root) / rel
    try:
        return path.read_text()
    except (OSError, IsADirectoryError):
        return ''


def vmstat(root='/') -> dict:
    out = {}
    for line in _read_file(root, 'proc/vmstat').splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        try:
            out[parts[0]] = int(parts[1])
        except ValueError:
            continue
    return out


def pressure(root='/') -> dict:
    out = {}
    for name in ('cpu', 'memory', 'io'):
        text = _read_file(root, f'proc/pressure/{name}')
        for line in text.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            key = parts[0]
            if key not in ('some', 'full'):
                continue
            vals = {}
            for part in parts[1:]:
                if '=' in part:
                    k, v = part.split('=', 1)
                    try:
                        vals[k] = int(v)
                    except ValueError:
                        continue
            if 'total' in vals:
                out[f'{name}.{key}'] = vals['total']
    return out


def meminfo(root='/') -> dict:
    out = {}
    for line in _read_file(root, 'proc/meminfo').splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        name = parts[0]
        if ':' in name:
            name = name.split(':')[0]
        val = parts[-1]
        if val.endswith('kB'):
            try:
                out[name] = int(parts[-2])
            except (IndexError, ValueError):
                continue
    return out


def disks(root='/') -> dict:
    out = {}
    text = _read_file(root, 'proc/diskstats')
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 10:
            continue
        name = parts[2]
        if name.startswith(('loop', 'ram', 'zram')):
            continue
        reads = int(parts[3])
        sectors_read = int(parts[5])
        writes = int(parts[7])
        sectors_written = int(parts[9])
        out[name] = {
            'reads': reads,
            'read_bytes': sectors_read * 512,
            'writes': writes,
            'write_bytes': sectors_written * 512,
        }
    return out


def context(root='/') -> dict:
    text = _read_file(root, 'proc/stat')
    out = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        if parts[0] == 'ctxt' and len(parts) >= 2:
            out['switches'] = int(parts[1])
        elif parts[0] == 'processes' and len(parts) >= 2:
            out['forks'] = int(parts[1])
    return out


def change(before: dict, after: dict) -> dict:
    out = {}
    for key in before:
        if key in after:
            if isinstance(before[key], dict) and isinstance(after[key], dict):
                inner = change(before[key], after[key])
                if inner:
                    out[key] = inner
            else:
                out[key] = after[key] - before[key]
    return out
