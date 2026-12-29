"""The local interface: standard library only, bound to 127.0.0.1. Every request needs the secret of this session (a cookie set by the first link) and an own Host and Origin, so that web pages cannot reach it.
The page shows what is on disk and in the running job; closing it stops nothing."""
import http.server, json, os, re, secrets, shutil, socketserver, threading, time, urllib.parse, webbrowser
from pathlib import Path
from . import apps, cards, characterize, dory, events, jobs, machine, paths, refs, sandbox, sensors, supervisor
from .ledger import Ledger
UI = paths.ROOT/'ui'; UP = paths.STATE/'uploads'; TYPES = {'.html': 'text/html; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml'}; HW = {'t': 0, 'v': None}; LOCK = threading.Lock(); SETTINGS = paths.STATE/'ui.json'
def hardware(fresh=False):
    with LOCK:
        if fresh or not HW['v']: HW['v'] = jobs.hardware(); HW['t'] = time.time()
        return HW['v']
def settings():
    try: return json.loads(SETTINGS.read_text())
    except (OSError, ValueError): return {'app': '', 'refs': []}
def save(**k): j = {**settings(), **k}; SETTINGS.write_text(json.dumps(j)); return j
def live():
    m = {l.split(':')[0]: int(l.split()[1])//1024 for l in open('/proc/meminfo')}; t, i = machine.ticks(); return {'at': time.time(), 'ticks': [t, i], 'memory_free_mb': m['MemAvailable'], 'cpu_c': sensors.cpu_temperature(sensors.temperatures()), 'gpu': {**machine.nvidia(), **machine.drm()}}
def state(q):
    try: b = json.loads(supervisor.BEAT.read_text())
    except (OSError, ValueError): b = {}
    ids = jobs.every(); a = jobs.active() or (jobs.info(ids[0]) if ids else None); n = int(q.get('from', ['0'])[0]) if a and q.get('job', [''])[0] == a['id'] else 0
    if a: a['rows'] = jobs.rows(a['id'], 100000)[n:]; a['first'] = n
    c = {}
    for x in cards.every(): s = x.state; c[x.id] = {'status': s['status'], 'owner': s['owner'], 'tries': s['tries'], 'target': x.target}
    return {'stop': sandbox.STOP.read_text() if sandbox.STOP.exists() else None, 'paused': sandbox.PAUSE.exists(), 'job': a, 'supervisor': {'running': bool(b.get('pid')) and time.time()-b.get('t', 0) < 20, 'workers': b.get('workers', {})}, 'cards': c, 'events': events.read(40), 'live': live(), 'settings': settings()}
def results():
    out = []
    for f in sorted((paths.STATE/'results').glob('*/*/result.json'), key=lambda f: -f.stat().st_mtime)[:60]:
        try: r = json.loads(f.read_text())
        except ValueError: continue
        if r['label'].startswith('five-way'): continue
        out.append({'id': f'{f.parent.parent.name}/{f.parent.name}', **{k: r.get(k) for k in ('app', 'best_name', 'best', 'judgement', 'base_ms', 'at', 'used_s', 'budget_s', 'contaminated', 'ablation', 'patches', 'progress', 'failed', 'reasons', 'original', 'tested')}, 'optimized': (f.parent/'optimized').is_dir()})
    five = [json.loads(f.read_text()) for f in sorted((paths.STATE/'results').glob('*/*.fiveway.json'), key=lambda f: -f.stat().st_mtime)[:5]]; return {'results': out, 'fiveway': five}
def folder_of(i):
    d = sandbox.inside(paths.STATE/'results'/i, paths.STATE/'results')
    if not (d/'result.json').exists(): raise FileNotFoundError('no such result')
    return d
def launch(i, which):
    """Runs the optimised or the original program once in the sandbox and shows its output."""
    from . import harness
    d = folder_of(i); r = json.loads((d/'result.json').read_text()); a = next(x for x in apps.adapters() if x['id'] == r['app']); f = apps.facts(hardware()); h = harness.Harness(r['original'], a, f); c = json.loads((d/'candidate.json').read_text()) if which == 'optimized' else {'dims': dict(h.default)}; x = h.once(c)
    if 'error' in x: raise RuntimeError(x['error'])
    o = d/f"shown-{which}{Path(a['output']).suffix}"; o.unlink(missing_ok=True); shutil.copy(x['out'], o); return {'ms': x['ms'], 'cpu_ms': x['cpu_ms'], 'rss_mb': x['rss_mb'], 'file': o.name}
def restore(i):
    """The original was never changed; restoring means checking that and taking the optimised copy away."""
    d = folder_of(i); r = json.loads((d/'result.json').read_text()); same = apps.tree_hash(r['original']) == r['src_hash']; shutil.rmtree(d/'optimized', ignore_errors=True); events.emit('restore', app=r['app'], original_untouched=same); return {'original': r['original'], 'original_untouched': same}
def png_of(p):
    """Browsers cannot show PPM."""
    b = p.read_bytes()
    if b[:4] == b'\x89PNG': return b
    import struct, zlib
    t = re.match(rb'P6\s+(?:#[^\n]*\s+)?(\d+)\s+(\d+)\s+255\s', b)
    if not t: raise ValueError('picture format')
    w, h = int(t[1]), int(t[2]); px = b[t.end():]; raw = b''.join(b'\0'+px[y*w*3:(y+1)*w*3] for y in range(h)); k = lambda n, d: struct.pack('>I', len(d))+n+d+struct.pack('>I', zlib.crc32(n+d)); return b'\x89PNG\r\n\x1a\n'+k(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))+k(b'IDAT', zlib.compress(raw, 3))+k(b'IEND', b'')
