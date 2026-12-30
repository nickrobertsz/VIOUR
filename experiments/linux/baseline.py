"""Measures the system as it is, in rounds, and writes the active settings beside the numbers. Changes no setting; reads one existing file; needs no administrator rights.
Benchmarks first. Religious beliefs about performance later.
Start it inside VIOUR's slice, so that the emergency stop reaches it: systemd-run --user --scope --slice=viour.slice -p MemoryMax=4G python3 ...
python3 experiments/linux/baseline.py BIG_FILE [--rounds 5] [--name stock]        results: state/linux/NAME-TIME.json"""
import argparse, json, os, platform, random, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(R))
from viour import knobs, kernelstat, sandbox, sensors
from viour.stats import median
KNOBS = ['sys/devices/system/cpu/cpu0/cpufreq/scaling_driver', 'sys/devices/system/cpu/cpu*/cpufreq/scaling_governor', 'sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference', 'sys/devices/system/cpu/intel_pstate/*', 'sys/firmware/acpi/platform_profile', 'sys/kernel/sched_ext/state', 'sys/kernel/mm/transparent_hugepage/*', 'sys/kernel/mm/lru_gen/*', 'sys/block/nvme*/queue/scheduler', 'sys/block/nvme*/queue/read_ahead_kb', *(f'proc/sys/vm/{k}' for k in ('swappiness', 'page-cluster', 'watermark_scale_factor', 'watermark_boost_factor', 'min_free_kbytes', 'vfs_cache_pressure', 'dirty_ratio', 'dirty_background_ratio', 'dirty_bytes', 'dirty_background_bytes', 'overcommit_memory', 'compaction_proactiveness', 'max_map_count')), 'proc/sys/kernel/sched_*', 'proc/sys/kernel/split_lock_mitigate']
def make_jobs(file):
    """Name -> function that measures once and returns a dict of numbers."""
    exe = R/'build/linux-probe'
    subprocess.run(['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-Wno-misleading-indentation', '-pthread', '-I', R/'native/src', '-o', exe, Path(__file__).with_name('probe.cpp')], check=True)
    n = os.cpu_count(); limit = ['systemd-run', '--user', '--scope', f'--slice={sandbox.SLICE}', '--quiet', '--collect', '-p', 'MemoryMax=700M', '-p', 'MemorySwapMax=3G']
    run = lambda *c, pre=(): json.loads(subprocess.run([*pre, exe, *map(str, c)], check=True, capture_output=True, text=True, timeout=20).stdout)
    # 700 MB of memory for 1000 MB of work: the kernel has to swap, and only this program suffers.
    # Swap needs generous room. With 700 MB the kernel shot the probe, which was correct, legal and very rude.
    def busy():
        load = subprocess.Popen([exe, 'load', str(n), '6'], stdout=subprocess.DEVNULL)
        try: time.sleep(.5); return run('wake', 2000, 1000)
        finally: load.kill(); load.wait()
    def energy(threads):
        e, t = sensors.energy_uj(), time.monotonic(); r = run('load', threads, 3); w = sensors.power_w(e, sensors.energy_uj(), time.monotonic()-t); w = {k: v for k, v in w.items() if 'package' in k}
        r['steps_per_s'] = r['steps']/r['seconds']; r['watts'] = sum(w.values()) if w else None; r['steps_per_joule'] = r['steps_per_s']/r['watts'] if r['watts'] else None; return r
    def idle():
        e, t = sensors.energy_uj(), time.monotonic(); time.sleep(5); w = sensors.power_w(e, sensors.energy_uj(), time.monotonic()-t); w = [v for k, v in w.items() if 'package' in k]; return {'watts': sum(w) if w else None}
    return {'idle': idle, 'wake': lambda: run('wake', 2000, 1000), 'wake_busy': busy, 'one_thread': lambda: energy(1), 'all_threads': lambda: energy(n), 'read_4k_1': lambda: run('read', file, 4000, 4096, 1), 'read_4k_16': lambda: run('read', file, 32000, 4096, 16), 'read_1m_4': lambda: run('read', file, 1000, 1 << 20, 4), 'memory_short': lambda: run('touch', 1000, 1, pre=limit)}
def look(): return knobs.read(KNOBS)
def flat(result):
    """One level of names: {'read_us': {'p50': 1}} -> {'read_us p50': 1}"""
    o = {}
    for k, v in result.items():
        for k2, v2 in (v.items() if isinstance(v, dict) else [('', v)]):
            if v2 is not None and k2 != 'n': o[f'{k} {k2}'.strip()] = v2
    return o
def main():
    p = argparse.ArgumentParser(); p.add_argument('file', type=Path); p.add_argument('--rounds', type=int, default=5); p.add_argument('--name', default='stock'); a = p.parse_args(); out = R/'state/linux'; out.mkdir(parents=True, exist_ok=True); n = os.cpu_count(); jobs = make_jobs(a.file)
    before = look(); rows = []; r = random.Random(1)
    for i in range(a.rounds):
        order = list(jobs); r.shuffle(order)
        for j in order:
            if sandbox.STOP.exists(): sys.exit('stopped: state/STOP exists. The red button is not a suggestion.')
            s = kernelstat.vmstat(), kernelstat.pressure(); t = time.time(); v = jobs[j](); c = kernelstat.change(s[0], kernelstat.vmstat()); rows.append({'round': i, 'job': j, 't': t, 'cpu_c': sensors.cpu_temperature(sensors.temperatures()), 'load': os.getloadavg()[0], 'swapped_in': c.get('pswpin'), 'swapped_out': c.get('pswpout'), 'pressure_us': kernelstat.change(s[1], kernelstat.pressure()), 'result': v}); time.sleep(1)
        print('round', i+1, 'of', a.rounds, flush=True)
    changed = knobs.differ(before, look()); f = out/f'{a.name}-{time.strftime("%Y%m%d-%H%M%S")}.json'
    f.write_text(json.dumps({'kernel': platform.release(), 'machine': platform.machine(), 'cpus': n, 'settings': before, 'settings_changed_meanwhile': changed, 'rows': rows}, indent=1))
    all = {}
    for x in rows:
        for k, v in flat(x['result']).items():
            if k != 'steps' and (k != 'seconds' or x['job'] == 'memory_short'): all.setdefault(f'{x["job"]} {k}', []).append(v)
    for k, v in all.items(): print(f'{k:28} {median(v):14.2f}   {min(v):.2f} .. {max(v):.2f}')
    print('settings changed meanwhile:', changed or 'none'); print(f.relative_to(R))
if __name__ == '__main__': main()
