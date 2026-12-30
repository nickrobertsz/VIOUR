---
target: viour/neighbours.py
lang: python
test: tests/cards/test_neighbours.py
worker: ps4-fat
---
The next settings to try around the best ones so far. One function:
`moves(space, best, ordered, seen)` returns a list of dicts. Each dict holds only the settings that change, for example {'KC': '512'} or {'KC': '512', 'MC': '48'}.
- `space`: dict setting -> list of allowed values (texts). For the settings in `ordered` the list is sorted from small to large.
- `best`: dict setting -> the present value. Do not change it.
- `ordered`: list of the settings that have an order. All other settings stay as they are.
- `seen`: a set of keys that were tried before. The key of a full setting d is `tuple(sorted(d.items()))`, where d is `best` with the change applied: `{**best, **change}`.
Steps: `up` means the next value in the list of that setting, `down` the one before. There is no step beyond the ends of the list. A setting whose present value is not in its list has no steps.
The order of the result:
1. For each setting in `ordered`, in this order: first up, then down.
2. For each pair (a, b) with a before b in `ordered`: first a up together with b down, then a down together with b up. A pair move needs both steps.
Leave out every change whose key is in `seen`. Do not change `seen`.
