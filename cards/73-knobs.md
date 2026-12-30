---
target: viour/knobs.py
lang: python
test: tests/cards/test_knobs.py
priority: 1
worker: ps4-fat
---
Reads settings of a Linux system and compares two states. It never writes a file. `root` is the folder that contains `sys` and `proc` (default `'/'`). Use pathlib.
- `chosen(text)`: the active value of a settings file: text.strip(); when it contains a part in square brackets, as in `none [mq-deadline] kyber`, only the text inside the first brackets.
- `choices(text)`: the list of words of such a text without the brackets, `['none', 'mq-deadline', 'kyber']`; an empty list when there are no brackets.
- `read(patterns, root='/')`: `patterns` is a list of paths relative to root, with `*` as in Path.glob, for example `sys/block/*/queue/scheduler`. Result: dict path relative to root as text -> chosen(content), for all files that match, keys sorted by name. Unreadable files (OSError, UnicodeDecodeError) and folders are skipped.
- `differ(a, b)`: for all keys of both states, sorted: dict key -> (a.get(key), b.get(key)), only where the two differ.
- `back(before, now)`: the list of (key, value) that would bring `now` to `before`: for each key in both whose values differ, (key, before[key]), sorted by key. Keys that are missing in one of the two are left out.
