"""The hardware characterisation: a list of phases that share a fixed amount of time.
Every phase first makes one coarse pass, so that a short run still answers every question, and spends the rest of its share on repeating what is close. The order of paired runs is random. A chip that changes its clock spoils a comparison: every graphics sample carries the speed of its devices before and after it, unsteady samples are repeated, and pairs taken at different speeds are thrown away. Now and then a driver also runs one single shader much slower for a while, at a steady clock; so every comparison is spread over separately started processes, and a value counts only when two of them agree. Finished phases are saved at once: an interrupted run goes on where it stopped."""
import hashlib, json, random, statistics, time
from pathlib import Path
from . import __version__, discover, events, machine, paths, sandbox
from .bench import Bench
from .crossover import crossover
from .deadlines import best as best_offset, classify as classify_offset, summary as offset_summary
from .fingerprint import digest, stale
from .halving import halve
from .pairs import block_interval, decide_blocks, groups, look
from .stats import mad, median
MODES = {'quick': 300, 'standard': 600, 'extended': 900}
EFFORT = {'quick': 1, 'standard': 2, 'extended': 3}       # more time buys finer steps, more repetitions and more pairs before a decision, not other questions
P = [0.0, 0.01, 0.05, 0.10, 0.25, 0.50, 0.90, 1.0]
REAL = ['branch', 'select', 'mask', 'cpu_classify', 'gpu_classify', 'compact', 'persistent', 'wave', 'both']
class Cancelled(RuntimeError): pass
def moved(a, b, by=.05): return any(abs(a[k]/b[k]-1) > by for k in a if k in b)
class Ctx:
    def __init__(s, bench, hw, total, seed=1, on=None, scratch=None):
        s.b = bench; s.hw = hw; s.total = total; s.t0 = time.monotonic(); s.r = random.Random(seed); s.seed = seed; s.on = on or (lambda *a: None); s.n = 0; s.cancel = False; s.main = discover.main_gpu(hw); s.scratch = Path(scratch or paths.STATE); s.unsupported = {}; s.errors = []; s.end = s.t0+total; s.clock = {}; s.shaky = False; s.unsteady = s.thrown = 0; s.unstable = []; s.effort = 1
    def left(s): return s.end-time.monotonic()
    def ask(s, op, **k):
        while sandbox.PAUSE.exists() and not s.cancel: time.sleep(.3)
        if s.cancel or sandbox.STOP.exists(): raise Cancelled()
        for i in range(4):
            a = s.b.ask(op, **({'steady': True, **k} if 'device' in k else k)); s.n += 1; ck = a.get('clock') or {}; s.clock = {d: (v[0]+v[1])/2 for d, v in ck.items()}
            s.shaky = any(abs(v[1]/v[0]-1) > .05 for v in ck.values())      # still so after the last try: the sample does not count in a comparison
            if not s.shaky: break
            s.unsteady += 1
        if not a.get('ok'):
            if 'unsupported' in a: s.unsupported[op+':'+str(k.get('kind') or k.get('strategy') or '')] = a['unsupported']
            else: s.errors.append({'op': op, 'request': k, 'error': a.get('error')})
        elif a.get('correct') is False: s.errors.append({'op': op, 'request': k, 'error': 'WRONG RESULT'}); a = {**a, 'ok': False, 'error': 'wrong result'}
        return a
    def fresh(s):
        if isinstance(s.b, Bench): s.b.close()       # the next request starts a new process
    def ms(s, op, key='ms', **k): a = s.ask(op, **k); return a[key] if a.get('ok') else None
def spread(v): return {'median': median(v), 'mad': mad(v), 'n': len(v), 'min': min(v), 'max': max(v)} if v else None
SMALL = .01       # differences below 1 % are not called a difference: that is what the same program shows against itself here
def paired(c, base, cand, until, least=6, most=15):
    """Two pairs from each process, in random order until the answer is clear at a fixed look, or the time is over. Returns verdict, ratio with interval, and samples."""
    least = max(least, (6, 10, 15)[c.effort-1]); most = max(most, least, 21 if c.effort > 1 else 0); pairs = []; bad = 0; raw = []; since = 0
    while len(pairs) < most and (len(pairs) < least or time.monotonic() < until):
        if pairs and len(pairs) % 2 == 0 and since != len(pairs) and 'device' in base: c.fresh(); since = len(pairs)
        o = [base, cand]; f = c.r.random() < .5; o = o[::-1] if f else o; v = []; ck = []; sh = False
        for q in o: v.append(c.ms(**q)); ck.append(c.clock); sh = sh or c.shaky
        if None in v: return {'verdict': 'unsupported', 'n': len(pairs)}
        raw.append(v[0]/v[1] if f else v[1]/v[0])
        if sh or moved(*ck):
            bad += 1; c.thrown += 1
            if bad > 2*most: return {'verdict': 'inconclusive', 'n': len(pairs), 'why': 'the clock of the device does not stand still', 'thrown': bad, 'raw_ratio': round(statistics.median(raw), 3)}
            continue
        pairs.append(tuple(v[::-1] if f else v))
        if len(pairs) >= least and look(len(pairs)) and decide_blocks(pairs, SMALL) != 'inconclusive': break
    e, lo, hi = block_interval(groups(pairs)); return {'verdict': decide_blocks(pairs, SMALL), 'ratio': round(e, 4), 'low': round(lo, 4), 'high': round(hi, 4), 'n': len(pairs), 'thrown': bad, 'base_ms': round(median([p[0] for p in pairs]), 4), 'cand_ms': round(median([p[1] for p in pairs]), 4)}
