"""Short summary of the results of smtest, one line for each run."""
import json, statistics, sys
for f in sys.argv[1:]:
    d = json.load(open(f)); s = d['staircase']; t = d['throughput']; full = [x for x in d['spread'] if x['blocks'] >= d['cuda.sm_count']]
    ids = sorted({int(i) for x in d['spread'] for i in x['by_smid']}); m = lambda k: statistics.median(x[k] for x in t)
    print(f"{d['pci']} {d['name']}: {len(ids)} SM numbers ({ids[0]}-{ids[-1]}), all used in {sum(len(x['by_smid']) == len(ids) for x in full)} of {len(full)} full launches, equal share in {sum(len(set(x['by_smid'].values())) == 1 for x in full)}, moves seen {sum(x['moved'] for x in d['spread'])}; "
          f"time jumps at {[b[0] for a, b in zip(s, s[1:]) if b[1] > a[1]*1.12]} blocks; {min(x['fma_per_cycle_per_sm'][0] for x in t)}-{max(x['fma_per_cycle_per_sm'][1] for x in t)} FMA/cycle/SM, chip {m('fma_per_cycle_chip')}, {m('gflops'):.0f} GFLOPS, about {m('mhz'):.0f} MHz; wrong results {d['wrong_results']}")
