from viour.frames import quantile, low_fps, stutters, summary
def near(a, b): return abs(a-b) < 1e-9*(1+abs(b))
def test_quantile():
    v = [4, 1, 3, 2]; assert near(quantile(v, .5), 2.5) and v == [4, 1, 3, 2] and quantile([], .5) is None and near(quantile([10, 20], .25), 12.5) and quantile([5], .99) == 5 and quantile(v, 1) == 4
def test_low():
    assert near(low_fps([10]*99+[50], .01), 20) and near(low_fps([10, 20], .01), 50) and near(low_fps([10]*998+[40, 60], .002), 20) and low_fps([], .01) is None
def test_stutters():
    assert stutters([10]*20+[25]+[10]*5) == [20] and stutters([30, 10, 10]) == [] and stutters([10, 21]) == [1] and stutters([10, 20]) == [] and stutters([]) == [] and stutters([10]*3+[40]*3, window=2) == [3] and stutters([10, 10, 16], factor=1.5) == [2]
def test_summary():
    m = [10.0]*99+[50.0]; s = summary(m); assert s['frames'] == 100 and near(s['fps'], 1000*100/1040) and s['p50'] == 10 and near(s['p99'], 10.4) and near(s['p999'], 46.04) and near(s['low1'], 20) and near(s['low01'], 20) and s['stutters'] == 1 and near(s['jitter'], 40/99), s
    assert set(s) == {'frames', 'fps', 'p50', 'p99', 'p999', 'low1', 'low01', 'stutters', 'jitter'} and m == [10.0]*99+[50.0] and summary([]) == {'frames': 0} and summary([20])['jitter'] == 0.0