def sampled(c, reqs, until, rounds=9, least=2):
    """Interleaved samples of several requests (dict name -> request)."""
    rounds *= c.effort; out = {k: [] for k in reqs}; bad = set(); usual = None; i = 0; extra = rounds
    def same(ck): return not ck or not usual or not moved(ck, usual)
    while i < rounds+extra:
        if min((sum(same(ck) for _, ck in v) for k, v in out.items() if k not in bad), default=rounds) >= (least if time.monotonic() > until else rounds): break
        for k in c.r.sample(list(reqs), len(reqs)):
            if k in bad: continue
            v = c.ms(**reqs[k])
            if v is None: bad.add(k)
            elif c.shaky: c.thrown += 1
            else: out[k].append((v, c.clock))
        i += 1; seen = [ck for v in out.values() for _, ck in v if ck]; usual = {d: statistics.median([ck[d] for ck in seen if d in ck]) for d in {d for ck in seen for d in ck}}      # the usual speed of each device in this series
        if i >= least and time.monotonic() > until+20: break
    c.thrown += sum(not same(ck) for v in out.values() for _, ck in v); r = {k: [x for x, ck in v if same(ck)] for k, v in out.items() if k not in bad}; return {k: v for k, v in r.items() if v}
def close(a, b): return max(a, b) <= 1.1*min(a, b)
def merge(c, blocks, what=''):
    """Samples of the same requests from separately started processes. A value counts only where two processes agree within 10 %; without that it is reported as unstable and takes part in nothing."""
    out = {}
    for k in {k for b in blocks for k in b}:
        v = sorted((b[k] for b in blocks if b.get(k)), key=median); m = [median(x) for x in v]; i = next((i for i in range(len(v)-1) if close(m[i], m[i+1])), None)       # a disturbance only ever adds time: the fastest pair that agrees
        if i is not None: out[k] = v[i]+v[i+1]
        if i is None or not close(m[0], m[-1]): c.unstable.append({'what': f'{what} {k}'.strip(), 'ms': [round(x, 4) for x in m], 'settled': i is not None})
    return out
def open_(blocks, keys):
    """What two processes have not confirmed yet."""
    out = []
    for k in keys: m = sorted(median(b[k]) for b in blocks if b.get(k)); any(close(x, y) for x, y in zip(m, m[1:])) or out.append(k)
    return out
