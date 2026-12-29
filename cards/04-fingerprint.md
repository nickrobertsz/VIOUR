---
target: viour/fingerprint.py
lang: python
test: tests/cards/test_fingerprint.py
---
Decides which parts of a saved machine profile are still valid.
A fingerprint is a flat dict of strings, with keys like 'cpu.model', 'gpu.0.uuid', 'gpu.0.driver', 'ram.mb', 'storage.device', 'power.source', 'power.profile', 'os.kernel', 'bench.version', 'display.owner'.
`SECTIONS`: a dict from a section of the profile to the tuple of key prefixes it depends on: 'cpu': ('cpu.', 'ram.', 'power.', 'os.kernel', 'bench.'), 'gpu': ('gpu.', 'power.', 'bench.'), 'if': ('gpu.', 'cpu.', 'power.', 'bench.'), 'dual': ('gpu.', 'cpu.', 'power.', 'display.', 'bench.'), 'memory': ('gpu.', 'ram.', 'bench.'), 'storage': ('storage.', 'os.kernel', 'bench.').
`digest(fp)`: sha256 hex digest of the JSON text of the dict with sorted keys and separators (',', ':').
`changes(old, new)`: sorted list of (key, old value or None, new value or None) for all keys whose value is different or missing on one side.
`stale(old, new)`: dict section -> sorted list of the changed keys that start with one of the prefixes of the section; only sections with at least one such key.
`expired(saved_at, now, days=30)`: True when more than `days` days lie between the two times (seconds).
