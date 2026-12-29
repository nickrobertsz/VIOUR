import sys; sys.path.insert(0, "tests/cards")
from shader_check import *
M = 0xffffffff; n = 200; a = data(256)
def f(v):
    x = [(c & 1023) / 1024 for c in v]
    for _ in range(3): x = [c * 0.75 + 0.125 for c in x]
    return int(sum(x) * 1024)
same(run(sys.argv[1], a, n, 3, 255), [f(a[i]) for i in range(n)], 1)
