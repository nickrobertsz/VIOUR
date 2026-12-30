---
target: viour/fit.py
lang: python
test: tests/cards/test_fit.py
worker: ps4-fat
---
Block sizes that fit into the caches of a processor. One function:
`fit(rules, start, numbers, caches)` returns a list of dicts, one for each rule that can be used, in the order of `rules`.
- `rules`: a list of dicts {'name', 'values', 'level', 'share', 'unit', 'times'}. Example: {'name': 'KC', 'values': ['64', '128', '256'], 'level': 'L1', 'share': 0.5, 'unit': 8, 'times': ['NR']}. `values` are texts of whole numbers in any order.
- `start`: dict setting -> text, for example {'KERNEL': 'asm-8x6', 'KC': '256', 'MC': '72'}. Do not change this dict: work on a copy called `now`.
- `numbers`: numbers that follow from a setting that is not a number itself: {'NR': {'KERNEL': {'asm-8x6': 6, 'asm-8x4': 4}}} means: NR is 6 when now['KERNEL'] is 'asm-8x6'.
- `caches`: dict level -> dict with 'kb', for example {'L1': {'kb': 48}}.
For each rule:
1. The value of a name t in rule['times'] is int(now[t]) when t is in `now`. Otherwise it is numbers[t][s][now[s]], where s is the only key of numbers[t].
2. When the level is not in `caches`, or its 'kb' is 0, or a name in 'times' has no value (it is in neither dict, or now[s] is not in the table): skip the rule, it adds nothing to the result and does not change `now`.
3. size = unit * the product of all values of 'times' (only unit when the list is empty): the bytes for each step of 1 of this setting.
4. room = share * kb * 1024. Choose the largest value v (compared as a number) with v * size <= room; when none fits, the smallest value.
5. Set now[rule['name']] to the chosen text, so that later rules use it, and add {'setting': name, 'value': the chosen text, 'bytes': v * size, 'level': level}.
