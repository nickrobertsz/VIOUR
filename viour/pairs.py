"""When to believe a paired comparison. Looking after every pair and stopping at the first "clear" answer finds differences that are not there: in a simulation of equal programs that rule was wrong in 29 % of the cases. So there are only a few fixed looks, and at each one nearly all pairs must agree as well (experiments/pairs_rule.py)."""
import random
from .stats import median, verdict
NEED = {6: 6, 10: 9, 15: 13, 21: 17}      # pairs -> how many must point the same way
LOOKS = tuple(NEED)
def need(n):
    if n in NEED: return NEED[n]
    k = next((a for a in sorted(NEED, reverse=True) if a < n), None); return None if k is None else NEED[k]+n-k       # between two looks: as strict as if every further pair had to agree
def decide(pairs, min_gain=0.0):
    """'faster', 'slower' or 'inconclusive'."""
    n = need(len(pairs))
    if n is None: return 'inconclusive'
    v = verdict(pairs, min_gain); same = sum(c < b for b, c in pairs) if v == 'faster' else sum(c > b for b, c in pairs); return v if v != 'inconclusive' and same >= n else 'inconclusive'
def look(n): return n in NEED

def groups(pairs, size=2): return [pairs[i:i+size] for i in range(0, len(pairs), size)]
def decide_blocks(pairs, min_gain=0.0, size=2):
    """As decide(), for pairs of which each `size` come from one process. Pairs of one process are not independent (whatever is wrong with a process is wrong with all its pairs), so the blocks must agree as well: all of them up to 4, one may differ from 5 on."""
    v = decide(pairs, min_gain)
    if v == 'inconclusive': return v
    m = [median([c/b for b, c in g]) for g in groups(pairs, size)]; same = sum(x < 1 for x in m) if v == 'faster' else sum(x > 1 for x in m); return v if len(m) >= 3 and same >= len(m)-(len(m) > 4) else 'inconclusive'
def block_interval(blocks, rounds=2000, seed=0):
    """Median of the ratios with a 95 % interval that draws whole blocks first, then pairs inside them."""
    r = random.Random(seed); q = [[c/b for b, c in g] for g in blocks if g]; est = median([x for g in q for x in g]); out = []
    for _ in range(rounds): out.append(median([x for g in (r.choice(q) for _ in q) for x in (r.choice(g) for _ in g)]))
    out.sort(); return est, out[int(rounds*.025)], out[int(rounds*.975)-1]
