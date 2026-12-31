"""Long work as processes of their own: they go on when the interface is closed, live inside viour.slice, and write JSON lines that anybody can follow (state/jobs/ID.jsonl).
Only one measuring job at a time. Cancel is polite (a file), the emergency stop is not."""
import fcntl, json, os, random, re, shutil, statistics, subprocess, sys, threading, time, traceback
from pathlib import Path
from . import apps, characterize, discover, dory, events, machine, optimize, paths, refs, sandbox
from .bench import Bench
from .ledger import Ledger
from .pairs import block_interval
DIR = paths.STATE/'jobs'
def start(spec):
    if sandbox.STOP.exists(): raise sandbox.Stopped('the emergency stop is set')
    r = active()
    if r: raise RuntimeError(f"job {r['id']} is still running")
    DIR.mkdir(parents=True, exist_ok=True); i = f"{time.strftime('%Y%m%d-%H%M%S')}-{spec['type']}"; (DIR/f'{i}.json').write_text(json.dumps({'id': i, 'started': time.time(), **spec})); return launch(i)
def launch(i):
    a = [sys.executable, '-m', 'viour', 'job', i]
    if sandbox.have_systemd(): a = ['systemd-run', '--user', '--scope', '--quiet', '--collect', f'--slice={sandbox.SLICE}', '-p', 'MemoryMax=8G', *a]
    subprocess.Popen(a, cwd=paths.ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(DIR/f'{i}.err', 'w'), start_new_session=True); return i
def info(i):
    try: j = json.loads((DIR/f'{i}.json').read_text())
    except (OSError, ValueError): return None
    j['rows'] = rows(i, 400); e = next((r for r in reversed(j['rows']) if r.get('end')), None); j['alive'] = alive(i); j['status'] = e['end'] if e else ('running' if j['alive'] or time.time()-j.get('launched', j['started']) < 8 else 'interrupted'); return j
def rows(i, last=400):
    try: return [json.loads(l) for l in (DIR/f'{i}.jsonl').read_text().splitlines()[-last:]]
    except (OSError, ValueError): return []
def alive(i):
    try:
        with open(DIR/f'{i}.lock') as h:
            try: fcntl.flock(h, fcntl.LOCK_SH | fcntl.LOCK_NB); return False
            except BlockingIOError: return True
    except OSError: return False
def every(): return [f.stem for f in sorted(DIR.glob('*.json'), reverse=True) if '.' not in f.stem] if DIR.is_dir() else []
def active(): return next((info(i) for i in every()[:10] if alive(i)), None)
def cancel(i): (DIR/f'{i}.cancel').touch()
def resume(i):
    """An interrupted job goes on with the same id and its checkpoint."""
    if alive(i): raise RuntimeError('it is still running')
    f = DIR/f'{i}.json'; j = json.loads(f.read_text()); j['launched'] = time.time(); f.write_text(json.dumps(j)); (DIR/f'{i}.cancel').unlink(missing_ok=True); return launch(i)
def hardware():
    with Bench() as b: return discover.everything(b, paths.STATE)
def summary(hw): return f"{hw['cpu']['model']}, {hw['cpu']['cores']} cores, {hw['cpu']['threads']} threads, {hw['memory']['total_mb']//1024} GB memory; graphics: "+', '.join(f"{g['name']} ({g['type']}, {g['memory_mb']} MB)" for g in discover.real_gpus(hw))
def pick(name):
    w = dory.workers().get(name) if name else None; return w if w and w.state()['up'] else None
def run(i):
    lock = open(DIR/f'{i}.lock', 'a'); fcntl.flock(lock, fcntl.LOCK_EX); spec = json.loads((DIR/f'{i}.json').read_text()); out = open(DIR/f'{i}.jsonl', 'a'); t0 = time.time(); box = []
    def on(e): out.write(json.dumps({'t': round(time.time()-t0, 2), **e}, default=str)+'\n'); out.flush()
    def watch():
        while True:
            time.sleep(.5)
            if (DIR/f'{i}.cancel').exists() or sandbox.STOP.exists():
                for x in box: x.cancel = True
    threading.Thread(target=watch, daemon=True).start(); events.emit('job.start', job=i, type=spec['type'])
    try: r = KINDS[spec['type']](spec, on, box, i); on({'end': 'done', 'result': r}); end = 'done'
    except (optimize.Cancelled, characterize.Cancelled): on({'end': 'cancelled'}); end = 'cancelled'
    except sandbox.Stopped: on({'end': 'stopped'}); end = 'stopped'
    except Exception as e: on({'end': 'failed', 'why': str(e)[:1500] or repr(e)}); traceback.print_exc(); end = 'failed'
    events.emit('job.end', job=i, status=end)
