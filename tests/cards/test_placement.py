import copy
from viour.placement import median, effect, candidates, choose, table
def near(a, b): return abs(a-b) < 1e-9
def R(r, m, t, s, p=None, q=None): return {'round': r, 'main': m, 'task': t, 'speed': s, 'p99_ms': p, 'pace': q}
RUNS = [R(0, 'game', 'none', 100, 5), R(1, 'game', 'none', 200, 10), R(2, 'game', 'none', 50, 4), R(0, 'game', 'scene@big', 80, 10, 1.0), R(1, 'game', 'scene@big', 180, 20, .99), R(2, 'game', 'scene@big', 35, 8, 1.0),
        R(0, 'game', 'scene@small', 98, 5, 1.0), R(1, 'game', 'scene@small', 200, 10, 1.0), R(2, 'game', 'scene@small', 49, 4, .6), R(7, 'game', 'scene@small', 1, 99, .1),
        {'round': 0, 'main': 'cpu', 'task': 'none', 'speed': 10}, {'round': 0, 'main': 'cpu', 'task': 'video@cpu', 'speed': 7}, {'round': 0, 'main': 'cpu', 'task': 'video@big', 'speed': 10}, {'round': 0, 'main': 'cpu', 'task': 'video@small', 'speed': 9.9}, {'round': 0, 'main': 'cpu', 'task': 'net@gna', 'speed': 10, 'pace': .5}]
def test_median(): v = [3, 1, 2]; assert median(v) == 2 and v == [3, 1, 2] and median([1, 4]) == 2.5 and median([]) is None
def test_effect():
    e = effect(RUNS, 'game', 'scene@big'); assert near(e['keeps'], .8) and near(e['low'], .7) and near(e['high'], .9) and near(e['p99'], 2) and near(e['pace'], 1.0) and e['rounds'] == 3, e
    e = effect(RUNS, 'game', 'scene@small'); assert near(e['keeps'], .98) and e['rounds'] == 3 and near(e['pace'], 1.0), ('a round without a none run must be skipped, its pace too', e)
    e = effect(RUNS, 'cpu', 'video@cpu'); assert near(e['keeps'], .7) and e['p99'] is None and e['pace'] is None, e
    assert effect(RUNS, 'cpu', 'scene@big') is None and effect([], 'game', 'x@y') is None
def test_candidates(): assert set(candidates(RUNS, 'game', 'scene')) == {'big', 'small'} and set(candidates(RUNS, 'cpu', 'video')) == {'cpu', 'big', 'small'} and candidates(RUNS, 'game', 'video') == {}
def test_choose():
    c = choose(RUNS, 'game', 'scene'); assert c['chip'] == 'small' and c['reason'] == 'measured' and [tuple(x) for x in c['ranking']] == [('small', .02), ('big', .3)], c
    c = choose(RUNS, 'cpu', 'video'); assert c['chip'] == 'small' and c['reason'] == 'equal' and [x[0] for x in c['ranking']] == ['big', 'small', 'cpu'], c
    c = choose(RUNS, 'cpu', 'video', margin=.001); assert c['chip'] == 'big' and c['reason'] == 'measured', c
    assert choose(RUNS, 'cpu', 'net') == {'chip': None, 'reason': 'too slow', 'ranking': []} and choose(RUNS, 'cpu', 'net', min_pace=.4)['chip'] == 'gna' and choose(RUNS, 'game', 'net') == {'chip': None, 'reason': 'no measurement', 'ranking': []}
    x = [R(0, 'm', 'none', 10), R(0, 'm', 'k@npu', 10), R(0, 'm', 'k@dsp', 10)]; c = choose(x, 'm', 'k'); assert c['chip'] == 'dsp' and c['reason'] == 'equal', c
def test_table():
    b = copy.deepcopy(RUNS); t = table(RUNS); assert set(t) == {'game', 'cpu'} and set(t['game']) >= {'scene'} and t['cpu']['video']['chip'] == 'small' and t['cpu']['net']['chip'] is None and 'none' not in t['cpu'] and RUNS == b
    assert table([]) == {}
