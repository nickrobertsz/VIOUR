"""Talks to viour-bench. One process for a whole run; when it dies (a driver crash) the request counts as failed and a new one is started."""
import json, os, select, subprocess, time
from pathlib import Path
from . import paths
class Dead(RuntimeError): pass
class Bench:
    def __init__(s, exe=None, log=None): s.exe = str(exe or os.environ.get('VIOUR_BENCH') or paths.BUILD/'viour-bench'); s.p = None; s.log = log; s.crashes = 0; s.buf = b''
    def start(s):
        if not Path(s.exe).exists(): raise Dead(f'{s.exe} is missing: build it first (see README)')
        s.buf = b''; s.p = subprocess.Popen([s.exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL if not os.environ.get('VIOUR_DEBUG') else None)
    def ask(s, op, timeout=60, **k):
        """The answer as a dict. {'ok': False, 'unsupported': ...} is an answer too."""
        if not s.p or s.p.poll() is not None: s.start()
        q = {'op': op, **k}
        try: s.p.stdin.write((json.dumps(q)+'\n').encode()); s.p.stdin.flush(); a = json.loads(s.line(timeout))
        except (OSError, ValueError, Dead) as e:
            s.close(True); s.crashes += 1; a = {'ok': False, 'error': f'the benchmark program ended: {e}'}
            if s.crashes > 8: raise Dead('the benchmark program crashed too often')
        if s.log: s.log(q, a)
        return a
    def line(s, timeout):
        end = time.monotonic()+timeout; fd = s.p.stdout.fileno()
        while b'\n' not in s.buf:
            r, _, _ = select.select([fd], [], [], max(0, end-time.monotonic()))
            if not r: raise Dead(f'no answer in {timeout} s')
            d = os.read(fd, 1 << 16)
            if not d: raise Dead(f'exit code {s.p.wait()}')
            s.buf += d
        l, s.buf = s.buf.split(b'\n', 1); return l
    def close(s, hard=False):
        if not s.p: return
        try:
            if hard: s.p.kill()
            else: s.p.stdin.write(b'{"op":"quit"}\n'); s.p.stdin.close()
            s.p.wait(5)
        except (OSError, subprocess.TimeoutExpired): s.p.kill(); s.p.wait()
        s.p = None
    def __enter__(s): return s
    def __exit__(s, *a): s.close()