def characterise(spec, on, box, i): p = characterize.run(spec.get('mode', 'quick'), only=spec.get('only'), on=on, ctx_box=box); return {'mode': p['mode'], 'seconds': p['seconds'], 'contaminated': p['contaminated'], 'profile': characterize.file_of(p['hardware']).name}
def setup(spec):
    folder = Path(spec['folder']).expanduser().resolve(); a = apps.identify(folder)
    if not a: raise RuntimeError('No adapter knows this program: '+json.dumps(apps.report(folder)['cannot']))
    hw = hardware(); return folder, a, hw, apps.facts(hw), Ledger()
def readrefs(spec, a, f, hw, w, led, on):
    out = []
    for p in spec.get('refs') or []: on({'step': 'reading '+Path(p).name}); x = refs.analyse(refs.read(p), a, apps.space(a, f), summary(hw), w, led); out.append(x); on({'reference': x})
    return out
def analyse(spec, on, box, i):
    folder, a, hw, f, led = setup(spec); r = readrefs(spec, a, f, hw, pick(spec.get('worker')), led, on); return {'references': r, 'conflicts': refs.conflicts(r)}
def optimise(spec, on, box, i):
    folder, a, hw, f, led = setup(spec); w = pick(spec.get('worker'))
    if spec.get('worker') and not w: on({'note': f"{spec['worker']} cannot be reached: the search runs without a worker"})
    R = readrefs(spec, a, f, hw, w, led, on); prof = characterize.load(hw) if spec.get('profile', True) else None
    if spec.get('profile', True) and not prof: on({'note': 'no saved profile of this machine: the search starts without it'})
    with machine.quiet() as q: s = optimize.Search(folder, a, f, spec.get('budget', 120), led, prof, R, w, spec.get('patches', bool(w)), on=on, tag=i); box.append(s); r = s.run()
    r['contaminated'] = q['contaminated']; r['conflicts'] = refs.conflicts(R); r['references'] = R; p = Path(r['folder'])/'result.json'; p.write_text(json.dumps(r, indent=1)); return {k: r[k] for k in ('folder', 'best_name', 'judgement', 'base_ms', 'contaminated', 'used_s')}
