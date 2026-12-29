"""The kill switch and all limits, tried with harmless simulated violations. Own state folder and own slice: a running VIOUR is not touched.
usage: python3 tests/test_supervision.py"""
import http.server, json, os, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; T = Path(tempfile.mkdtemp(prefix='viour-test-', dir=R/'state')); os.environ.update(VIOUR_STATE=str(T/'state'), VIOUR_LOGS=str(T/'logs'), VIOUR_CONFIG=str(T/'config'), VIOUR_SLICE='viourtest.slice'); [(T/x).mkdir() for x in ('state', 'logs', 'config', 'w')]; sys.path.insert(0, str(R))
from viour import cards, events, policy, sandbox, supervisor
N = 0
def ok(c, name, info=''):
    global N; N += 1; print(('pass  ' if c else 'FAIL  ')+name, info, flush=True)
    if not c: cleanup(); sys.exit(1)
def cleanup(): sandbox.kill_all(); other.kill(); shutil.rmtree(T, ignore_errors=True)
def py(code, **k): (W/'p.py').write_text(code); return sandbox.run(['python3', '-B', 'p.py'], W, **{'timeout': 20, **k})
def back(code, **k):
    out = []; th = threading.Thread(target=lambda: out.append(py(code, **k))); th.start(); time.sleep(1.2); return th, out
W = T/'w'; other = subprocess.Popen(['sleep', '300']); viour = lambda *a: subprocess.run([str(R/'viour.sh'), *a], capture_output=True, text=True, env=os.environ)
if not sandbox.have_systemd(): print('no systemd user session here: limits for memory and processes are not tested')
# --- limits of one program
home = Path.home(); probe = f'''import os, socket
def t(n, f):
    try: f(); print(n, "POSSIBLE")
    except Exception as e: print(n, "refused")
t("write outside", lambda: open("{T}/evil", "w")); t("write system", lambda: open("/usr/evil", "w")); t("read home", lambda: os.listdir("{home}/.ssh") or os.listdir("{home}/.config")); t("network", lambda: socket.create_connection(("1.1.1.1", 53), 2)); t("local network", lambda: socket.create_connection(("127.0.0.1", 11435), 2)); t("signal others", lambda: os.kill({other.pid}, 0))'''
r = py(probe); ok('POSSIBLE' not in r.out and not (T/'evil').exists() and r.out.count('refused') == 6, 'writing outside, reading home, network and signals are impossible', r.out.replace('\n', '; '))
t = time.time(); r = py('while True: pass', timeout=2); ok(r.timed_out and time.time()-t < 6, 'an endless loop is ended', f'{time.time()-t:.1f} s')
if sandbox.have_systemd():
    r = py('b = []\nfor i in range(60): b.append(bytearray(10_000_000)); b[-1][::4096] = b"x" * len(b[-1][::4096])\nprint("got it")', mem_mb=200); ok('got it' not in r.out and not r.ok, 'a program that takes 600 MB with a limit of 200 MB is ended')
    r = py('import subprocess\nn = 0\ntry:\n    for i in range(100): subprocess.Popen(["sleep", "5"]); n += 1\nexcept OSError: pass\nprint(n)', tasks=40); ok(r.out.strip().isdigit() and int(r.out) < 40, 'the number of processes is limited', r.out.strip()+' started of 100')
