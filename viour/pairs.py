"""When to believe a paired comparison. Looking after every pair and stopping at the first "clear" answer finds differences that are not there: in a simulation of equal programs that rule was wrong in 29 % of the cases. So there are only a few fixed looks, and at each one nearly all pairs must agree as well (experiments/pairs_rule.py)."""
from .stats import verdict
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
