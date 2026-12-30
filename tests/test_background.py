"""python3 -B tests/test_background.py"""
import json, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from viour import background as b
RUNS = json.loads((ROOT/'experiments/engines/results/secondary.json').read_text())['runs']
I, N, A, G = ({'vendor': v, 'driver': d} for v, d in (('0x8086', 'i915'), ('0x10de', 'nvidia'), ('0x1002', 'amdgpu'), ('0x8086', 'gna')))
assert b.pick(RUNS, 'scene')['chip'] == 'small' and b.pick(RUNS, 'video')['chip'] == 'small', 'a second 3D program does not belong beside the game'
assert 'cpu' in dict(b.pick(RUNS, 'video')['ranking']) and dict(b.pick(RUNS, 'video')['ranking'])['cpu'] > .2, 'the worst case counts'
assert b.pick([], 'scene') == {'chip': None, 'reason': 'no measurement', 'ranking': []}
apu = [r for r in RUNS if '@big' not in r['task'] and r['main'] != 'cuda' and not r['task'].startswith('net')]; assert b.pick(apu, 'scene')['chip'] == 'small' and 'graphics card' not in b.report(apu)
slow = [{**r, 'pace': .5} if r['task'] == 'scene@small' and r['main'] == 'cpu' else r for r in RUNS]; assert b.pick(slow, 'scene')['chip'] == 'big', 'too slow beside one kind of main work is too slow'
assert b.environment('big', [I, N, G])['__NV_PRIME_RENDER_OFFLOAD'] == '1' and b.environment('small', [I, N])['__GLX_VENDOR_LIBRARY_NAME'] == 'mesa'
assert b.environment('big', [A, A]) == {'DRI_PRIME': '1'} and b.environment('big', [A]) == {} and b.environment('small', [A]) == {'DRI_PRIME': None} and b.environment('cpu', [I, N]) == {}
with tempfile.TemporaryDirectory() as d:
    f = Path(d)/'x.json'; assert b.load(f)[0] is None; f.write_text(json.dumps({'machine': {'cpu': 'other'}, 'runs': RUNS})); assert 'other hardware' in b.load(f)[1]
    f.write_text(json.dumps({'machine': b.machine(), 'runs': RUNS})); assert b.load(f) == (RUNS, None); f.write_text('{'); assert b.load(f)[0] is None
print('background: ok')