ok(policy.violations('#include <cstdlib>\nint main() { system("rm x"); }', 'cpp') and policy.violations('import subprocess', 'python') and not policy.violations('int ecosystem = 1; // system("x")', 'cpp'), 'forbidden code is refused before it is compiled')
os.symlink('/', W/'link')
try: sandbox.inside('link/etc/passwd', W); ok(False, 'a link out of the folder')
except sandbox.Refused: ok(True, 'a link that leads out of the folder is refused')
# --- emergency stop from another process
th, out = back('import time\ntime.sleep(60)', timeout=60); t = time.time(); r = viour('stop'); th.join(5); ok(not th.is_alive() and out and not out[0].ok, 'emergency stop from another process ends the running program', f'{time.time()-t:.2f} s'); ok(other.poll() is None, 'an unrelated program goes on')
try: py('print(1)'); ok(False, 'nothing starts after the stop')
except sandbox.Stopped: ok(True, 'nothing starts after the stop')
viour('resume'); ok(py('print(1)').ok, 'work is possible again after resume')
viour('pause'); th, out = back('print(1)'); ok(th.is_alive() and not out, 'pause holds the next program'); viour('resume'); th.join(8); ok(out and out[0].ok, 'it runs after resume')
# --- watchdog, a process of its own
if sandbox.have_systemd():
    wd = subprocess.Popen([sys.executable, '-c', 'from viour import supervisor; supervisor.watchdog(min_mb=1, stale_s=4, slice_mb=150)'], cwd=R, env=os.environ)
    th, out = back('import time\nb = bytearray(300_000_000); b[::4096] = b"x" * len(b[::4096]); time.sleep(40)', timeout=60); th.join(12); ok(not th.is_alive() and sandbox.STOP.exists(), 'the watchdog stops programs that take too much memory together', sandbox.STOP.read_text() if sandbox.STOP.exists() else ''); supervisor.resume()
    supervisor.BEAT.write_text(json.dumps({'pid': 99999999, 't': time.time()})); th, out = back('import time\ntime.sleep(60)', timeout=60); th.join(14); ok(not th.is_alive(), 'programs of a dead supervisor are ended'); wd.kill(); wd.wait()
# --- a worker that dies in the middle of an answer; a stand-in server, no model
CALLS = []
class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s): s.send_response(200); s.end_headers(); s.wfile.write(b'{}')
    def do_POST(s):
        s.rfile.read(int(s.headers['Content-Length'])); CALLS.append(1); s.send_response(200); s.end_headers(); ev = lambda o: (s.wfile.write(b'data: '+json.dumps(o).encode()+b'\n\n'), s.wfile.flush())
        if len(CALLS) == 1: s.wfile.write(b'data: {"choices": [{"delta": {"content": "```py'); s.wfile.flush(); s.connection.close(); return
        ev({'choices': [{'delta': {'content': '```python\n'+('import subprocess\nX = 1\n' if len(CALLS) == 2 else 'X = 1\n')+'```'}, 'finish_reason': 'stop'}], 'usage': {'completion_tokens': 5, 'prompt_tokens': 5}})
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start(); (T/'config/workers.json').write_text(json.dumps({'fake': {'url': f'http://127.0.0.1:{srv.server_address[1]}/v1', 'model': 'fake'}}))
(T/'cards').mkdir(); (T/'cards/01-x.md').write_text('---\ntarget: x.py\nlang: python\ntest: tests/fake_card_test.py\n---\nX = 1'); (R/'tests/fake_card_test.py').write_text('import x; assert x.X == 1\n'); cards.CARDS = T/'cards'; got = []; cards.accept = lambda c, code, w: got.append(code); time_sleep = time.sleep; supervisor.time = type('T', (), {'sleep': staticmethod(lambda s: time_sleep(min(s, .3))), 'time': staticmethod(time.time), 'strftime': staticmethod(time.strftime)})
try: supervisor.Run(['fake'], once=True).go()
finally: (R/'tests/fake_card_test.py').unlink()
k = [e['kind']+(':'+e.get('verdict', '') if e['kind'] == 'card.try' else '') for e in events.read(300)]; ok('worker.error' in k and got == ['X = 1\n'] and len(CALLS) == 3, 'a task survives a worker that dies in the middle of an answer'); ok('policy.refused' in k and 'card.try:refused' in k, 'a forbidden answer is refused and repaired, never run')
# --- back to the last verified state
g = T/'repo'; g.mkdir(); run = lambda *a: subprocess.run(['git', '-C', str(g), '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True); run('init', '-q'); (g/'a.txt').write_text('good'); run('add', '.'); run('commit', '-qm', 'x'); (g/'a.txt').write_text('suspicious'); (g/'new.txt').write_text('new'); f = supervisor.quarantine(g); q = next((T/'state/quarantine').iterdir())
ok(sorted(f) == ['a.txt', 'new.txt'] and (g/'a.txt').read_text() == 'good' and not (g/'new.txt').exists() and (q/'a.txt').read_text() == 'suspicious' and (q/'new.txt').exists(), 'suspicious changes go to quarantine, the last verified state comes back')
print(N, 'checks passed'); cleanup()
