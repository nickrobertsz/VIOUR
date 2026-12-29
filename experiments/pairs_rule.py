#!/usr/bin/env python3
"""How often does a stopping rule find a difference between equal programs, and how often does it find a real one of 5 % or 2 %? Synthetic noise: 3 % spread and now and then a disturbance of up to 10 %."""
import random, sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); from viour.pairs import decide, look; from viour.stats import verdict
r = random.Random(5); noise = lambda: 1+r.gauss(0, .03)+(.1*r.random() if r.random() < .15 else 0)
def trial(eff, rule, last):
    P = []
    while len(P) < last:
        P.append((noise(), noise()*eff)); v = 'inconclusive'
        if rule == 'every pair': v = verdict(P) if len(P) >= 3 else v
        elif look(len(P)): v = decide(P)
        if v != 'inconclusive': return v
    return v
N = int(sys.argv[1]) if len(sys.argv) > 1 else 400
for rule, last in (('every pair', 7), ('every pair', 15), ('fixed looks', 6), ('fixed looks', 10), ('fixed looks', 15), ('fixed looks', 21)):
    print(f'{rule:12} up to {last:2} pairs: equal programs called different {sum(trial(1, rule, last) != "inconclusive" for _ in range(N))/N:.1%}, a gain of 5% found {sum(trial(.95, rule, last) == "faster" for _ in range(N))/N:.0%}, of 2% {sum(trial(.98, rule, last) == "faster" for _ in range(N))/N:.0%}')
