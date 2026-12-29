"""Runs a shader on the software or real device with small data and compares with a Python model."""
import array, json, os, subprocess, sys
def run(spv, a, n, iters, mask, stride=1):
    open('a.bin', 'wb').write(array.array('I', [x for v in a for x in v]).tobytes()); r = subprocess.run([os.path.join(os.environ.get('VIOUR_BUILD', ''), 'viour-shrun'), spv, 'a.bin', 'o.bin', str(n * 4), str(n), str(iters), str(mask), str(stride)], capture_output=True, text=True)
    if r.returncode: raise SystemExit('the shader did not run: '+r.stderr[-600:])
    o = array.array('I'); o.frombytes(open('o.bin', 'rb').read()); return list(o)
def data(n):
    s = 12345; v = []
    for _ in range(n * 4): s = (s * 1664525 + 1013904223) & 0xffffffff; v.append(s)
    return [v[i:i+4] for i in range(0, n * 4, 4)]
def same(got, want, tol=0):
    for i, (g, w) in enumerate(zip(got, want)):
        if abs(g - w) > tol: raise SystemExit(f'element {i}: got {g}, expected {w}')
