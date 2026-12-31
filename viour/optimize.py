"""The optimisation search: ordinary deterministic code. Workers and references only add candidates and say where to look first; measurements decide.
 1 single changes, suggested ones first   2 successive halving   3 joining the winners   4 steps around the best settings   5 taking every kept change away once   6 the independent judge"""
import json, random, re, shutil, statistics, time
from pathlib import Path
from . import apps, engineer, events, paths, sandbox
from .halving import halve
from .harness import Harness
from .neighbours import moves
from .pairs import decide, look
class Cancelled(RuntimeError): pass
class Search:
    def __init__(s, folder, app, facts, budget_s, led=None, profile=None, refs=(), worker=None, patches=False, seed=1, on=None, label='', spent=0.0, tag=None, facts_first=True, refine=True, plain=False):
        s.app = app; s.facts_first = facts_first or bool(profile); s.plain = plain; s.seed = seed; s.refine = refine; s.f = facts; s.t0 = time.monotonic()-spent; s.end = s.t0+budget_s; s.budget = budget_s; s.led = led; s.profile = profile; s.refs = list(refs); s.worker = worker; s.patches = patches; s.r = random.Random(seed); s.label = label; s.on = on or (lambda e: None); s.cancel = False; s.h = Harness(folder, app, facts, seed); s.base = {'dims': dict(s.h.default)}; s.tried = {}; s.samples = {}; s.why = {}; s.folder = folder; s.best_at = []; s.tag = tag or time.strftime('%Y%m%d-%H%M%S'); s.files = {}; s.proof = {}; s.ck = paths.STATE/'results'/app['id']/s.tag/'checkpoint.json'; s.resumed = 0
        if s.ck.exists():        # an interrupted search goes on: what is measured stays measured, the time used counts
            j = json.loads(s.ck.read_text())
            if j['src'] == s.h.src_hash and j['budget'] == budget_s: s.samples = j['samples']; s.tried = j['tried']; s.files = j['files']; s.best_at = [tuple(x) for x in j['best_at']]; s.t0 -= j['used']; s.end = s.t0+s.budget; s.resumed = sum(map(len, s.samples.values())); events.emit('search.resumed', app=app['id'], samples=s.resumed, used=round(j['used'], 1))
    def save(s):
        s.ck.parent.mkdir(parents=True, exist_ok=True); t = s.ck.with_suffix('.tmp'); t.write_text(json.dumps({'src': s.h.src_hash, 'budget': s.budget, 'samples': s.samples, 'tried': s.tried, 'files': s.files, 'best_at': s.best_at, 'used': time.monotonic()-s.t0})); t.replace(s.ck)
    def left(s): return s.end-time.monotonic()
    def tick(s):
        while sandbox.PAUSE.exists() and not s.cancel: time.sleep(.3)
        if s.cancel or sandbox.STOP.exists(): raise Cancelled()
    def cand(s, ch):
        """ch: tuple of (setting, value); PATCH values name files made by a worker"""
        d = dict(s.base['dims']); fl = {}
        for k, v in ch:
            if k == 'PATCH':        # one after the other, so that two changes of the same file are both there; Bad when they do not fit together
                src = {f: fl.get(f) or (s.h.src/f).read_text(errors='replace') for f in s.app['sources']}; fl.update(engineer.edit(s.files[v], src, s.app['sources']))
            else: d[k] = v
        return {'dims': d, 'files': fl}
    def time_of(s, ch):
        s.tick(); n = name(ch)
        if n in s.tried: return None        # wrong once is wrong: no second chance by luck
        try: ms, bad = s.h.measure(s.cand(ch))
        except engineer.Bad as e: ms, bad = None, {'verdict': 'FAILED TO BUILD', 'why': str(e)}
        if ms is None:
            if ch == (): raise RuntimeError('the original program failed during the search: '+bad['why'][:500])
            s.samples.pop(n, None); s.tried[n] = bad; s.best_at = [x for x in s.best_at if x[2] != n]; s.note(ch, bad); s.on({'candidate': n, 'verdict': bad['verdict'], 'why': bad['why'][:200]})
            return None
        s.samples.setdefault(n, []).append(ms); s.on({'candidate': n, 'ms': ms, 'left': s.left()}); m = statistics.median(s.samples[n]); b = s.samples.get(name(()))
        if b and (not s.best_at or m < s.best_at[-1][1]): s.best_at.append((round(time.monotonic()-s.t0, 1), round(m, 3), n))
        s.save(); return ms
    def note(s, ch, bad):
        if not s.led: return
        c = s.led.claim(f'{name(ch)} makes {s.app["id"]} faster here', 'hypothesis', author=s.why.get(ch, ('search', ''))[0], origin='search', mechanism=s.why.get(ch, ('', ''))[1], app=s.app['id'], app_hash=s.h.src_hash, hardware={'gpu': s.f['main_gpu'], 'threads': s.f['threads']}); e = s.led.experiment('candidate', {'change': ch}, bad); s.led.evidence(c, 'harness', {'FAILED TO BUILD': 'build_failed', 'FAILED TO EXECUTE': 'run_failed'}.get(bad['verdict'], 'incorrect'), e, data=bad)
    def compare(s, a, b, least=6, most=10, share=None):
        """Paired: is b faster than a?"""
        P = []; end = time.monotonic()+(share if share else 1e9)
        while len(P) < most and time.monotonic() < s.end and (len(P) < least or time.monotonic() < end):       # no comparison goes on after the time is over: every way has the same
            o = [a, b]; f = s.r.random() < .5; v = [s.time_of(x) for x in (o[::-1] if f else o)]
            if None in v: return 'failed', P
            P.append(tuple(v[::-1] if f else v))
            if look(len(P)) and decide(P) != 'inconclusive': break
        v = decide(P); s.proof[name(b)+' <- '+name(a)] = {'verdict': v, 'pairs': len(P), 'without': name(a)}; return v, P
    def pool(s):
        sp = apps.space(s.app, s.f); singles = [((k, v),) for k, vs in sp.items() for v in vs if v != s.base['dims'][k]]; first = []; sug = []
        if s.facts_first:        # the cache sizes cost nothing; the profile had to be measured
            from .prior import suggest
            for x in suggest(s.app, sp, s.profile, s.f, s.plain): sug.append((x, 'profile and cache sizes' if s.profile else 'cache sizes and plain rules' if s.plain else 'cache sizes'))
        for r in s.refs:
            for x in r['analysis']['suggestions']: sug.append((x, 'reference '+r['name']))
        seen = {}
        for x, by in sug:
            c = ((x['setting'], x['value']),)
            if x['value'] == s.base['dims'].get(x['setting']): continue
            s.why.setdefault(c, (by, x['why'])); seen.setdefault(x['setting'], c)
            if c not in first: first.append(c)
        allof = tuple(sorted(c[0] for c in seen.values()))
        if len(allof) > 1: first.insert(0, allof); s.why[allof] = ('suggestions together', '')
        rest = sorted((c for c in singles if c not in first), key=lambda c: random.Random(f'{s.seed} {name(c)}').random());        # each change has its own place for a seed: a suggestion must not reshuffle the others, or ways are compared by luck
        s.suggested = [name(c) for c in first]; return first, rest
    def run(s):
        s.on({'step': 'reference outputs of the original'}); s.h.prepare(); s.on({'step': 'baseline'})
        for _ in range(3-len(s.samples.get(name(()), []))): s.time_of(())
        first, rest = s.pool(); by = {}; base = lambda: statistics.median(s.samples[name(())])
        if s.files: rest = [(('PATCH', p),) for p in s.files]+rest
        elif s.patches and s.worker: s.on({'step': 'source changes by '+s.worker.name}); engineer.patches(s, share=.4); rest = [(('PATCH', p),) for p in s.files]+rest
        s.on({'step': 'single changes', 'candidates': len(first)+len(rest)}); t1 = s.left()*.45; stop = time.monotonic()+t1; alive = []
        best = ()
        if s.refine:        # sizes come last: they hardly matter while something else is slow, and the steps around the best look at them again
            size = lambda c: all(s.app['dims'].get(k, {}).get('ordered') for k, _ in c); best, alive = s.climb(sorted(first+rest, key=size), stop)
        else:
            for c in first+rest:
                if time.monotonic() > stop and alive: break
                by[name(c)] = c
                if name(c) in s.tried: continue
                if name(c) in s.samples or s.time_of(c) is not None: alive.append(c)
            s.untested = [name(c) for c in first+rest if name(c) not in by]
        s.time_of(best); on = {name(c): join(best, c) for c in alive}; med = lambda c: statistics.median(s.samples[name(on[name(c)])]); have = lambda c: name(on[name(c)]) in s.samples; ref = statistics.median(s.samples[name(best)])
        good = [c for c in alive if have(c) and med(c) < ref*1.03]; s.on({'step': 'closer look', 'candidates': len(good)})
        if len(good) > 1:
            each = statistics.mean([med(c) for c in good])/1e3+.08; n = max(len(good), int(s.left()*(.15 if s.refine else .3)/each)); halve([name(c) for c in good], lambda k: s.time_of(on[k]) or 1e9, min(n, 6*len(good)), s.r); good = [c for c in good if have(c)]; good.sort(key=med)
        # join: keep a change only when it helps on top of what is already there
        s.on({'step': 'joining', 'candidates': len(good)}); s.alone = {}; stop = time.monotonic()+s.left()*(.35 if s.refine else .55)
        for c in good:
            if time.monotonic() > stop: break
            new = join(best, c)
            if new == best: continue
            if s.refine and best and not s.promising(best, new): s.alone[c] = 'not promising'; continue
            v, _ = s.compare(best, new); s.alone[c] = v
            if v == 'faster': best = new; by[name(new)] = new; s.on({'kept': name(new)})
            elif v == 'failed': s.on({'dropped': name(c)})
        if s.refine and best: best = s.around(best)
        s.on({'step': 'taking changes away'}); kept = []
        for k in list(best):
            if len(best) < 2 or s.left() < s.budget*.12: break
            less = tuple(x for x in best if x != k); v, P = s.compare(less, best); s.alone[(k,)] = v if v != 'inconclusive' else s.alone.get((k,), v); kept.append({'change': f'{k[0]}={k[1]}', 'still_helps': v == 'faster', 'verdict': v, 'pairs': len(P)})
            if v != 'faster' and v != 'failed': best = less
        s.on({'step': 'independent judge', 'candidate': name(best)}); t2 = time.monotonic(); j = s.h.judge(s.cand(best)) if best else {'verdict': 'INCONCLUSIVE', 'why': 'nothing was found that beats the original'}
        r = {'app': s.app['id'], 'label': s.label, 'budget_s': s.budget, 'used_s': round(t2-s.t0, 1), 'judge_s': round(time.monotonic()-t2, 1), 'best': [list(x) for x in best], 'best_name': name(best), 'judgement': j, 'ablation': kept, 'climbed': getattr(s, 'climbed', ''), 'steps': getattr(s, 'steps', []), 'base_ms': round(base(), 3), 'runs': s.h.runs, 'tested': {k: {'ms': round(statistics.median(v), 3), 'n': len(v)} for k, v in s.samples.items()}, 'failed': s.tried, 'untested': s.untested, 'suggested': s.suggested, 'progress': s.best_at, 'reasons': {name(k): v for k, v in s.why.items()}, 'patches': getattr(s, 'patch_log', []), 'src_hash': s.h.src_hash, 'original': str(s.h.src), 'resumed_samples': s.resumed, 'at': time.time()}
        s.record(r, best); return r
    def climb(s, todo, stop):
        """Every single change once, always on top of the best so far: as soon as something is much faster the rest is tried with it, because a setting can be without effect as long as something else is slow, and because every run is then shorter.
        Returns the best and the changes that were tried on top of exactly that."""
        best = (); done = []; todo = list(todo); seen = set(); names = [name(c) for c in todo]; med = lambda ch: statistics.median(s.samples[name(ch)])
        while todo and time.monotonic() < stop:
            c = todo.pop(0); new = join(best, c)
            if new == best: continue
            seen.add(name(c))
            if name(new) not in s.samples and s.time_of(new) is None: continue        # after an interruption the old runs count
            if med(new) < .93*med(best) and s.promising(best, new, 1) and med(new) < .95*med(best):
                # Another program now: what had no effect before may have one. Source changes always come back, they are few and were expensive: a shader change worth 15 % looked worthless on small workgroups, was thrown away, and nobody asked again.
                again = done if med(new) < .8*med(best) else [x for x in done if x[0][0] == 'PATCH']; todo = [x for x in again if x[0][0] == 'PATCH']+todo+[x for x in again if x[0][0] != 'PATCH']
                best = new; done = []; s.on({'better': name(best), 'ms': round(med(best), 2)})
            else: done.append(c)
        s.untested = [n for n in names if n not in seen]; s.climbed = name(best); return best, done
    def promising(s, best, new, n=2):
        """Two runs of each side by side: is a whole comparison worth its time? Only what is clearly slower is left out."""
        for _ in range(n):
            if s.time_of(best) is None or s.time_of(new) is None: return False
        return statistics.median(s.samples[name(new)]) < 1.01*statistics.median(s.samples[name(best)])
    def around(s, best):
        """Steps from the best settings: one or two neighbours at a time, and once more the block sizes that fit the caches, now for the kernel that was chosen. Goes on from every improvement; ends when no neighbour is better or the time is needed for the rest."""
        from .prior import blocks
        sp = apps.space(s.app, s.f); order = [k for k in sp if s.app['dims'][k].get('ordered') and len(sp[k]) > 1]; D = s.base['dims']; key = lambda d: tuple(sorted(d.items())); seen = set(); s.steps = []
        if not order: return best
        def on_top(b, ch): d = {**dict(x for x in b if x[0] != 'PATCH'), **ch}; return tuple(sorted((k, v) for k, v in d.items() if v != D[k]))+tuple(x for x in b if x[0] == 'PATCH')
        s.on({'step': 'steps around the best settings'}); enough = lambda: s.left() > s.budget*.2; better = True
        while better and enough():
            better = False; now = {**D, **dict(x for x in best if x[0] != 'PATCH')}; seen.add(key(now)); todo = moves(sp, now, order, seen)
            if s.facts_first and (f := {x['setting']: x['value'] for x in blocks(s.app, sp, s.f, now)}) and key({**now, **f}) not in seen: todo.insert(0, f)
            found = []
            for ch in todo:
                if not enough(): break
                new = on_top(best, ch); seen.add(key({**now, **ch}))
                if name(new) not in s.tried and s.promising(best, new): found.append(new)
            for new in sorted(found, key=lambda x: statistics.median(s.samples[name(x)]))[:4]:
                if not enough(): break
                v, P = s.compare(best, new); s.steps.append({'from': name(best), 'to': name(new), 'verdict': v, 'pairs': len(P)})
                if v == 'faster': best = new; better = True; s.on({'kept': name(new)}); break
        return best
    def record(s, r, best):
        if s.led:
            e = s.led.experiment('judgement '+s.label, {'app': s.app['id'], 'change': r['best'], 'budget_s': s.budget}, r['judgement']); dep = [('app', s.app['id'], s.h.src_hash), ('gpu', 'main', s.f['main_gpu'] or 'none'), ('cpu', 'threads', s.f['threads'])]; c = s.led.claim(f"{r['best_name']} makes {s.app['id']} faster here", 'recommendation', author='search', origin='search', app=s.app['id'], app_hash=s.h.src_hash, hardware={'gpu': s.f['main_gpu'], 'threads': s.f['threads']}, depends=dep); t = (r['judgement'].get('timing') or [{}])[0]
            s.led.evidence(c, 'harness', {'ACCEPTED': 'supports', 'REJECTED': 'incorrect' if 'output' in r['judgement'].get('why', '') else 'no_gain', 'FAILED TO BUILD': 'build_failed', 'FAILED TO EXECUTE': 'run_failed'}.get(r['judgement']['verdict'], 'inconclusive'), e, data={'verdict': r['judgement']['verdict'], 'why': r['judgement']['why']}, uncertainty={k: t.get(k) for k in ('low', 'high')}); r['claim'] = c
            for ref in s.refs:       # each suggestion of a reference gets the evidence of its own runs
                for x in ref['analysis']['suggestions']:
                    n = name(((x['setting'], x['value']),)); v = s.samples.get(n)
                    if x.get('claim') and v:        # only a paired comparison of this one change says something about it; being part of an accepted set does not
                        q = statistics.median(v)/statistics.median(s.samples[name(())]); w = s.alone.get(((x['setting'], x['value']),)); k = {'faster': 'supports', 'slower': 'no_gain'}.get(w, 'inconclusive')
                        if k == 'supports' and (r['judgement']['verdict'] != 'ACCEPTED' or [x['setting'], x['value']] not in r['best']): k = 'inconclusive'
                        s.led.evidence(x['claim'], 'harness', k, s.led.experiment('suggestion', {'change': n}, {'ratio': q, 'n': len(v), 'paired': w}), data={'ratio': round(q, 4), 'paired': w})
        out = s.ck.parent; out.mkdir(parents=True, exist_ok=True); (out/'result.json').write_text(json.dumps(r, indent=1)); r['folder'] = str(out)
        if r['judgement']['verdict'] == 'ACCEPTED':
            c = s.cand(best); d, _ = s.h.build(c); shutil.rmtree(out/'optimized', ignore_errors=True); shutil.copytree(d, out/'optimized', ignore=shutil.ignore_patterns('.ok')); (out/'candidate.json').write_text(json.dumps(c, indent=1))
        (out/'result.json').write_text(json.dumps(r, indent=1)); s.ck.unlink(missing_ok=True)
def name(ch): return ' + '.join(f'{k}={v or "(none)"}' for k, v in ch) or 'original'
def join(a, b):
    d = dict(x for x in a if x[0] != 'PATCH'); p = [x for x in a if x[0] == 'PATCH']
    for k, v in b:
        if k == 'PATCH': p = p if ('PATCH', v) in p else p+[(k, v)]
        else: d[k] = v
    return tuple(sorted(d.items()))+tuple(p)
