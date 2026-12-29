import sys; sys.path.insert(0, "tests/cards")
from shader_check import *
M = 0xffffffff; n = 200; a = data(256)
def f(x):
    for _ in range(9): x = (x * 1664525 + 1013904223) & M; x ^= x >> 13
    return x
same(run(sys.argv[1], a, n, 9, 255), [f(a[i][0]) for i in range(n)])