WAYS = {'A': 'the program as it is', 'S': 'simple search as in campaign 1', 'B': 'search alone', 'F': 'search with the cache sizes', 'N': 'search with the cache sizes and plain rules, nothing measured', 'C': 'search with the hardware profile', 'D': 'search with references, no profile', 'E': 'search with profile and references'}
def fiveway(spec, on, box, i):
    """B, C, D and E as in campaign 1, or the ways named in the job. Every way gets the same time, in random order, several rounds with other seeds. Reading references counts against D and E; the profile was made once and its cost is reported beside the result."""
    folder, a, hw, f, led = setup(spec); w = pick(spec.get('worker')); T = spec.get('budget', 60); n = spec.get('rounds', 5); K = [k for k in spec.get('ways') or 'BCDE' if k in WAYS and k != 'A']; prof = characterize.load(hw)
    if not prof and set(K) & set('CE'): raise RuntimeError('The five-way experiment needs a profile of this machine: run a characterisation first.')
    file = DIR/f'{i}.ways.json'; done = json.loads(file.read_text()) if file.exists() else {'runs': [], 'refs': None}
    if done['refs'] is None: t = time.monotonic(); R = readrefs(spec, a, f, hw, w, led, on) if set(K) & set('DE') else []; done['refs'] = R; done['ref_seconds'] = round(time.monotonic()-t, 1); file.write_text(json.dumps(done))
    # reading is paid in full by D and E; when it takes more than half of the time, all ways get more, so that nobody starts without any
    T = max(T, round(2*done['ref_seconds'])); R = done['refs']; o = random.Random(7); order = [(k, r) for r in range(n) for k in o.sample(K, len(K))]; have = {(x['way'], x['round']) for x in done['runs']}
    with machine.quiet() as q:
        h = optimize.Harness(folder, a, f); h.prepare()
        for k, r in order:
            if (k, r) in have: continue
            shutil.rmtree(h.builds, ignore_errors=True); h.builds.mkdir()     # every way pays for its own builds
            on({'step': f'{k}, round {r+1} of {n}: {WAYS[k]}'}); s = optimize.Search(folder, a, f, T, led, prof if k in 'CE' else None, R if k in 'DE' else (), None, False, seed=100*r+17, on=on, label=f'five-way {k}{r}', facts_first=k in 'FNCE', plain=k == 'N', refine=k != 'S', spent=done['ref_seconds'] if k in 'DE' else 0, tag=f'{i}-{k}{r}'); box[:] = [s]; x = s.run(); done['runs'].append({'way': k, 'round': r, 'verdict': x['judgement']['verdict'], 'best': x['best'], 'best_name': x['best_name'], 'progress': x['progress'], 'base_ms': x['base_ms'], 'tested': len(x['tested']), 'used_s': x['used_s'], 'judge_s': x['judge_s'], 'folder': x['folder']}); file.write_text(json.dumps(done)); on({'way': k, 'round': r, 'verdict': x['judgement']['verdict'], 'best': x['best_name']})
        # The original gets its own runs in every round. It once shared one set among all rounds, had a slow morning, and two ways that had found nothing were declared faster than themselves.
        # the winners of all ways against each other and against the original, in one interleaved run: times of different moments are not compared
        on({'step': 'all winners side by side'}); cand = {**{f'A{r}': {'dims': dict(h.default)} for r in range(n)}, **{f"{x['way']}{x['round']}": {'dims': {**h.default, **dict(x['best'])}} if x['verdict'] == 'ACCEPTED' else {'dims': dict(h.default)} for x in done['runs']}}; t = {k: [] for k in cand}; wrong = {}
        for _ in range(spec.get('finals', 9)):
            for k in o.sample(sorted(cand), len(cand)):
                v = h.once(cand[k]); good = 'ms' in v and h.check(v, h.ref_of('tune', 0))['ok']; t[k].append(v['ms'] if good else None)
                if not good: wrong[k] = wrong.get(k, 0)+1
    # The unit is the search, not the run: runs of one winner say nothing about what another search would have found. So whole rounds are drawn first, then the moments inside them.
    def against(x, y):
        """Ratios y/x for each round, both measured at the same moment."""
        B = [[(p, q_) for p, q_ in zip(t.get(f'{x}{r}', []), t.get(f'{y}{r}', [])) if p and q_] for r in range(n)]; B = [g for g in B if g]
        if len(B) < 3: return {'verdict': 'inconclusive', 'why': 'fewer than 3 rounds with right results', 'rounds': len(B)}
        e, lo, hi = block_interval(B); m = [statistics.median([b/a_ for a_, b in g]) for g in B]; v = 'faster' if hi < .99 and all(z < 1 for z in m) else 'slower' if lo > 1.01 and all(z > 1 for z in m) else 'inconclusive'
        return {'ratio': round(e, 4), 'low': round(lo, 4), 'high': round(hi, 4), 'verdict': v, 'rounds': len(B), 'each_round': [round(z, 4) for z in m]}
    ways = {k: {'about': WAYS[k], 'accepted': sum(x['verdict'] == 'ACCEPTED' for x in done['runs'] if x['way'] == k), **against('A', k), 'runs': [x for x in done['runs'] if x['way'] == k]} for k in K}; pair = {f'{y} against {x}': against(x, y) for x, y in (('S', 'B'), ('B', 'F'), ('F', 'N'), ('F', 'C'), ('N', 'C'), ('B', 'C'), ('B', 'D'), ('C', 'E'), ('D', 'E')) if x in K and y in K}; am = [x for r in range(n) for x in t[f'A{r}'] if x]
    res = {'app': a['id'], 'budget_s': T, 'rounds': n, 'A': {'about': WAYS['A'], 'median_ms': round(statistics.median(am), 2) if am else None}, 'ways': ways, 'comparisons': pair, 'wrong_in_finals': wrong, 'references': R, 'reference_seconds': done['ref_seconds'], 'profile_seconds': prof and prof['seconds'], 'contaminated': q['contaminated'], 'at': time.time()}
    d = paths.STATE/'results'/a['id']; d.mkdir(parents=True, exist_ok=True); (d/f'{i}.fiveway.json').write_text(json.dumps(res, indent=1)); return res
KINDS = {'characterize': characterise, 'optimize': optimise, 'fiveway': fiveway, 'analyse': analyse}
