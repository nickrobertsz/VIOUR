from viour.deadlines import finish, latest_start, classify, summary, best
assert finish(2, 1, 5, 1, 0.5) == 9.5 and finish(2, 1, 5, 1, 0.5, start=4) == 11.5 and finish(2, 1, 5, 1, 0.5, start=-8) == 9.5
assert latest_start(16, 1, 5, 1, 0.5) == 8.5
assert classify(-4, 16, 'current') == {'legal': False, 'stale_frames': 0} and classify(0, 16, 'current') == {'legal': True, 'stale_frames': 0}
assert classify(-4, 16, 'previous') == {'legal': True, 'stale_frames': 1} and classify(-16, 16, 'previous')['stale_frames'] == 1 and classify(-17, 16, 'previous')['stale_frames'] == 2 and classify(3, 16, 'previous')['stale_frames'] == 0
assert classify(-4, 16, 'predicted')['legal'] and classify(-4, 16, 'independent') == {'legal': True, 'stale_frames': 0}
try: classify(0, 16, 'magic'); raise SystemExit('unknown kind must raise ValueError')
except ValueError: pass
rows = [{'offset': o, 'frame_ms': f, 'missed': m} for o, f, m in [(4, 20, True), (4, 22, False), (-8, 15, False), (0, 15, False), (0, 17, False), (0, 13, False), (-16, 10, True)]]
s = summary(rows); assert [x['offset'] for x in s] == [-16, -8, 0, 4] and s[2] == {'offset': 0, 'n': 3, 'median_ms': 15, 'missed': 0.0} and s[3]['missed'] == 0.5 and s[3]['median_ms'] == 21, s
assert best(s)['offset'] == 0 and best(s, 1.0)['offset'] == -16 and best([]) is None
r = classify(-0.5, 16, 'previous'); assert r == {'legal': True, 'stale_frames': 1} and type(r['stale_frames']) is int, ('offsets can be fractions: use math.ceil(-offset / frame_ms)', r)
