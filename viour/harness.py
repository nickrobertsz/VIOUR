"""The independent judge. It never sees who made a candidate or why, and nothing of a candidate reaches its criteria:
 - reference pictures come from the untouched program, are stored read-only with their hashes, and the hashes are checked before each verdict
 - every run is a new folder; the output must be made by this very run; a run cannot leave anything behind for the next one, and the clock is the parent process of the program; it signs its result with a number that the program never sees
 - hidden cases (other sizes, other scenes) decide too, and one more case is drawn at random at the moment of the verdict, so that skipped work or stored answers are found
 - the criteria come from the adapter, whose hash is fixed when the judge is set up
Verdicts: ACCEPTED REJECTED INCONCLUSIVE FAILED TO BUILD FAILED TO EXECUTE UNSUPPORTED"""
import hashlib, json, os, random, secrets, shlex, shutil, stat, statistics, subprocess, time
from pathlib import Path
from . import apps, paths, sandbox
from .pairs import decide, need
from .stats import bootstrap_ratio
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
SELF = {f: sha(Path(__file__).parent/f) for f in ('harness.py', 'stats.py', 'pairs.py', 'sandbox.py')}
class Tampered(RuntimeError): pass
def compilers():
    """A new compiler makes the stored builds worthless."""
    return [subprocess.run([c, '--version'], capture_output=True, text=True).stdout.split('\n')[0] for c in ('gcc', 'g++', 'clang') if shutil.which(c)]
LARGE = 512 << 20
SURE = 15        # pairs before a program is called slower
def doubt(P):
    """Looks slower? Six pairs of two equal programs all point the same way in one of 64 cases, and there are several cases in a verdict: about 4 % of them would be rejected by chance. So more pairs are taken before that is said."""
    return decide(P) == 'slower' or statistics.median([c/b for b, c in P]) > 1.10
def plain(f):
    """An ordinary file of a reasonable size: a pipe would block the judge, a link could point anywhere."""
    try: st = os.lstat(f)
    except OSError: return False
    return stat.S_ISREG(st.st_mode) and st.st_size <= LARGE
def strange(d):
    """The first link that leads out of the folder, pipe, socket or device in it, or ''."""
    root = os.path.realpath(d)
    for p, ds, fs in os.walk(d):
        for n in ds+fs:
            x = os.path.join(p, n); m = os.lstat(x).st_mode
            if stat.S_ISLNK(m) and not (os.path.realpath(x)+'/').startswith(root+'/') or not (stat.S_ISLNK(m) or stat.S_ISREG(m) or stat.S_ISDIR(m)): return os.path.relpath(x, d)
    return ''
def draw(r, spec):
    """A case with random numbers: <name> in the texts of the case is replaced."""
    v = {k: str(r.randrange(lo, hi+1, step)) for k, (lo, hi, step) in spec['vars'].items()}
    def put(x):
        if isinstance(x, dict): return {k: put(y) for k, y in x.items()}
        if isinstance(x, list): return [put(y) for y in x]
        for k, y in v.items(): x = x.replace('<'+k+'>', y)
        return x
    return put(spec['case'])