def post(path, q, body):
    j = lambda: json.loads(body or b'{}')
    if path == '/api/stop': supervisor.stop('interface'); return {}
    if path == '/api/pause': supervisor.pause(); return {}
    if path == '/api/resume': supervisor.resume(); return {}
    if path == '/api/cancel': a = jobs.active(); a and jobs.cancel(a['id']); return {}
    if path == '/api/continue': return {'id': jobs.resume(re.fullmatch(r'[\w-]+', j()['id'])[0])}
    if path == '/api/job':
        s = j(); t = settings(); spec = {'type': s['type']}
        if s['type'] == 'characterize': spec['mode'] = s['mode'] if s['mode'] in characterize.MODES else 'quick'; only = [x for x in s.get('only') or [] if x in characterize.PHASES]; spec['only'] = only or None
        elif s['type'] in jobs.KINDS:
            if not t['app']: raise ValueError('Choose an application first.')
            spec.update(folder=t['app'], refs=t['refs'] if s.get('use_refs', True) else [], budget=max(20, min(3600, int(s.get('budget', 120)))), rounds=max(1, min(10, int(s.get('rounds', 3)))), worker=s.get('worker') or None, profile=bool(s.get('profile', True)), patches=bool(s.get('patches')))
        else: raise ValueError('unknown job')
        return {'id': jobs.start(spec)}
    if path == '/api/app':
        p = Path(j()['path']).expanduser().resolve()
        if not p.is_dir(): raise ValueError('That is not a folder.')
        save(app=str(p)); return apps.report(p)
    if path == '/api/ref/add':
        p = Path(j()['path']).expanduser().resolve()
        if not p.exists(): raise ValueError('That does not exist.')
        r = settings()['refs']; save(refs=r+[str(p)] if str(p) not in r else r); return look(p)
    if path == '/api/ref/remove': save(refs=[x for x in settings()['refs'] if x != j()['path']]); return {}
    if path == '/api/upload':          # one file of a drop: kind, group and relative path in the query; the body is the file
        g = re.sub(r'[^\w.-]', '_', q['group'][0])[:60].strip('.') or 'drop'; root = UP/('refs' if q['kind'][0] == 'ref' else 'apps')/g; root.mkdir(parents=True, exist_ok=True); f = sandbox.inside(q['path'][0], root); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(body); return {'root': str(root)}
    if path == '/api/launch': x = j(); return launch(x['id'], 'optimized' if x['which'] == 'optimized' else 'original')
    if path == '/api/restore': return restore(j()['id'])
    if path == '/api/hardware': return hardware(True)
    raise FileNotFoundError(path)
