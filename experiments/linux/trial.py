"""Tries system settings for a few seconds each and puts them back. The owner allowed this on 2026-12-30 for CPU schedulers, power profile and swap.
sudo is needed for schedulers and swap settings (sudo -n: it never asks, it only fails).
python3 experiments/linux/trial.py BIG_FILE [--rounds 5] [--only scx_bpfland,...]

How it goes back: every change is one systemd service. It makes the change, waits, and its ExecStopPost undoes the change, whether the service is stopped, killed or out of time. So the way back belongs to process 1 and not to this program, which may be shot at any moment. (The first version had a separate timer. Codex found four ways to break it.)
Nothing is written to a configuration file, so a restart forgets everything."""
import argparse, fcntl, json, os, platform, random, signal, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from baseline import R, flat, look, make_jobs
from viour import kernelstat, knobs, sandbox
GUARD = 60; BUDGET = 35         # seconds until systemd undoes a change; seconds after which no new measurement may begin (one takes 20 at most)
SCX = Path('/sys/kernel/sched_ext/state'); VM = Path('/proc/sys/vm')
def sudo(*c, check=True): return subprocess.run(['sudo', '-n', *map(str, c)], check=check, capture_output=True, text=True, timeout=30)
def until(f, what, seconds=10):
    t = time.monotonic()
    while not f():
        if time.monotonic()-t > seconds: raise RuntimeError(what)
        time.sleep(.1)
def service(unit, *props, run): sudo('systemd-run', '--quiet', '--collect', f'--unit={unit}', '-p', f'RuntimeMaxSec={GUARD}', '-p', 'TimeoutStopSec=5', '-p', 'OOMScoreAdjust=-900', *(x for q in props for x in ('-p', q)), *run)
def gone(unit): return sudo('systemctl', 'show', '-P', 'LoadState', unit, check=False).stdout.strip() == 'not-found'
def end(unit): sudo('systemctl', 'stop', unit, check=False); until(lambda: gone(unit), f'{unit} does not end')
def scx(): return SCX.read_text().strip()           # an unreadable file is an error, not "disabled": hope is not a state
def profile(): return subprocess.run(['powerprofilesctl', 'get'], check=True, capture_output=True, text=True, timeout=10).stdout.strip()
def room():
    m = kernelstat.meminfo()
    if m['MemAvailable'] < 3e6 or m['SwapFree'] < 6e6: raise RuntimeError('not enough free memory for experiments')      # the way home goes through SSH, and SSH likes memory
class Scheduler:
    """A sched_ext scheduler. When its service ends, for whatever reason, the kernel goes back to its own scheduler: the one part of this file that was designed by adults."""
    jobs = ('wake', 'wake_busy', 'one_thread', 'all_threads')
    def __init__(s, unit, program): s.unit = unit; s.program = program
    def on(s): service(s.unit, 'KillSignal=SIGINT', run=[f'/usr/bin/{s.program}']); until(lambda: scx() == 'enabled', f'{s.program} did not start')
    def off(s): end(s.unit); until(lambda: scx() == 'disabled', 'the scheduler is still there')
    def held(s): return scx() == 'enabled' and not gone(s.unit)
class Sysctl:
    """Values in /proc/sys/vm."""
    jobs = ('memory_short',)
    def __init__(s, unit, **v): s.unit = unit; s.new = {k: str(x) for k, x in v.items()}; s.old = {k: (VM/k).read_text().strip() for k in v}
    def now(s): return {k: (VM/k).read_text().strip() for k in s.new}
    def on(s):
        if s.old == s.new: raise RuntimeError(f'{s.new} is what the system has already')
        w = lambda d: ' '.join(f'vm.{k}={int(v)}' for k, v in d.items())
        good = ' && '.join(f'grep -qxF {int(v)} {VM/k}' for k, v in s.old.items())      # trust, but grep
        back = f'for i in 1 2 3 4 5; do /usr/sbin/sysctl -w {w(s.old)} && {good} && exit 0; sleep 1; done; exit 1'
        service(s.unit, 'Type=exec', 'TimeoutStopSec=15', f'ExecStopPost=/usr/bin/sh -c "{back}"', run=['/usr/bin/sh', '-c', f'/usr/sbin/sysctl -w {w(s.new)} && exec sleep {GUARD*2}']); until(lambda: s.now() == s.new, 'the setting was not accepted')
    def off(s):
        end(s.unit)
        if s.now() != s.old: sudo('sysctl', '-w', *(f'vm.{k}={v}' for k, v in s.old.items()))
        if s.now() != s.old: raise RuntimeError('a setting did not go back')
    def held(s): return s.now() == s.new and not gone(s.unit)
