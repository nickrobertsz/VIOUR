---
target: viour/halving.py
lang: python
test: tests/cards/test_halving.py
---
Successive halving with paired comparisons and uncertainty.
`def halve(candidates, measure, budget, rng, keep=0.5, start=1, clear=1.0)`:
- `candidates`: list of hashable names. `measure(name)` returns one time (smaller is better) and costs 1 of the integer `budget`.
- In every round each remaining candidate is measured `start * 2 ** round` times (round counts from 0). The order inside a round: make a list with each remaining candidate repeated that many times, shuffle it with `rng.shuffle`, measure in that order. All samples of a candidate are kept in a list over all rounds.
- Before every round: when the budget that is left is smaller than the number of measurements of the whole round, stop.
- After a round sort the remaining candidates by the median of their samples (`statistics.median`). Keep the best `max(1, ceil(len * keep))`. Then also keep every other candidate that is too close to call: its median is not larger than the best median * (1 + clear * spread), where spread is the larger of the two relative spreads (the best candidate's and this one's), relative spread = (max - min) / median of the candidate's samples, and 0 when it has fewer than 2 samples.
- Stop when one candidate is left, or none (an empty list of candidates ends at once).
Returns a dict: 'ranking' (the remaining candidates, best median first), 'samples' (dict name -> list of all samples, also of those that were dropped), 'dropped' (list of (round, name)), 'used' (number of measurements).
