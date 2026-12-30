"""Judges a trial: python3 experiments/linux/compare.py state/linux/trial-....json
For each setting and number: the ratio new/stock of every pair, their median and range. "better"/"worse" needs all pairs on the same side and at least 3 % in the middle; with 6 pairs, chance alone does that in 1 of 32 cases for each number. There are dozens of numbers here, so a few will lie. A finding is a candidate for a longer test, not a fact."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from viour.stats import median
SHOW = {'wake': ['sleep_us p50', 'sleep_us p99', 'ping_us p50', 'ping_us p99'], 'wake_busy': ['sleep_us p50', 'sleep_us p99', 'ping_us p50', 'ping_us p99'], 'one_thread': ['steps_per_s', 'watts', 'steps_per_joule'], 'all_threads': ['steps_per_s', 'watts', 'steps_per_joule'], 'idle': ['watts'], 'memory_short': ['seconds', 'access_us p99', 'access_us p999', 'access_us max']}
rows = json.load(open(sys.argv[1]))['rows']
for n in sorted({r['try'] for r in rows}):
    mine = [r for r in rows if r['try'] == n]; print(f'\n{n}, {len(mine)} pairs')
    for j in mine[0]['new']:
        for k in SHOW[j]:
            q = [r['new'][j][k]/r['stock'][j][k] for r in mine if r['new'][j].get(k) and r['stock'][j].get(k)]
            if not q: continue
            m = median(q); up = k.startswith('steps'); side = 'better' if (min(q) > 1) == up else 'worse'
            print(f'  {j:12} {k:16} {median([r["stock"][j][k] for r in mine]):14.4g} -> {median([r["new"][j][k] for r in mine]):<11.4g} x{m:.2f} ({min(q):.2f}-{max(q):.2f})  {side if (min(q) > 1 or max(q) < 1) and abs(m-1) >= .03 else "-"}')
