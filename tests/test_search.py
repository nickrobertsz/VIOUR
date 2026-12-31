"""The search on a simulated machine whose best settings are known. Nothing is compiled, run or stored.
The simulated program has settings that only matter together: block sizes have next to no effect while the kernel is slow, and the best MC depends on KC."""
import math, random, sys, unittest; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour import apps, optimize
A = next(a for a in apps.adapters() if a['id'] == 'blislab-1core'); F = {'threads': 8, 'cores': 4, 'caches': {'L1': {'kb': 48}, 'L2': {'kb': 1280}, 'L3': {'kb': 24576}}, 'main_gpu': None, 'glslang': None}
KERNEL = {'c-8x4': 1900, 'asm-12x4': 100, 'asm-8x6': 110, 'int-8x4': 130}
def ms(d):
    kc, mc = int(d['KC']), int(d['MC']); return KERNEL.get(d['KERNEL'], 300)*(1+.05*abs(math.log2(kc/768))+.05*abs(math.log2(kc*mc/(768*48))))
class Fake:
    def __init__(s, folder, app, facts, seed=1): s.default = apps.default(app, facts); s.src = Path(folder); s.src_hash = 'x'; s.runs = 0; s.r = random.Random(seed); s.count = {}
    def prepare(s): pass
    def measure(s, c):
        s.runs += 1; d = c['dims']
        if d['KERNEL'] == 'asm-4x12': return None, {'verdict': 'REJECTED', 'why': 'wrong output'}
        return ms(d)*s.r.gauss(1, .004), None
    def judge(s, c): return {'verdict': 'ACCEPTED', 'why': ''}
optimize.Harness = Fake
class T(unittest.TestCase):
    def go(s, **k):
        x = optimize.Search('/nowhere', A, F, 60, **k); x.save = lambda: None; x.record = lambda r, b: None; r = x.run(); return x, r, {**x.base['dims'], **dict(tuple(v) for v in r['best'])}
    def test_steps_find_what_single_changes_miss(s):
        for seed in range(4):
            _, r, d = s.go(seed=seed, facts_first=False); s.assertEqual((d['KERNEL'], d['KC'], d['MC']), ('asm-12x4', '768', '48'), r['best_name']); s.assertTrue(r['steps'])
    def test_cache_sizes_are_tried_first(s):
        x, r, _ = s.go(facts_first=True); s.assertIn('KC=768', r['suggested'][0]); s.assertEqual(x.why[(('KC', '768'),)][0], 'cache sizes'); s.assertEqual(s.go(facts_first=False)[1]['suggested'], [])
    def test_simple_search_takes_no_steps(s): _, r, d = s.go(refine=False, facts_first=False); s.assertEqual(r['steps'], []); s.assertEqual(d['KERNEL'], 'asm-12x4')
    def test_wrong_candidates_are_never_kept(s): x, r, _ = s.go(facts_first=False); s.assertTrue(x.tried); s.assertNotIn('4x12', r['best_name'])
    def test_a_suggestion_does_not_reshuffle_the_others(s):
        order = lambda **k: [optimize.name(c) for c in optimize.Search('/nowhere', A, F, 60, seed=117, **k).pool()[1]]; a, b, c = order(facts_first=False), order(facts_first=True), order(facts_first=True, plain=True)
        s.assertLess(len(c), len(a)); s.assertEqual([x for x in a if x in b], b); s.assertEqual([x for x in b if x in c], c); s.assertNotEqual(a, [optimize.name(x) for x in optimize.Search('/nowhere', A, F, 60, seed=217, facts_first=False).pool()[1]])
    def test_a_source_change_gets_a_second_chance(s):
        """Numbers of the real shader: worth nothing on small workgroups, 15 % on wide ones; wide workgroups alone gain 17 %."""
        V = next(a for a in apps.adapters() if a['id'] == 'vulkan-blur')
        class Shader(Fake):
            def measure(s, c): s.runs += 1; wide = int(c['dims']['GX']) >= 32; return (812 if not wide else 565 if c.get('patch') else 675)*s.r.gauss(1, .004), None
        optimize.Harness = Shader
        try:
            for seed in range(4):
                x = optimize.Search('/nowhere', V, F, 60, seed=seed, facts_first=False); x.save = lambda: None; x.record = lambda r, b: None; x.files = {'dory-1': []}; x.cand = lambda ch: {'dims': {**x.base['dims'], **dict(y for y in ch if y[0] != 'PATCH')}, 'patch': any(y[0] == 'PATCH' for y in ch)}
                r = x.run(); s.assertIn('PATCH=dory-1', r['best_name']); s.assertGreaterEqual(int(dict(map(tuple, r['best']))['GX']), 32)
        finally: optimize.Harness = Fake
unittest.main()
