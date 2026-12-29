import statistics
import math
from math import ceil

def halve(candidates, measure, budget, rng, keep=0.5, start=1, clear=1.0):
    if not candidates:
        return {'ranking': [], 'samples': {}, 'dropped': [], 'used': 0}
    
    samples = {name: [] for name in candidates}
    rest = list(candidates)
    used = 0
    dropped = []
    rnd = 0
    
    while len(rest) > 1:
        count = start * 2 ** rnd
        if budget - used < len(rest) * count:
            break
        
        round_samples = []
        for _ in range(count):
            round_samples.extend(rest)
        rng.shuffle(round_samples)
        
        for name in round_samples:
            val = measure(name)
            samples[name].append(val)
            used += 1
        
        rest.sort(key=lambda n: statistics.median(samples[n]))
        best_name = rest[0]
        
        keep_count = max(1, ceil(len(rest) * keep))
        kept = set(rest[:keep_count])
        
        for name in rest[keep_count:]:
            name_median = statistics.median(samples[name])
            name_spread = 0.0
            if len(samples[name]) >= 2:
                name_min = min(samples[name])
                name_max = max(samples[name])
                name_spread = (name_max - name_min) / name_median
            best_spread = 0.0
            if len(samples[best_name]) >= 2:
                best_min = min(samples[best_name])
                best_max = max(samples[best_name])
                best_spread = (best_max - best_min) / statistics.median(samples[best_name])
            
            if name_median <= statistics.median(samples[best_name]) * (1 + clear * max(name_spread, best_spread)):
                kept.add(name)
        
        for name in rest:
            if name not in kept:
                dropped.append((rnd, name))
        
        rest = sorted(kept)
        rnd += 1
    
    if used == 0:
        ranking = rest
    else:
        ranking = sorted(rest, key=lambda n: statistics.median(samples[n]))
    
    return {
        'ranking': ranking,
        'samples': samples,
        'dropped': dropped,
        'used': used
    }

