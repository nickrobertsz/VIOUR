import hashlib
import json
from datetime import datetime


SECTIONS = {
    'cpu': ('cpu.', 'ram.', 'power.', 'os.kernel', 'bench.'),
    'gpu': ('gpu.', 'power.', 'bench.'),
    'if': ('gpu.', 'cpu.', 'power.', 'bench.'),
    'dual': ('gpu.', 'cpu.', 'power.', 'display.', 'bench.'),
    'memory': ('gpu.', 'ram.', 'bench.'),
    'storage': ('storage.', 'os.kernel', 'bench.'),
}


def digest(fp):
    return hashlib.sha256(json.dumps(fp, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def changes(old, new):
    keys = set(old) | set(new)
    return sorted(
        ((k, old.get(k), new.get(k)) for k in keys if old.get(k) != new.get(k)),
        key=lambda t: t[0],
    )


def stale(old, new):
    out = {}
    for section, prefixes in SECTIONS.items():
        changed = [
            k for k, old_v, new_v in changes(old, new)
            if any(k.startswith(p) for p in prefixes)
        ]
        if changed:
            out[section] = sorted(changed)
    return out


def expired(saved_at, now, days=30):
    return (now - saved_at) > days * 86400
