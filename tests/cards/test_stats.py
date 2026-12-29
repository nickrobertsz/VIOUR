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
