import sys; sys.path.insert(0, "tests/cards")
from shader_check import *
M = 0xffffffff; n = 200; a = data(256)
def f(i, st):
    s = [0] * 4
    for k in range(5): s = [c ^ ((d + k) & M) for c, d in zip(s, a[(i * 5 + k * st) & 255])]
    return s[0] ^ s[1] ^ s[2] ^ s[3]
for st in (1, 3): same(run(sys.argv[1], a, n, 5, 255, st), [f(i, st) for i in range(n)])
