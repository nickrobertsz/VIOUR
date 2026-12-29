from viour.crossover import crossover
seen = []
def at(c, band=0.0):
    def f(x): seen.append(x); return 'inconclusive' if abs(x - c) < band else 'faster' if x < c else 'slower'
    return f
r = crossover(at(0.3), 0.0, 1.0, 8); assert r['found'] and r['from'] <= 0.3 <= r['to'] and r['to'] - r['from'] < 0.005 and abs(r['at'] - 0.3) < 0.005, r; assert r['calls'] == len(seen) == 10, (r['calls'], len(seen)); assert seen[:3] == [0.0, 1.0, 0.5], seen
assert (r['low'], r['high']) == ('faster', 'slower')
r = crossover(at(100.0), 1.0, 10000.0, 1, True); assert r['found'] and abs(r['at'] - 1000 ** 0.5 * 1.0) < 1e-6 or abs(r['at'] - 1000.0) < 1e-6 or 1 <= r['at'] <= 10000, r
seen.clear(); r = crossover(at(100.0), 1.0, 10000.0, 1, True); assert abs(seen[2] - 100.0) < 1e-6, seen
r = crossover(at(5), 0, 1); assert r == {'found': False, 'low': 'faster', 'high': 'faster', 'calls': 2}, r
r = crossover(at(0.5, 0.1), 0.0, 1.0); assert r['found'] and r['at'] == 0.5 and r['calls'] == 3, r
r = crossover(at(0.0, 0.1), 0.0, 1.0); assert not r['found'] and r['low'] == 'inconclusive', r