def replicated(c, reqs, until, rounds=6, least=2, what=''):
    """sampled() in two processes, and up to three more for what they do not agree on."""
    bl = []; t = time.monotonic(); todo = dict(reqs)
    for i in range(5):
        if not todo: break
        c.fresh(); bl.append(sampled(c, todo, t+(until-t)*(i+1)/2, rounds//2+1, least))
        if i: todo = {k: reqs[k] for k in open_(bl, [k for k in reqs if any(k in b for b in bl)])}
    return merge(c, bl, what)
# ---- phases: f(c, until) -> dict
def cpu(c, until):
    h = c.hw['cpu']; T = h['threads']; C = h['cores']; o = {'threads': T, 'cores': C}; ask = lambda kind, **k: c.ask('cpu', kind=kind, min_ms=25, **k)
    o['int_gops'] = ask('int', threads=1).get('gops'); o['float_gops'] = ask('float', threads=1).get('gops'); lv = ask('simd_levels').get('levels', ['scalar']); g = {l: [ask('simd', level=l).get('gflops') for _ in range(3)] for l in lv}; o['simd_gflops'] = {l: round(max(filter(None, v)), 2) for l, v in g.items() if any(v)}; o['best_simd'] = max(o['simd_gflops'], key=o['simd_gflops'].get)
    o['branch_ns'] = {f'{p:g}': {'random': round(ask('branch', p=p).get('ns', 0), 3), 'sorted': round(ask('branch', p=p, sorted=True).get('ns', 0), 3), 'branchless': round(ask('branch', p=p, branchless=True).get('ns', 0), 3)} for p in (0.01, 0.1, 0.5)}
    b = lambda p: (lambda r: 'inconclusive' if None in r else 'faster' if r[1] < .97*r[0] else 'slower' if r[1] > 1.03*r[0] else 'inconclusive')([ask('branch', p=p).get('ns'), ask('branch', p=p, branchless=True).get('ns')]); o['branchless_crossover'] = crossover(b, 0.001, 0.5, 5, True)
    kb = [16, 32, 64, 256, 512, 1024, 4096, 8192, 16384, 32768, 65536, 131072]; o['latency_ns'] = {str(k): round(ask('chase', kb=k).get('ns', 0), 2) for k in kb}
    ts = sorted({1, 2, max(1, C//2), C, T}); o['bandwidth'] = {str(t): {k: round(v, 1) for k, v in ask('bandwidth', threads=t, mb=192).items() if k.endswith('gb_s')} for t in ts}
    o['scaling'] = {str(t): round(ask('int', threads=t).get('gops', 0), 2) for t in ts}; one = o['scaling']['1'] or 1; o['smt_gain'] = round(o['scaling'][str(T)]/o['scaling'][str(C)], 3) if T > C and o['scaling'].get(str(C)) else None; o['parallel_efficiency'] = round(o['scaling'][str(C)]/one/C, 3)
    o['sync_ns'] = {w: round(ask('sync', what=w, threads=C, each=20000).get('ns', 0), 1) for w in ('atomic', 'mutex', 'neighbours', 'padded')}; o['sync_ns']['pingpong'] = round(ask('sync', what='pingpong', rounds=10000).get('ns', 0), 1); o['thread_start_us'] = round(ask('sync', what='start', threads=C).get('us', 0), 1)
    S = [('static', 0), ('interleaved', 0), ('dynamic', 1), ('dynamic', 16), ('dynamic', 128), ('guided', 4), ('sorted_dynamic', 16)]; o['scheduling'] = {}
    for name, cl in (('mixed', 1), ('clustered', 512)):
        q = {f'{s}/{k}': dict(op='cpu', kind='sched', strategy=s, chunk=max(1, k), threads=T, cluster=cl, n=20000, min_ms=10) for s, k in S}; v = sampled(c, q, until, 7); m = {k: round(median(x), 3) for k, x in v.items()}; o['scheduling'][name] = {'ms': m, 'best': min(m, key=m.get) if m else None, 'static_over_best': round(m['static/0']/min(m.values()), 2) if 'static/0' in m else None}
    if c.main: h = ask('handoff', device=c.main['uuid']); o['gpu_handoff_ms'] = {k: round(h[k], 4) for k in ('ms', 'best_ms', 'p95_ms')} if h.get('ok') else None
    return o
def gpu(c, until):
    o = {}
    for g in discover.real_gpus(c.hw) or ([c.main] if c.main else []):
        d = g['uuid']; r = {'name': g['name']}; it = 256; n = 1 << 20
        c.ask('rate', device=d, kind='i32', n=n, iters=it)
        while True:       # as much work as gives a stable time on this device
            a = c.ask('rate', device=d, kind='i32', n=n, iters=it)
            if not a.get('ok') or a['ms'] > 8 or it >= 1 << 16: break
            it *= 2
        for k in ('f32', 'i32', 'f16'): v = [a['gops'] for a in (c.ask('rate', device=d, kind=k, n=n, iters=it) for _ in range(3)) if a.get('ok')]; r[k+'_gops'] = round(max(v), 1) if v else None
        for k in ('seq', 'rand'): v = [a['gb_s'] for a in (c.ask('rate', device=d, kind=k, n=1 << 22, iters=16) for _ in range(3)) if a.get('ok')]; r[k+'_gb_s'] = round(max(v), 1) if v else None
        r['workgroup'] = {str(l): c.ms('rate', device=d, kind='i32', n=n, iters=it, local=l) for l in (16, 32, 64, 128, 256) if l <= g['max_local']}; r['workgroup'] = {k: round(v, 3) for k, v in r['workgroup'].items() if v}; r['best_workgroup'] = int(min(r['workgroup'], key=r['workgroup'].get)) if r['workgroup'] else None
        r['transfer'] = {k: {str(b >> 10): round(a['gb_s'], 2) for b in (1 << 16, 1 << 20, 1 << 23, 1 << 26) if (a := c.ask('rate', device=d, kind=k, bytes=b)).get('ok')} for k in ('upload', 'download')}; r['copy_gb_s'] = round(c.ask('rate', device=d, kind='devcopy', bytes=1 << 27).get('gb_s', 0), 1)
        r['scaling'] = {str(1 << e): round(a['gops'], 1) for e in (10, 13, 16, 19, 21) if (a := c.ask('rate', device=d, kind='i32', n=1 << e, iters=it)).get('ok')}
        x = c.ask('rays', device=d); r['rays'] = {k: round(x[k], 2) for k in ('mrays_s', 'build_ms')} if x.get('ok') else {'unsupported': x.get('unsupported') or x.get('error')}; x = c.ask('tensor', device=d); r['tensor'] = {'gflops': round(x['gflops'], 1), 'shape': x['shape']} if x.get('ok') else {'unsupported': x.get('unsupported') or x.get('error')}; o[d] = r
    x = c.ask('cuda', mode='alone'); o['cuda'] = {'gops': round(x['gops'], 1), 'device': x['device']} if x.get('ok') else {'unsupported': x.get('unsupported') or x.get('error')}; return o
def _if_base(c):
    """Size of the IF tasks so that the ordinary branch takes some milliseconds here."""
    n = 1 << 17
    for _ in range(6):
        t = c.ms('if', device=c.main['uuid'], n=n, p=.1, cheap=16, costly=1024, strategy='branch')
        if t is None or t > 3 or n >= 1 << 21: break
        n *= 2
    return dict(op='if', device=c.main['uuid'], n=n, cheap=16, costly=1024, seed=c.seed)
def branches(c, until):
    if not c.main: return {'unsupported': 'no graphics device'}
    b = _if_base(c); o = {'tasks': b['n'], 'device': c.main['uuid'], 'lanes': {}}; t0 = time.monotonic(); share = until-t0
    ls = {str(l): dict(b, p=.1, strategy='persistent', lanes=l) for l in (1024, 4096, 16384, 65536) if l <= b['n']}; v = sampled(c, ls, t0+share*.1, 5); o['lanes'] = {k: round(median(x), 3) for k, x in v.items()}; lanes = int(min(o['lanes'], key=o['lanes'].get)) if o['lanes'] else 16384; b['lanes'] = lanes; o['best_lanes'] = lanes
    # experiment 1: known branches, over probability and clustering
    grid = []; ps = P if c.effort == 1 else sorted(P+[.02, .15, .35, .75]+([.005, .035, .07, .2, .42, .6] if c.effort > 2 else [])); cells = [(p, k) for k in ((1, 64) if c.effort == 1 else (1, 8, 64, 512)) for p in ps]; req = {(p, k): {s: dict(b, p=p, cluster=k, strategy=s) for s in REAL+['sorted']} for p, k in cells}; bl = {x: [] for x in cells}
    for r in range(5):
        c.fresh(); order = c.r.sample(cells, len(cells))
        for j, x in enumerate(order):
            q = req[x] if r < 2 else {s: req[x][s] for s in open_(bl[x], [s for s in req[x] if any(s in b for b in bl[x])])}
            if q: bl[x].append(sampled(c, q, t0+share*(.08+.24*(min(r, 1)+(j+1)/len(cells))), 4, 2))
    for j, (p, k) in enumerate(cells):
        v = merge(c, bl[p, k], f'IF {p:g}/{k}'); m = {s: round(median(x), 4) for s, x in v.items()}
        if not m: continue
        real = {s: x for s, x in m.items() if s != 'sorted'}
        if not real: continue
        w = min(real, key=real.get); grid.append({'p': p, 'cluster': k, 'ms': m, 'best': w, 'gain_over_branch': round(m['branch']/real[w], 3) if 'branch' in m else None, 'free_sort_gain': round(m['branch']/m['sorted'], 3) if 'branch' in m and 'sorted' in m else None, 'samples': {s: [round(y, 4) for y in x] for s, x in v.items()}})
    o['known'] = grid
    # where does each strategy overtake the ordinary branch? (random order)
    def against(s):
        def f(p): r = paired(c, dict(b, p=p, strategy='branch'), dict(b, p=p, strategy=s), 0, 6, 6); return r['verdict'] if r['verdict'] in ('faster', 'slower') else 'inconclusive'
        return f
    o['crossover'] = {s: crossover(against(s), 0.002, 0.5, 3+c.effort, True) for s in ('gpu_classify', 'persistent', 'both') if time.monotonic() < t0+share*.7}
    # experiment 2: unknown durations with a long tail; the ideal order knows them all
    q = {s: dict(b, duration='tail', costly=2048, strategy=s) for s in ('branch', 'persistent', 'wave', 'gpu_classify', 'both', 'ideal')}; v = replicated(c, q, t0+share*.78, 8, 3, 'long tail'); m = {s: round(median(x), 4) for s, x in v.items()}; o['unknown'] = {'ms': m, 'ideal_gain': round(m['branch']/m['ideal'], 3) if 'ideal' in m and 'branch' in m else None}
    # experiment 3: dependencies
    o['dependencies'] = []
    for L in ((8, 64, 512) if c.effort == 1 else (8, 32, 128, 512, 2048)):
        q = {s: dict(b, p=.1, chain=L, strategy=s) for s in ('chain_level', 'chain_follow')}; v = replicated(c, q, t0+share*.85, 4, 2, f'chain {L}'); m = {s: round(median(x), 4) for s, x in v.items()}; o['dependencies'].append({'chain': L, 'chains': b['n']//L, 'ms': m, 'follow_gain': round(m['chain_level']/m['chain_follow'], 3) if len(m) == 2 else None})
    o['both'] = both(c, b, until); return o
def both(c, b, until):
    """Experiment 4. BOTH wins only when it beats the better single strategy by more than the uncertainty."""
    out = []; W = {'known 10%': dict(p=.1), 'known 50%': dict(p=.5), 'known 10%, reads memory': dict(p=.1, mem_kb=8192, costly=256), 'guessed 80% right': dict(p=.1, accuracy=.8), 'long tail': dict(duration='tail', costly=2048)}; share = (until-time.monotonic())/len(W); t = time.monotonic()
    for i, (name, w) in enumerate(W.items()):
        end = t+share*(i+1); q = {s: dict(b, **w, strategy=s) for s in ('branch', 'gpu_classify', 'cpu_classify', 'compact', 'persistent', 'wave', 'both')}; v = replicated(c, q, t+share*(i+.5), 4, 2, 'both: '+name); m = {s: median(x) for s, x in v.items()}
        if not {'both', 'branch', 'persistent', 'gpu_classify'} <= set(m): out.append({'workload': name, 'unstable': sorted(set(q)-set(m))}); continue
        cl = min((s for s in ('gpu_classify', 'cpu_classify', 'compact') if s in m), key=m.get); re = min((s for s in ('persistent', 'wave') if s in m), key=m.get); one = min((cl, re), key=m.get); r = paired(c, q[one], q['both'], end, 6, 21); out.append({'workload': name, 'neither_ms': round(m['branch'], 4), 'classification': [cl, round(m[cl], 4)], 'replenishment': [re, round(m[re], 4)], 'both_ms': round(m['both'], 4), 'best_single': one, 'both_against_best_single': r, 'both_wins': r['verdict'] == 'faster'})
    return out
def concurrency(c, until):
    if not c.main: return {'unsupported': 'no graphics device'}
    d = c.main['uuid']; W = {'arithmetic': dict(kind='i32', n=1 << 18, iters=2048), 'memory': dict(kind='rand', n=1 << 20, iters=16), 'shadow + arithmetic': dict(kind='i32', n=1 << 18, iters=2048, **{'pass': 'shadow'})}; o = []; t = time.monotonic(); share = (until-t)/(len(W)+1)
    for i, (name, w) in enumerate(W.items()):
        w = dict(w, grid=600, load=64) if i < 2 else dict(w, grid=1200, shadow=4096); g = c.ask('concurrency', device=d, mode='G', **w)
        if not g.get('ok'): o.append({'workload': name, 'unsupported': g.get('unsupported') or g.get('error')}); continue
        for _ in range(5):       # compute about as long as graphics: otherwise nothing can overlap
            x = c.ms('concurrency', device=d, mode='C', **w)
            if not x or .5 < x/g['ms'] < 2: break
            w['iters'] = max(1, int(w['iters']*max(.1, min(10, g['ms']/x)))); g = c.ask('concurrency', device=d, mode='G', **w)
        q = {m: dict(op='concurrency', device=d, mode=m, **w) for m in 'GCST'}; v = sampled(c, {k: q[k] for k in 'GC'}, 0, 3); r = paired(c, q['S'], q['T'], t+share*(i+1)); a, z = c.ask(**{**q['S']}), c.ask(**{**q['T']}); same = a.get('image') == z.get('image') and a.get('result') == z.get('result'); o.append({'workload': name, 'G_ms': round(median(v['G']), 3), 'C_ms': round(median(v['C']), 3), 'S_ms': r.get('base_ms'), 'T_ms': r.get('cand_ms'), 'overlap_ms': round(z.get('overlap_ms', 0), 3), 'same_results': same, 'concurrent': r, 'saves_time': r['verdict'] == 'faster' and same})
    k = dict(op='cuda', device=d, frames=6, load=64); a = c.ask(mode='graphics', **k)
    if a.get('ok'):
        n = 1024
        for _ in range(5):
            x = c.ms('cuda', mode='alone', iters=n)
            if not x or .5 < x/a['ms'] < 2: break
            n = max(16, int(n*max(.1, min(10, a['ms']/x))))
        r = paired(c, dict(k, mode='sequential', iters=n), dict(k, mode='together', iters=n), until); o.append({'workload': 'CUDA beside Vulkan graphics', 'S_ms': r.get('base_ms'), 'T_ms': r.get('cand_ms'), 'concurrent': r, 'saves_time': r['verdict'] == 'faster', 'note': 'two drivers\' schedulers; clock of the processor'})
    else: o.append({'workload': 'CUDA beside Vulkan graphics', 'unsupported': a.get('unsupported') or a.get('error')})
    return {'device': d, 'tests': o}
def pairs_of(hw):
    g = discover.real_gpus(hw); m = discover.main_gpu(hw); return [(m['uuid'], x['uuid']) for x in g if x['uuid'] != m['uuid']] if m else []
def dual(c, until, deep=False):
    """Every other graphics chip as a helper of the main one."""
    ps = pairs_of(c.hw)
    if not ps: return {'unsupported': 'only one graphics chip in this machine'}
    out = []; t0 = time.monotonic(); each = (until-t0)/len(ps)
    for i, (a, b) in enumerate(ps):
        end = t0+each*(i+1); r = {'main': a, 'helper': b, 'work': [], 'timing': []}; it = 512; n = 1 << 20
        for _ in range(8):
            c.ask('dual', device=a, helper=b, n=n, iters=it, share=0); x = c.ask('dual', device=a, helper=b, n=n, iters=it, share=0)
            if not x.get('ok') or x['ms'] > 10: break
            it *= 2
        q = lambda s, **k: dict(op='dual', device=a, helper=b, n=n, iters=it, share=s, **k); r['iters'] = it; imp = paired(c, q(.03), q(.03, transfer='import'), 0, 6, 10); r['import_against_copy'] = imp; tr = 'import' if imp['verdict'] == 'faster' else 'copy'; r['transfer'] = tr; cut = t0+each*(i+.35 if deep else i+.5); s = 0; best = None
        for s in (.03, .04, .06, .09, .12, .18, .25, .35) if c.effort == 1 else (.01, .02, .03, .04, .05, .06, .09, .12, .18, .25, .35):       # 0 % is the base of every pair
            if s > .12 and (not best or best[1] != s_prev): break       # further only while more still helped
            f = paired(c, q(0), q(s, free=True), 0, 6, 6); x = paired(c, q(0), q(s, transfer=tr), cut, 6, 10); d = c.ask(**q(s, transfer=tr)); r['work'].append({'share': s, 'free_result': f, 'real': x, 'detail': {k: round(d[k], 3) for k in ('main_ms', 'helper_ms', 'helper_in_ms', 'helper_out_ms', 'gather_ms', 'main_waited_ms', 'helper_done_ms') if k in d}}); s_prev = s
            if x['verdict'] == 'faster' and (not best or x['ratio'] < best[0]): best = (x['ratio'], s)
            if x['verdict'] == 'unsupported' or x['verdict'] != 'faster' and s >= .06 and x.get('ratio', 9) > 1.2 and not deep: break       # further shares only get worse
        if best:       # the best of many shares looks better than it is: only a fresh comparison of that one share counts
            c.fresh(); r['confirmed'] = paired(c, q(0), q(best[1], transfer=tr), 0, 10, 21)
            if r['confirmed']['verdict'] != 'faster': r['not_confirmed'] = best[1]; best = None
        r['best_share'] = best[1] if best else 0; r['conclusion'] = 'beneficial' if best else 'detrimental' if r['work'] and all(w['real']['verdict'] == 'slower' for w in r['work']) else 'inconclusive'
        # when should the helper start? A layer for every frame, joined at its end.
        base = dict(op='timing', device=a, helper=b, frames=24, main_n=1 << 18, main_iters=1024, helper_n=1 << 14, helper_iters=512)
        for _ in range(8):
            x = c.ask(**base, use_helper=False)
            if not x.get('ok') or median(x['frame_ms']) > 8: break
            base['main_iters'] *= 2
        if x.get('ok'):
            fm = median(x['frame_ms'])
            for _ in range(8):       # the helper's layer takes about half a frame
                y = c.ask(**base, input='current')
                if not y.get('ok') or y['helper_ms'] > .35*fm: break
                base['helper_iters'] *= 2
            period = round(max(16.0, fm*1.3), 1); base['period_ms'] = period; r['frame'] = {'main_ms': round(fm, 2), 'helper_ms': round(y.get('helper_ms', 0), 2), 'period_ms': period}; rows = []; offs = [-16, -12, -8, -4, 0, 2, 4, 8] if deep or c.effort > 1 else [-8, 0, 4]; cost = 24*period/1e3; k = 0
            while k < (6 if deep else 2*c.effort-1) and (k == 0 or time.monotonic()+cost*len(offs) < end):
                for off in c.r.sample(offs+['none'], len(offs)+1):
                    kind = 'none' if off == 'none' else 'previous' if off < 0 else 'current'; x = c.ask(**base, use_helper=False) if off == 'none' else c.ask(**base, offset_ms=off, input=kind)
                    if x.get('ok') and x.get('legal'): f = x['frame_ms'][4:]; rows.append({'offset': off, 'input': kind, 'frame_ms': median(f), 'p95': sorted(f)[int(len(f)*.95)], 'missed': x['missed']/x['frames'], 'wait_ms': median(x['wait_ms']), 'clock_error_ms': x['clock_error_ms']})
                k += 1
            alone = [w['frame_ms'] for w in rows if w['offset'] == 'none']; w = [dict(z, missed=z['missed'] > .1) for z in rows if z['offset'] != 'none']; sm = offset_summary(w)
            for z in sm: z.update(classify_offset(z['offset'], period, 'previous' if z['offset'] < 0 else 'current')); z['median_ms'] = round(z['median_ms'], 3); m = [x for x in rows if x['offset'] == z['offset']]; z['wait_ms'] = round(median([x['wait_ms'] for x in m]), 3); z['p95_ms'] = round(median([x['p95'] for x in m]), 3)
            bo = best_offset(sm, 1.0); r['timing'] = sm; r['alone_frame_ms'] = round(median(alone), 3) if alone else None; r['best_offset'] = bo; r['clock_error_ms'] = max([w['clock_error_ms'] for w in rows] or [-1]); r['helper_layer_helps'] = bool(bo and alone and bo['median_ms'] < .98*median(alone))
        out.append(r)
    return {'pairs': out, 'deep': deep}
def memory(c, until):
    if not c.main: return {'unsupported': 'no graphics device'}
    d = c.main['uuid']; tot = c.main['memory_mb']; a0 = c.ask('vram', device=d, set_mb=256, touches=8); bud = a0.get('budget_mb', tot); ram = discover.memory()['available_mb']; o = {'device': d, 'memory_mb': tot, 'budget_mb': bud, 'sets': []}; lim = {} if not c.main['shared_memory'] else {'limit_mb': 2048}       # shared memory: a budget of our own, so that the system keeps its memory
    if lim: o['note'] = 'shared memory: residency is limited to 2048 MB by the test itself'
    ref = lim.get('limit_mb', bud); sizes = [s for s in (1024, 2048, 3072, 3584, 4096, 5120, 6144, 8192) if s <= 2*tot] if tot <= 8192 or lim else [int(ref*f/64)*64 for f in (.25, .5, .75, .9, 1, 1.25, 1.5)]; need = lambda s: min(s, ref)+1500 if lim else 2000
    for s in sizes:
        if ram < need(s): o['sets'].append({'set_mb': s, 'skipped': 'not enough free system memory'}); continue
        if time.monotonic() > until: o['sets'].append({'set_mb': s, 'skipped': 'time'}); continue
        e = {'set_mb': s}
        for pat in ('random', 'local', 'loop'):      # any part at any time; a slowly moving neighbourhood; everything in turn (the worst case for "least recently used")
            a = c.ask('vram', device=d, set_mb=s, touches=48*c.effort, pattern=pat, **lim)
            if not a.get('ok'): e['unsupported'] = a.get('unsupported') or a.get('error'); break
            v = {k: round(a[k], 3) for k in ('ms', 'median_ms', 'p95_ms', 'gb_s', 'upload_ms', 'hits', 'misses', 'evictions')}; e.update({**v, 'resident_mb': a['resident_mb']} if pat == 'random' else {pat: v})
        o['sets'].append(e)
    v = [x for x in o['sets'] if 'gb_s' in x]
    if v: top = max(x['gb_s'] for x in v); fit = [x['set_mb'] for x in v if x['gb_s'] > .8*top]; o['comfortable_mb'] = max(fit); cl = [x['set_mb'] for x in v if x['gb_s'] < .5*top]; o['cliff_mb'] = min(cl) if cl else None
    big = next((x['set_mb'] for x in v if x['evictions']), None)
    if big and time.monotonic() < until:
        o['prefetch'] = {str(p): paired(c, dict(op='vram', device=d, set_mb=big, touches=32, pattern='loop', prefetch=0, **lim), dict(op='vram', device=d, set_mb=big, touches=32, pattern='loop', prefetch=p, **lim), until, 6, 6) for p in ((1, 2) if c.effort == 1 else (1, 2, 4)) if time.monotonic() < until}
    return o
def storage(c, until):
    f = str(c.scratch/'scratch.bin'); s = c.hw['storage']; o = {'disk': s.get('disk'), 'filesystem': s.get('filesystem')}; mb = 1024
    if s.get('rotational') or s.get('free_mb', 0) < 8000: mb = 256
    if s.get('state') not in ('', 'live', 'running'): return {**o, 'unsupported': f"the disk reports state {s.get('state')}: no test"}
    a = c.ask('storage', kind='create', file=f, mb=mb)
    if not a.get('ok'): return {**o, 'unsupported': a.get('unsupported') or a.get('error')}
    o['written_mb'] = 0 if a.get('reused') else mb; o['sequential'] = {f'{b}K x{t}': {k: round(a[k], 3) for k in ('gb_s', 'latency_ms', 'p99_ms')} for b, t in ((256, 1), (1024, 1), (1024, 4), (4096, 4)) if (a := c.ask('storage', kind='sequential', file=f, mb=mb, block_kb=b, threads=t, reads=mb*1024//b)).get('ok')}; o['random'] = {f'{b}K x{t}': {k: round(a[k], 3) for k in ('gb_s', 'latency_ms', 'p99_ms')} for b, t in ((4, 1), (64, 4), (256, 8)) if (a := c.ask('storage', kind='random', file=f, mb=mb, block_kb=b, threads=t, reads=2000)).get('ok')}
    o['decompress_gb_s'] = {str(t): round(a['gb_s'], 2) for t in sorted({1, c.hw['cpu']['cores']}) if (a := c.ask('decompress', threads=t)).get('ok')} or {'unsupported': 'libzstd'}; r = max((x['gb_s'] for x in o['sequential'].values()), default=0); de = max((v for v in o['decompress_gb_s'].values() if isinstance(v, float)), default=0); o['compression_pays'] = de > r if r and de else None; return o
def scene(c, until):
    """Do the winners of the single tests survive together?"""
    if not c.main: return {'unsupported': 'no graphics device'}
    b = dict(op='scene', device=c.main['uuid'], frames=60+60*c.effort); base = dict(b, strategy='branch'); out = {}; V = {'all': dict(strategy='gpu_classify', prefetch=8, **{'async': True}), 'async': dict(**{'async': True}), 'classify': dict(strategy='gpu_classify'), 'persistent': dict(strategy='persistent'), 'prefetch': dict(prefetch=8)}; t = time.monotonic(); share = (until-t)/len(V)
    for i, (k, v) in enumerate(V.items()):
        if i and time.monotonic() > until: out[k] = {'verdict': 'not measured', 'why': 'the time was over'}; continue
        out[k] = paired(c, base, dict(b, **{'strategy': 'branch', **v}), t+share*(i+1), 6, 10)
    a = c.ask(**base, series=True); z = c.ask(**dict(b, **V['all']), series=True); return {'against_plain': out, 'plain': {k: a.get(k) for k in ('median_ms', 'p95_ms', 'p99_ms', 'spikes', 'late_cells')}, 'all': {k: z.get(k) for k in ('median_ms', 'p95_ms', 'p99_ms', 'spikes', 'late_cells')}, 'same_picture': a.get('image') == z.get('image') and a.get('ok', False)}
PHASES = {'cpu': (cpu, .03), 'gpu': (gpu, .05), 'if': (branches, .36), 'concurrency': (concurrency, .04), 'dual': (dual, .20), 'memory': (memory, .14), 'storage': (storage, .02), 'scene': (scene, .16)}
SECTION = {'concurrency': 'gpu', 'scene': 'if'}
def program(): return hashlib.sha256((paths.BUILD/'viour-bench').read_bytes()+Path(__file__).read_bytes()).hexdigest()[:16]       # results of another version are not mixed with new ones
def file_of(hw): return paths.STATE/'profiles'/(digest({k: v for k, v in discover.fingerprint(hw).items() if k in ('cpu.model',) or k.endswith('.uuid')})[:16]+'.json')
def load(hw):
    """The saved profile of this machine with the sections that are no longer valid, or None."""
    try: p = json.loads(file_of(hw).read_text())
    except (OSError, ValueError): return None
    now = discover.fingerprint(hw); p['stale'] = {k: v for k, v in ((k, stale(x.get('fingerprint') or p['fingerprint'], now).get(SECTION.get(k, k))) for k, x in p['sections'].items()) if v}; p['age_days'] = round((time.time()-p['saved_at'])/86400, 2); return p
def run(mode='quick', only=None, resume=True, on=None, seed=1, bench=None, seconds=None, deep=None, ctx_box=None):
    """Runs the benchmark within its time and saves the profile. `on(dict)` hears about the progress."""
    total = seconds or MODES[mode]; b = bench or Bench(); on = on or (lambda e: None); part = paths.STATE/f'characterize.{mode}.partial.json'
    with machine.quiet() as q:
        t0 = time.monotonic(); hw = discover.everything(b, paths.STATE); c = Ctx(b, hw, total, seed); c.effort = EFFORT[mode]
        if ctx_box is not None: ctx_box.append(c)
        done = {}
        if resume and part.exists():
            j = json.loads(part.read_text())
            if j['fingerprint'] == discover.fingerprint(hw) and j.get('program') == program() and time.time()-j['at'] < 6*3600: done = j['sections']; events.emit('benchmark.resumed', done=list(done))
        names = [k for k in PHASES if not only or k in only]; todo = [k for k in names if k not in done]; w = {k: PHASES[k][1] for k in names}; ws = sum(w.values()); reserve = 6; budget = (total-(time.monotonic()-t0)-reserve)*sum(w[k] for k in todo)/ws; c.end = time.monotonic()+budget; events.emit('benchmark.start', mode=mode, seconds=total, phases=todo)
        try:
            for i, k in enumerate(todo):
                left = sum(w[x] for x in todo[i:]); until = time.monotonic()+max(1, c.left())*w[k]/left; t = time.monotonic(); on({'phase': k, 'n': i, 'of': len(todo), 'until': until-t, 'left': c.left()}); f = PHASES[k][0]; e0 = len(c.errors)
                r = f(c, until, deep if deep is not None else mode == 'extended') if k == 'dual' else f(c, until); done[k] = {**r, 'seconds': round(time.monotonic()-t, 1), 'errors': c.errors[e0:], 'others_cpu': round(q['watch'].others(t-q['watch'].t0), 4)}; part.write_text(json.dumps({'at': time.time(), 'program': program(), 'fingerprint': discover.fingerprint(hw), 'sections': done})); on({'phase': k, 'done': True, 'n': i+1, 'of': len(todo), 'result': done[k], 'left': c.left()}); events.emit('benchmark.phase', phase=k, seconds=done[k]['seconds'], errors=len(done[k]['errors']))
        except Cancelled: events.emit('benchmark.cancelled', done=list(done)); raise
        finally: bench or b.close()
    old = None
    if only:
        try: old = json.loads(file_of(hw).read_text())
        except (OSError, ValueError): pass
    secs = {**(old['sections'] if old else {}), **{k: {**v, 'saved_at': time.time(), 'fingerprint': discover.fingerprint(hw)} for k, v in done.items()}}; p = {'version': __version__, 'mode': mode if not only else (old or {}).get('mode', 'partial'), 'saved_at': time.time(), 'seconds': round(time.monotonic()-t0, 1), 'requested_seconds': total, 'fingerprint': discover.fingerprint(hw), 'hardware': hw, 'main_gpu': c.main and c.main['uuid'], 'sections': secs, 'unsupported': c.unsupported, 'conditions': q['watch'].summary(), 'contaminated': q['contaminated'], 'requests': c.n, 'clock': {'repeated_samples': c.unsteady, 'discarded_samples_or_pairs': c.thrown}, 'unstable': c.unstable}
    f = file_of(hw); f.parent.mkdir(exist_ok=True); f.write_text(json.dumps(p, indent=1)); (f.parent/f"{f.stem}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(json.dumps(p)); part.unlink(missing_ok=True); events.emit('benchmark.end', mode=mode, seconds=p['seconds'], contaminated=q['contaminated'], profile=f.name); return p
