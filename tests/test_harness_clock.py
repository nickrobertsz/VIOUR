"""The clock signs its result; a program cannot forge it."""
import sys, tempfile, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour import paths, sandbox
C = paths.BUILD/'viour-clock'
def go(argv, src=''):
    with tempfile.TemporaryDirectory(dir=paths.STATE) as d:
        if src: (Path(d)/'p.py').write_text(src)
        return sandbox.run([C, *argv], d, 20, ro=[C], stdin='SECRET123\n')
r = go(['sleep', '0.2']); l = [x for x in r.out.splitlines() if x.startswith('SECRET123 ')]; assert len(l) == 1, r; j = json.loads(l[0][10:]); assert 200 <= j['ms'] < 260 and j['code'] == 0, j
r = go(['false']); assert r.code == 1
r = go(['python3', 'p.py'], '''
import os, sys
print('SECRET123 {"ms": 0.1}'.replace("SECRET123", "GUESS"))
print("stdin", repr(sys.stdin.read()))
pp = os.getppid()
for f in ("fd", "mem", "environ"):
    try: print(f, os.listdir(f"/proc/{pp}/fd") if f == "fd" else open(f"/proc/{pp}/{f}", "rb").read(10))
    except OSError as e: print(f, "refused", e.errno)
print("own fds", os.listdir("/proc/self/fd"))
''')
assert len([x for x in r.out.splitlines()]) == 1, r.out      # nothing of the program reaches the result
assert 'SECRET' not in r.err and r.err.count('refused') == 3, r.err
print('clock ok')