def look(p): r = refs.read(p); r['text'] = r['text'][:3000]; return r
def get(path, q):
    if path == '/api/state': return state(q)
    if path == '/api/hardware': hw = hardware(); return {'hardware': hw, 'profile': characterize.load(hw), 'seconds': characterize.MODES, 'phases': list(characterize.PHASES)}
    if path == '/api/app': a = settings()['app']; return apps.report(a) if a and Path(a).is_dir() else {}
    if path == '/api/refs': return [look(p) for p in settings()['refs'] if Path(p).exists()]
    if path == '/api/workers': return {k: {x: y for x, y in {**w.state(), 'note': w.note, 'model': w.model}.items() if x != 'raw'} for k, w in dory.workers().items()}
    if path == '/api/results': return results()
    if path == '/api/ledger': l = Ledger(); return {'counts': l.counts(), 'claims': [{k: c[k] for k in ('id', 'statement', 'kind', 'author', 'origin', 'state', 'created', 'license')}|{'why': c['history'][-1]['reason'], 'evidence': len(c['evidence'])} for c in l.find(limit=200)]}
    raise FileNotFoundError(path)
class H(http.server.BaseHTTPRequestHandler):
    key = ''; port = 0; protocol_version = 'HTTP/1.1'
    def log_message(s, *a): pass
    def send(s, code, body, type_='application/json', extra=()):
        if not isinstance(body, bytes): body = json.dumps(body, default=str).encode()
        s.send_response(code); s.send_header('Content-Type', type_); s.send_header('Content-Length', str(len(body))); s.send_header('Cache-Control', 'no-store'); s.send_header('X-Content-Type-Options', 'nosniff'); s.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'")
        for k, v in extra: s.send_header(k, v)
        s.end_headers(); s.wfile.write(body)
    def allowed(s, write):
        ok = {f'127.0.0.1:{s.port}', f'localhost:{s.port}'}
        if s.headers.get('Host') not in ok: return False
        o = s.headers.get('Origin')
        if (o and o not in {'http://'+x for x in ok}) or (write and s.headers.get('X-Viour') != '1'): return False
        c = re.search(r'viour=([\w-]+)', s.headers.get('Cookie') or ''); return bool(c) and secrets.compare_digest(c[1], s.key)
    def answer(s, f):
        try: s.send(200, f())
        except (FileNotFoundError, StopIteration) as e: s.send(404, {'error': str(e) or 'not found'})
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as e: s.send(400, {'error': str(e) or repr(e)})
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); q = urllib.parse.parse_qs(u.query)
        if u.path == '/' and secrets.compare_digest(q.get('key', [''])[0], s.key) and s.headers.get('Host') in (f'127.0.0.1:{s.port}', f'localhost:{s.port}'): return s.send(303, b'', extra=[('Location', '/'), ('Set-Cookie', f'viour={s.key}; HttpOnly; SameSite=Strict; Path=/')])
        if not s.allowed(False): return s.send(403, b'Open the address that `viour ui` prints.', 'text/plain')
        if u.path.startswith('/api/'):
            if u.path == '/api/picture':
                try: d = folder_of(q['id'][0]); f = sandbox.inside(re.fullmatch(r'shown-\w+\.\w+', q['file'][0])[0], d); return s.send(200, png_of(f), 'image/png')
                except (OSError, ValueError, KeyError, TypeError) as e: return s.send(404, {'error': str(e)})
            if u.path == '/api/report':
                from . import report; return s.send(200, report.everything(hardware()).encode(), 'text/markdown; charset=utf-8', [('Content-Disposition', 'attachment; filename="viour-report.md"')])
            return s.answer(lambda: get(u.path, q))
        try: f = sandbox.inside('index.html' if u.path == '/' else u.path.lstrip('/'), UI); return s.send(200, f.read_bytes(), TYPES[f.suffix])
        except (OSError, KeyError): s.send(404, b'not found', 'text/plain')
    def do_POST(s):
        n = int(s.headers.get('Content-Length') or 0)
        if not s.allowed(True) or n > 200_000_000: s.close_connection = True; return s.send(403, {'error': 'refused'})
        b = s.rfile.read(n); u = urllib.parse.urlsplit(s.path); s.answer(lambda: post(u.path, urllib.parse.parse_qs(u.query), b))
class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
def serve(port=8790, browser=True):
    f = paths.STATE/'ui.key'; H.key = f.read_text() if f.exists() else secrets.token_urlsafe(24)
    if not f.exists(): f.touch(0o600); f.write_text(H.key)
    try: h = S(('127.0.0.1', port), H)
    except OSError: h = S(('127.0.0.1', 0), H)
    H.port = h.server_address[1]; url = f'http://127.0.0.1:{H.port}/?key={H.key}'; print('VIOUR:', url, flush=True); browser and threading.Timer(.4, webbrowser.open, [url]).start()
    try: h.serve_forever()
    except KeyboardInterrupt: pass
