Use ONE loop, not nested loops: 
rest = list(candidates); rnd = 0
while len(rest) > 1:
    count = start * 2 ** rnd
    if budget - used < len(rest) * count: break
    measure one round; sort rest by median; best = rest[0]
    keep = the first max(1, ceil(len(rest) * keep)) of the sorted list, plus every other one that is too close to call
    append (rnd, name) to dropped for each candidate that is not kept; rest = the kept ones in sorted order; rnd += 1
Sort BEFORE cutting the list. At the end return the ranking sorted by median (when nothing was measured: the list as it is). 'samples' holds only names, each with its list; it is a new dict made from all candidates at the start.