class Profile:
    """Power profile, held by a process: when that process ends, the profile service takes it back. 'balanced' cannot be held, only set for good, so it is not tried. Commitment issues, but documented ones."""
    jobs = ('idle', 'one_thread', 'all_threads', 'wake')
    def __init__(s, unit, name): s.name = name; s.p = None; s.old = profile()
    def on(s): s.p = subprocess.Popen(['powerprofilesctl', 'launch', '-p', s.name, '-r', 'measurement', 'sleep', str(GUARD)]); until(lambda: profile() == s.name, f'profile {s.name} was not accepted')
    def off(s):
        if s.p: s.p.terminate(); s.p.wait(10); s.p = None
        until(lambda: profile() == s.old, 'the power profile did not go back')
    def held(s): return profile() == s.name
TRIES = {'scx_bpfland': lambda u: Scheduler(u, 'scx_bpfland'), 'scx_lavd': lambda u: Scheduler(u, 'scx_lavd'), 'power-saver': lambda u: Profile(u, 'power-saver'), 'swappiness_180': lambda u: Sysctl(u, swappiness=180), 'swappiness_60': lambda u: Sysctl(u, swappiness=60), 'page_cluster_3': lambda u: Sysctl(u, **{'page-cluster': 3})}
def main():
    p = argparse.ArgumentParser(); p.add_argument('file', type=Path); p.add_argument('--rounds', type=int, default=5); p.add_argument('--only', default=','.join(TRIES)); a = p.parse_args(); names = a.only.split(',')
    if set(names)-set(TRIES): p.error(f'known: {", ".join(TRIES)}')
    signal.signal(signal.SIGTERM, lambda *_: sys.exit('terminated'))        # so that `finally` gets its chance
    if scx() != 'disabled': sys.exit('another sched_ext scheduler is running; hands off')
    old = sudo('systemctl', 'list-units', '--all', '--plain', '--no-legend', 'viour-trial-*').stdout.strip()
    if old: sys.exit(f'an earlier trial is still cleaning up after itself, wait a minute: {old}')
    out = R/'state/linux'; out.mkdir(parents=True, exist_ok=True); lock = open(out/'.trial.lock', 'w'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); base = profile()
    f = out/f'trial-{time.strftime("%Y%m%d-%H%M%S")}.json'; jobs = make_jobs(a.file); before = look(); rows = []; r = random.Random(1)
    def save(): f.write_text(json.dumps({'kernel': platform.release(), 'settings': before, 'settings_not_back': knobs.differ(before, look()), 'rows': rows}, indent=1))
    try:
        for i in range(a.rounds):
            for n in r.sample(names, len(names)):
                unit = f'viour-trial-{os.getpid()}-{len(rows)}.service'; t = TRIES[n](unit); order = r.sample(t.jobs, len(t.jobs)); first = i % 2 == names.index(n) % 2; pair = {}
                for new in (first, not first):          # both orders equally often; the same rest before both sides
                    if sandbox.STOP.exists(): sys.exit('stopped')
                    room(); t0 = time.monotonic(); res = {}
                    try:
                        if new: t.on()
                        time.sleep(3)
                        for j in order:
                            if time.monotonic()-t0 > BUDGET: raise RuntimeError('too slow: the guard would end the change in the middle of a measurement')
                            res[j] = flat(jobs[j]())
                        if new and not t.held(): raise RuntimeError(f'{n} was gone before the measurement ended')
                    finally:
                        if new: t.off()
                    pair[new] = res; left = knobs.differ(before, look())
                    if left or scx() != 'disabled' or profile() != base: raise RuntimeError(f'not the stock system: {left}')
                    time.sleep(3)
                rows.append({'round': i, 'try': n, 'new_first': first, 'stock': pair[False], 'new': pair[True]})
            save(); print('round', i+1, 'of', a.rounds, flush=True)
    finally: save()
    print(f.relative_to(R))
if __name__ == '__main__': main()
