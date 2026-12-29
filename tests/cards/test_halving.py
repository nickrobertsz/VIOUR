import random, statistics
from viour.halving import halve
def make(true, noise, seed=3):
    r = random.Random(seed); calls = []
    def m(n): calls.append(n); return true[n] * (1 + noise * (r.random() - 0.5))
    return m, calls
T = {f'c{i}': 10 + i for i in range(16)}
m, calls = make(T, 0.001); r = halve(list(T), m, 200, random.Random(1))
assert r['ranking'][0] == 'c0', r['ranking']; assert r['used'] == len(calls) <= 200, (r['used'], len(calls))
assert len(r['ranking']) == 1, r['ranking']; assert set(r['samples']) == set(T); assert sum(map(len, r['samples'].values())) == r['used']
assert len(calls[:16]) == len(set(calls[:16])) and calls[:16] != list(T), 'first round: each one once, in random order'
assert {n for k, n in r['dropped'] if k == 0} == {f'c{i}' for i in range(8, 16)}, r['dropped']
m, calls = make({'a': 10.0, 'b': 10.01, 'c': 30.0, 'd': 31.0}, 0.10); r = halve(['a', 'b', 'c', 'd'], m, 60, random.Random(2)); assert set(r['ranking']) == {'a', 'b'}, ('a and b are too close to call', r['ranking'])
m, calls = make(T, 0.001); r = halve(list(T), m, 15, random.Random(1)); assert r['used'] == 0 and not calls and len(r['ranking']) == 16
r = halve(['x'], m, 10, random.Random(1)); assert r['ranking'] == ['x'] and r['used'] == 0
r = halve([], m, 10, random.Random(1)); assert r['ranking'] == []
