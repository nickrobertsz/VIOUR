---
target: viour/placement.py
lang: python
test: tests/cards/test_placement.py
priority: 1
worker: ps4-fat
---
Chooses which chip does a background task, from measurements. Nothing is measured here: the functions work on data only.
`runs` is a list of dicts with the keys 'round', 'main', 'task', 'speed' and optionally 'p99_ms' and 'pace'. 'task' is 'none' (the main work alone) or 'KIND@CHIP', for example 'video@cpu'. A missing 'p99_ms' or 'pace' counts as None.
- `median(v)`: median of a non-empty list, mean of the two middle values for an even length; None when v is empty. v is not changed.
- `effect(runs, main, task)`: compares the runs with this main and this task with the 'none' run of the same main and the SAME round. Rounds without a 'none' run are skipped. Result None when nothing is left, else a dict: 'keeps' = median of speed / speed of the none run; 'low' and 'high' = smallest and largest of these ratios; 'p99' = median of p99_ms / p99_ms of the none run over the rounds where both are not None, None when there are none; 'pace' = median of the paces that are not None, None when there is none; 'rounds' = number of ratios.
- `candidates(runs, main, kind)`: dict chip -> effect, for every task of this kind that has an effect with this main. The kind is the text before '@', the chip the text after it.
- `choose(runs, main, kind, margin=0.03, min_pace=0.9)`: dict {'chip', 'reason', 'ranking'}. A candidate is too slow when its pace is not None and pace < min_pace. The cost of a candidate is (1 - keeps) + max(0, p99 - 1) * 0.1, with the p99 part left out when p99 is None. 'ranking' = list of (chip, cost) of the candidates that are not too slow, cost rounded to 4 digits, sorted by cost, then by chip name. When the ranking is empty: chip None and reason 'no measurement' when there are no candidates at all, else 'too slow'. Otherwise the best cost is the first one: all chips whose rounded cost is <= best cost + margin are equal. When only one chip is in that group: chip = that one, reason 'measured'. When there are several: chip = the first of the order ('small', 'gna', 'big', 'cpu') that is in the group, or the first of the ranking when none of the four is in it; reason 'equal'.
- `table(runs, margin=0.03, min_pace=0.9)`: dict main -> dict kind -> result of choose, for all mains and all kinds in runs (the task 'none' is not a kind).
The inputs are never changed.
