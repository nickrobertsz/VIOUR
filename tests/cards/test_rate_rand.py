import sys; sys.path.insert(0, "tests/cards")
from shader_check import *
M = 0xffffffff; n = 200; a = data(256)
def f(i):
    s = [i] * 4
    for k in range(5): s = [c ^ d for c, d in zip(s, a[(s[0] * 1664525 + s[1] + k * 1013904223) & 255])]
    return s[0] ^ s[1] ^ s[2] ^ s[3]
same(run(sys.argv[1], a, n, 5, 255), [f(i) for i in range(n)])
