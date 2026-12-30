from viour.surface import plan, quantile, regions, summary
def near(a, b): return abs(a-b) < 1e-9*(1+abs(b))
def test_plan():
    assert plan(1000, 100, .5) == [0, 200, 400, 600, 800] and plan(1050, 100, 1) == [i*100 for i in range(10)] and plan(1000, 100, 0) == [0] and plan(50, 100, 1) == [] and plan(700, 100, .5) == [0, 200, 400] and plan(1000, 100, 9) == [i*100 for i in range(10)]
def test_quantile(): v = [4, 1, 3, 2]; assert near(quantile(v, .5), 2.5) and v == [4, 1, 3, 2] and quantile([], .5) is None and quantile([7], .99) == 7
def test_regions():
    s = [(300, 1, False), (0, 1, True), (100, 60, True), (200, 1, True), (900, 1, False), (400, 1, True)]; c = list(s)
    assert regions(s, 100, 100) == [{'start': 100, 'end': 400, 'errors': 1, 'slow': 1}, {'start': 900, 'end': 1000, 'errors': 1, 'slow': 0}] and s == c, regions(s, 100, 100)
    assert regions(s, 100, 0) == [{'start': 100, 'end': 200, 'errors': 0, 'slow': 1}, {'start': 300, 'end': 400, 'errors': 1, 'slow': 0}, {'start': 900, 'end': 1000, 'errors': 1, 'slow': 0}]
    assert regions([(0, 50, True), (100, 50.0, True)], 100, 0) == [] and regions([(0, 20, True)]*5+[(500, 199, True)], 100, 0) == [] and len(regions([(0, 20, True)]*5+[(500, 201, True)], 100, 0)) == 1 and regions([], 100, 0) == [] and regions([(0, 9, False)], 100, 0) == [{'start': 0, 'end': 100, 'errors': 1, 'slow': 0}]
def test_summary():
    r = summary([(0, 1, True), (1000000, 3, True), (2000000, 9999, False)], 1000000, 0); assert r['blocks'] == 3 and r['errors'] == 1 and near(r['p50'], 2) and near(r['p99'], 2.98) and r['max'] == 3 and near(r['mb_s'], 500) and r['regions'] == [{'start': 2000000, 'end': 3000000, 'errors': 1, 'slow': 0}], r
    assert summary([], 100, 0) == {'blocks': 0, 'errors': 0, 'p50': None, 'p99': None, 'max': None, 'mb_s': None, 'regions': []}