class Harness:
    def __init__(s, folder, adapter, facts, seed=1, on=None):
        s.src = Path(folder).resolve(); s.a = adapter; s.f = facts; s.r = random.Random(seed); s.on = on or (lambda e: None); s.src_hash = apps.tree_hash(s.src); s.criteria = json.dumps([{k: v for k, v in adapter.items() if k != '_file'}, *[sha(Path(adapter['_file']).parent/f) for f in adapter.get('add', {}).values()], compilers()], sort_keys=True); s.id = hashlib.sha256((s.src_hash+s.criteria+json.dumps([facts['main_gpu'], facts['threads'], *[facts.get(p) for p in adapter.get('programs', [])]])).encode()).hexdigest()[:16]
        s.dir = paths.STATE/'harness'/adapter['id']/s.id; s.ref = s.dir/'ref'; s.builds = s.dir/'builds'; s.ref.mkdir(parents=True, exist_ok=True); s.builds.mkdir(exist_ok=True); s.default = apps.default(adapter, facts); s.cmp = {}; s.runs = 0; s.mark = secrets.token_hex(3); s.dirs = []; shutil.rmtree(s.dir/'runs', ignore_errors=True)
    # ---- building
    def key(s, c): return hashlib.sha256(json.dumps([{k: v for k, v in c['dims'].items() if s.a['dims'][k]['stage'] != 'run'}, c.get('files') or {}], sort_keys=True).encode()).hexdigest()[:16]
    def fill(s, words, dims, case):
        out = []
        for w in words:
            if w.startswith('$') or '=$' in w or w.startswith('-I$'):
                k = w.split('$', 1)[1]; v = s.f.get(k)
                if v is None: raise sandbox.Unavailable(f'{k} is not available on this machine')
                out.append(w.split('$', 1)[0]+str(v)); continue
            if w.startswith('{') and w.endswith('}') and w[1:-1] in dims: out += shlex.split(dims[w[1:-1]]); continue
            out.append(w.format(**{**dims, **case}))
        return out
    def programs(s):
        """Folders of finished programs that the adapter starts, for example Blender: readable inside, never writable. What is in /usr is there anyway."""
        return [Path(p).resolve().parent for n in s.a.get('programs', []) if (p := s.f.get(n)) and not p.startswith('/usr/')]
    def build(s, c, case=0, cases=None):
        """A finished folder for the candidate (from the cache when it was built before). case: number in cases, because a hidden case can change constants of the source."""
        cases = cases or s.a['cases']['tune']; cs = cases[case]; patch = cs.get('patch', []); k = s.key(c)+('-'+hashlib.sha256(json.dumps(patch).encode()).hexdigest()[:6] if patch else ''); d = s.builds/k
        if plain(d/'.failed'): return None, (d/'.failed').read_text()
        if plain(d/'.ok'): return d, ''
        if odd := strange(s.src): return None, f'the folder of the program contains a link that leads out of it, a pipe or a device: {odd}'      # before copying: a pipe would stop the copy
        shutil.rmtree(d, ignore_errors=True); shutil.copytree(s.src, d, ignore=shutil.ignore_patterns('.git'), symlinks=True); (d/s.a['output']).unlink(missing_ok=True)
        def mark(n, t=''):        # the build may have left anything under this name, even a link to a file outside
            f = d/n
            if f.is_dir() and not f.is_symlink(): shutil.rmtree(f)
            else: f.unlink(missing_ok=True)
            with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as h: h.write(t)
        def fail(t): mark('.failed', t[-3000:]); return None, t[-3000:]
        if odd := strange(d): return fail(f'the folder of the program contains a link that leads out of it, a pipe or a device: {odd}')
        for f, text in (c.get('files') or {}).items():
            if f not in s.a['sources']: return fail(f'{f} is not a file that may be changed')
            sandbox.inside(f, d).write_text(text)
        for n, v in c['dims'].items():
            dim = s.a['dims'][n]
            if dim['stage'] == 'source' and v != s.default[n]:
                for f, old, new in dim['edits']:
                    t = (d/f).read_text()
                    if old not in t: return fail(f'{n}={v} does not fit: "{old[:60]}" is not in {f}')
                    (d/f).write_text(t.replace(old, new.replace('{}', dim.get('map', {}).get(v, v))))
        for f, old, new in patch:
            t = (d/f).read_text()
            if old not in t: return fail(f'the check with other sizes cannot be built: "{old}" is no longer in {f}')
            (d/f).write_text(t.replace(old, new))
        for f, own in s.a.get('add', {}).items(): (d/f).write_bytes((Path(s.a['_file']).parent/own).read_bytes())      # a program of the adapter, for example the main() of a library; no candidate can change it
        ro = [Path(p).parent for p in [s.f.get('glslang')] if p and not p.startswith('/usr')]+[p for p in [s.f.get('vulkan_headers')] if p and not p.startswith('/usr')]
        if any('$nvcc' in step for step in s.a['build']) and (n := s.f.get('nvcc')) and not n.startswith('/usr/'): ro.append(Path(n).resolve().parents[1])       # nvcc is a whole family: it wants its headers, libraries and cousins next to it
        for step in s.a['build']:
            r = sandbox.run(s.fill(step, c['dims'], cs), d, 180, 4000, ro=ro)
            if not r.ok: return fail((r.err or r.out)[:3000] or ('the build took too long' if r.timed_out else 'a build step failed without a message'))
        odd = strange(d)
        if odd: return fail(f'the build left something that is neither a file nor a folder inside it: {odd}')
        mark('.ok'); return d, ''
    # ---- running
    def once(s, c, case=0, cases=None, timeout=120):
        """One run: {'ms', 'cpu_ms', 'rss_mb'} and the output's path, or {'error'}"""
        cases = cases or s.a['cases']['tune']; b, why = s.build(c, case, cases)
        if not b: return {'error': why, 'stage': 'build'}
        d = s.dir/'runs'/f'{s.mark}-{s.runs:06d}'; shutil.copytree(b, d, ignore=shutil.ignore_patterns('.ok'), symlinks=True); s.dirs.append(d)       # a new folder: nothing of an earlier run is there
        while len(s.dirs) > 6: shutil.rmtree(s.dirs.pop(0), ignore_errors=True)
        out = d/s.a['output']; nonce = secrets.token_hex(16); env = {k: v for k, v in ((k, v.format(**c['dims'])) for k, v in s.a.get('env', {}).items()) if v}; s.runs += 1
        r = sandbox.run([paths.BUILD/'viour-clock', *s.fill(s.a['run'], c['dims'], cases[case])], d, timeout, 6000, tasks=4096, ro=[paths.BUILD/'viour-clock', *s.programs()], env=env, gpu=s.a.get('gpu', False), stdin=nonce+'\n')
        if not r.ok or not plain(out): return {'error': (r.err or r.out)[-800:] or ('it took too long' if r.timed_out else 'no output was written'), 'stage': 'run'}
        line = [x for x in r.out.splitlines() if x.startswith(nonce+' ')]
        if len(line) != 1: return {'error': 'the clock gave no result', 'stage': 'run'}
        return {**json.loads(line[0][len(nonce)+1:]), 'out': out, 'hash': sha(out)}
    def check(s, res, ref):
        """Is the output right? Judged by the adapter's criteria, with a program of our own."""
        k = (res['hash'], ref.name)
        if k in s.cmp: return s.cmp[k]
        h = sha(ref)
        if h == res['hash']: v = {'ok': True, 'identical': True}
        elif s.a['accept'].get('exact'): v = {'ok': False, 'identical': False}
        else:
            r = sandbox.run([paths.BUILD/'viour-imgcmp', ref, res['out']], res['out'].parent, 60, ro=[paths.BUILD/'viour-imgcmp', ref])
            try: j = json.loads(r.out)
            except ValueError: j = {'error': r.err[:200] or 'the picture could not be read'}
            a = s.a['accept']; ok = bool(j.get('same_size')) and 'error' not in j and j['psnr'] >= a['min_psnr'] and j['large_differences'] <= a['max_large_differences'] and abs(j['mean_shift']) <= a['max_mean_shift']; v = {'ok': ok, **j}
        s.cmp[k] = v; return v
    def verify_self(s):
        for f, h in SELF.items():
            if sha(Path(__file__).parent/f) != h: raise Tampered(f'{f} changed while judging')
        if apps.tree_hash(s.src) != s.src_hash: raise Tampered('the original application changed')
        m = json.loads((s.ref/'hashes.json').read_text())
        for n, h in m.items():
            if sha(s.ref/n) != h: raise Tampered(f'reference {n} changed')
    def prepare(s):
        """Reference outputs of the untouched program, for the tuning cases and the hidden ones."""
        c = {'dims': dict(s.default)}
        if (s.ref/'hashes.json').exists(): s.verify_self(); return
        m = {}
        for kind in ('tune', 'hidden'):
            for i in range(len(s.a['cases'][kind])):
                hs = set(); first = None
                for _ in range(2):
                    r = s.once(c, i, s.a['cases'][kind])
                    if 'error' in r: raise RuntimeError(f"the original program does not work here ({r['stage']}): {r['error'][:600]}")
                    hs.add(r['hash']); first = first or r
                n = f'{kind}{i}'+Path(s.a['output']).suffix; shutil.copy(r['out'], s.ref/n); os.chmod(s.ref/n, 0o400); m[n] = sha(s.ref/n)
                # Cycles is honest but not pedantic: two pixels may differ by one step. If two runs of the original pass for each other under the adapter's own limits, that is good enough; "exact" stays exact.
                if len(hs) > 1 and not s.check(first, s.ref/n)['ok']: raise RuntimeError('the original program gives other results in every run: it cannot be judged')
        (s.ref/'hashes.json').write_text(json.dumps(m)); os.chmod(s.ref/'hashes.json', 0o400)
    def ref_of(s, kind, i): return s.ref/(f'{kind}{i}'+Path(s.a['output']).suffix)
    def measure(s, c, case=0):
        """For the search: time of one correct run, or None and the reason."""
        r = s.once(c, case)
        if 'error' in r: return None, {'verdict': 'FAILED TO BUILD' if r['stage'] == 'build' else 'FAILED TO EXECUTE', 'why': r['error']}
        q = s.check(r, s.ref_of('tune', case))
        return (r['ms'], None) if q['ok'] else (None, {'verdict': 'REJECTED', 'why': 'wrong output', 'check': q})
    def judge(s, c, base=None, pairs=10, min_gain=0.01, until=None):
        """The authoritative verdict: all cases correct, then paired timing in random order against the base (the untouched program unless another one is given)."""
        s.verify_self(); base = base or {'dims': dict(s.default)}; ev = {'checks': []}; bad = [k for k, v in c['dims'].items() if k not in s.a['dims'] or v not in apps.space(s.a, s.f)[k]]
        if bad: return {'verdict': 'UNSUPPORTED', 'why': f'values that the adapter does not know: {bad}', **ev}
        try:
            for kind in ('tune', 'hidden'):
                for i in range(len(s.a['cases'][kind])):
                    r = s.once(c, i, s.a['cases'][kind])
                    if 'error' in r: return {'verdict': 'FAILED TO BUILD' if r['stage'] == 'build' else 'FAILED TO EXECUTE', 'why': r['error'][:1500], 'case': f'{kind}{i}', **ev}
                    q = s.check(r, s.ref_of(kind, i)); ev['checks'].append({'case': f'{kind}{i}', **q})
                    if not q['ok']: return {'verdict': 'REJECTED', 'why': f'the output of case {kind}{i} is not right', **ev}
            fresh = []       # nobody can have prepared for these: drawn now, and the original makes the references now
            for n in range(2 if s.a.get('random') else 0):
                rc = [draw(random.SystemRandom(), s.a['random'])]; r0 = s.once({'dims': dict(s.default)}, 0, rc)
                if 'error' in r0: raise RuntimeError('the original failed in the random case: '+r0['error'][:300])
                rf = s.ref/f'random{secrets.token_hex(4)}{Path(s.a["output"]).suffix}'; shutil.copy(r0['out'], rf); fresh.append((rc, rf)); r = s.once(c, 0, rc); q = s.check(r, rf) if 'out' in r else {'ok': False, 'error': r['error'][:500]}; ev['checks'].append({'case': f'random{n}', 'drawn': rc[0], **q})
                if not q['ok']: return {'verdict': 'REJECTED', 'why': 'the output of a case drawn at random is not right', **ev}
            ps = []
            for kind, i in [(k, i) for k in ('tune', 'hidden') for i in range(len(s.a['cases'][k]))]:
                P = []; n = -1; end = pairs if kind == 'tune' else 6
                while (n := n+1) < end:
                    o = [base, c]; f = s.r.random() < .5; v = [s.once(x, i, s.a['cases'][kind]) for x in (o[::-1] if f else o)]
                    if any('error' in x for x in v): return {'verdict': 'FAILED TO EXECUTE', 'why': 'it failed in a repeated run', **ev}
                    if not s.check(v[0 if f else 1], s.ref_of(kind, i))['ok']: return {'verdict': 'REJECTED', 'why': 'the output was wrong in a repeated run', **ev}
                    P.append(tuple(x['ms'] for x in (v[::-1] if f else v)))
                    if until and time.monotonic() > until and n+1 >= 6: break
                    if n+1 == end < SURE and doubt(P): end = SURE
                e, lo, hi = bootstrap_ratio(P); ps.append({'case': f'{kind}{i}', 'pairs': [[round(a, 2), round(b, 2)] for a, b in P], 'ratio': round(e, 4), 'low': round(lo, 4), 'high': round(hi, 4), 'verdict': decide(P, min_gain if kind == 'tune' else 0)})
            if fresh:        # the gain must be there in the cases that were never seen, too
                P = []; n = -1; end = pairs
                while (n := n+1) < end:
                    rc, rf = fresh[n % len(fresh)]; o = [base, c]; f = s.r.random() < .5; v = [s.once(x, 0, rc) for x in (o[::-1] if f else o)]
                    if any('error' in x for x in v): return {'verdict': 'FAILED TO EXECUTE', 'why': 'it failed in a repeated run', **ev}
                    if not s.check(v[0 if f else 1], rf)['ok']: return {'verdict': 'REJECTED', 'why': 'the output was wrong in a repeated run', **ev}
                    P.append(tuple(x['ms'] for x in (v[::-1] if f else v)))
                    if n+1 == end < SURE and doubt(P): end = SURE
                e, lo, hi = bootstrap_ratio(P); ps.append({'case': 'random', 'pairs': [[round(a, 2), round(b, 2)] for a, b in P], 'ratio': round(e, 4), 'low': round(lo, 4), 'high': round(hi, 4), 'verdict': decide(P, 0)})
                for _, rf in fresh: rf.unlink(missing_ok=True)
            s.verify_self(); ev['timing'] = ps; t = [p for p in ps if p['case'].startswith('tune')]; h = [p for p in ps if p['case'].startswith('hidden')]
            slow = [p['case'] for p in ps if p['verdict'] == 'slower' or p['ratio'] > 1.10]
            if slow: return {'verdict': 'REJECTED', 'why': 'slower: '+', '.join(slow), **ev}
            if all(p['verdict'] == 'faster' for p in t) and any(p['case'] == 'random' and p['verdict'] != 'faster' for p in ps): return {'verdict': 'INCONCLUSIVE', 'why': 'faster in the known case, but not clearly in the cases drawn at random', **ev}
            if all(p['verdict'] == 'faster' for p in t): return {'verdict': 'ACCEPTED', 'why': f"correct in all cases, time x{t[0]['ratio']} (95% {t[0]['low']} to {t[0]['high']})", 'speedup': round(1/t[0]['ratio'], 3), 'also_in_hidden': [p['verdict'] for p in h], **ev}
            return {'verdict': 'INCONCLUSIVE', 'why': 'correct, but the difference is inside the uncertainty', **ev}
        except sandbox.Unavailable as e: return {'verdict': 'UNSUPPORTED', 'why': str(e), **ev}
