#!/usr/bin/env python3
"""The same work at the same pace: on GNA, on one processor thread, and by nobody. energy.py NODE OUT.json [rounds] [seconds]
Reads the energy counters of the processor (root, through sudo -n). "none" wakes up as often and does nothing, so that the difference is the work and not the alarm clock."""
import json, statistics, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; NODE, OUT = sys.argv[1:3]; ROUNDS = int(sys.argv[3]) if len(sys.argv) > 3 else 4; SECS = int(sys.argv[4]) if len(sys.argv) > 4 else 10
RAPL = {(d/"name").read_text().strip(): d for d in Path("/sys/class/powercap").glob("intel-rapl:*")}; WANT = [n for n in ("package-0", "core", "uncore", "psys") if n in RAPL]
def joules(): return dict(zip(WANT, (int(x)/1e6 for x in subprocess.run(["sudo", "-n", "cat", *(str(RAPL[n]/"energy_uj") for n in WANT)], capture_output=True, text=True, check=True).stdout.split())))
WORK = {"small, 100 a second": ("512", "512", 100), "large, 40 a second": ("1536", "8192", 40)}
runs = []
for r in range(ROUNDS):
    for w, (i, o, rate) in WORK.items():
        order = ["none", "gna", "cpu"]; order = order[r % 3:]+order[:r % 3]
        for on in order:
            if (ROOT/"state/STOP").exists(): sys.exit("STOP file: stopped")
            time.sleep(1); a = joules(); t = time.monotonic()
            x = json.loads(subprocess.run([str(ROOT/"build/gnatest"), NODE, "affine", i, o, str(rate*SECS), "bits=8", "groups=8", "check=0", f"rate={rate}", f"on={on}"], capture_output=True, text=True, check=True).stdout.splitlines()[-1])
            b = joules(); s = time.monotonic()-t; runs.append({"work": w, "on": on, "ms": x["ms_median"], "seconds": round(s, 2), **{n: round((b[n]-a[n])/s, 3) for n in WANT}}); print(json.dumps(runs[-1]), flush=True)
res = {}
for w, (i, o, rate) in WORK.items():
    m = {on: {n: statistics.median(x[n] for x in runs if x["work"] == w and x["on"] == on) for n in WANT} for on in ("none", "gna", "cpu")}
    pair = {on: [round(x["package-0"]-y["package-0"], 3) for x, y in zip([z for z in runs if z["work"] == w and z["on"] == on], [z for z in runs if z["work"] == w and z["on"] == "none"])] for on in ("gna", "cpu")}
    res[w] = {"watts": m, "extra_package_watts_each_round": pair, "extra_mj_per_job": {k: round(1000*statistics.median(v)/rate, 2) for k, v in pair.items()}}
Path(OUT).write_text(json.dumps({"rounds": ROUNDS, "seconds": SECS, "runs": runs, "result": res}, indent=1)+"\n"); print(json.dumps(res, indent=1))
