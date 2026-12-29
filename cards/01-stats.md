---
priority: 0
target: viour/stats.py
lang: python
test: tests/cards/test_stats.py
---
Robust statistics for measurements.
- `median(v)`: median of a list of numbers; the mean of the two middle values when the count is even. Raises ValueError for an empty list.
- `mad(v)`: median of the absolute distances from the median, multiplied by 1.4826.
- `bootstrap_ratio(pairs, rounds=1000, seed=1)`: pairs is a list of (base, candidate) times. For every pair the ratio is candidate / base. Returns a tuple (estimate, low, high): the estimate is the median of the ratios; low and high are the 2.5 % and 97.5 % points of the medians of `rounds` random samples with replacement (each as long as the list of ratios), made with `random.Random(seed)`. For the points sort the medians m and take m[int(0.025 * rounds)] and m[min(rounds - 1, int(0.975 * rounds))].
- `verdict(pairs, min_gain=0.0)`: 'faster' when high < 1 - min_gain, 'slower' when low > 1 + min_gain, otherwise 'inconclusive'. With fewer than 3 pairs always 'inconclusive'. Uses bootstrap_ratio with its default rounds and seed.
