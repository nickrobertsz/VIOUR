import random
from viour.stats import median, mad, bootstrap_ratio, verdict
assert median([3, 1, 2]) == 2 and median([4, 1, 3, 2]) == 2.5
try: median([]); raise SystemExit('median([]) must raise ValueError')
except ValueError: pass
v = [5, 1, 3]; median(v); assert v == [5, 1, 3], 'the input list must not be changed'
assert abs(mad([1, 2, 3, 4, 100]) - 1.4826) < 1e-9, mad([1, 2, 3, 4, 100])
r = random.Random(7); base = [10 + r.random() for _ in range(15)]; p = [(b, b * (0.8 + 0.02 * r.random())) for b in base]
e, lo, hi = bootstrap_ratio(p); assert 0.8 <= lo <= e <= hi <= 0.82, (e, lo, hi); assert bootstrap_ratio(p) == (e, lo, hi), 'must be repeatable'
assert verdict(p) == 'faster' and verdict([(b, a) for a, b in p]) == 'slower' and verdict(p, 0.3) == 'inconclusive', (verdict(p), verdict(p, 0.3))
assert verdict(p[:2]) == 'inconclusive'; n = [(10, 10 + (-1) ** i * 0.5) for i in range(12)]; assert verdict(n) == 'inconclusive', verdict(n)
# with replacement: three different ratios give an interval from the smallest to the largest, never a single point (found by review, 2026-12-29)
e, lo, hi = bootstrap_ratio([(1, 0.8), (1, 0.9), (1, 1.3)]); assert (e, lo, hi) == (0.9, 0.8, 1.3), ('the samples must be drawn WITH replacement (rng.choices or rng.choice, not rng.sample or shuffle)', e, lo, hi)
assert verdict([(1, 0.8), (1, 0.9), (1, 1.3)]) == 'inconclusive'
q = [(1, 0.7 + 0.05 * i) for i in range(10)]; e, lo, hi = bootstrap_ratio(q); assert lo < e < hi, ('the interval must have a width', e, lo, hi)
import statistics; g = random.Random(1); ra = [b / a for a, b in q]; m = sorted(statistics.median(g.choices(ra, k=len(ra))) for _ in range(1000)); assert abs(lo - m[25]) < 0.06 and abs(hi - m[975]) < 0.06, (lo, hi, m[25], m[975])
# the estimate is the median of the ratios themselves; the median of the bootstrap medians is close but not the same (1.109 here instead of 1.1335)
u = [0.925, 1.342, 0.97, 0.649, 1.208, 1.221, 1.285, 0.713, 0.599, 1.328, 0.944, 1.109, 1.158, 1.262]; e = bootstrap_ratio([(1, x) for x in u])[0]; assert abs(e - 1.1335) < 1e-9, ('the estimate must be median(ratios), not the median of the bootstrap medians', e)
