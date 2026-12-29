"""Everything that must not disturb a measurement, and the record of what disturbed it anyway."""
import contextlib, fcntl, glob, json, os, subprocess, threading, time
from pathlib import Path
from . import events, paths, sandbox
from .sensors import cpu_temperature, energy_uj, power_w, temperatures
FLAG = paths.STATE/'MEASURING'
def measuring():
    """Does a measurement run? A marker whose process has died (kill, power cut) is cleared."""
    try: pid = int(FLAG.read_text() or 0)
    except FileNotFoundError: return False
    except ValueError: return True       # being written at this moment
    if pid and Path(f'/proc/{pid}').exists(): return True
    if pid: FLAG.unlink(missing_ok=True)
    return not pid
def local(): 
    try: return json.loads((paths.CONFIG/'local.json').read_text())
    except (OSError, ValueError): return {}
def ticks():
    v = list(map(int, Path('/proc/stat').read_text().split('\n', 1)[0].split()[1:9])); return sum(v), v[3]+v[4]
def slice_dir():
    """The control group of all sandboxed programs, or None without systemd."""
    try: g = next(l[3:] for l in Path('/proc/self/cgroup').read_text().split('\n') if l.startswith('0::'))
    except (OSError, StopIteration): return None
    u = f'user@{os.getuid()}.service'
    return Path('/sys/fs/cgroup')/f'user.slice/user-{os.getuid()}.slice/{u}'/sandbox.SLICE if u in g or sandbox.have_systemd() else None
def slice_ticks():
    """CPU time of everything that ran in the sandbox, also of programs that have ended. Their time does not reach our own process."""
    d = slice_dir()
    try: return next(int(l.split()[1]) for l in (d/'cpu.stat').read_text().split('\n') if l.startswith('usage_usec'))*os.sysconf('SC_CLK_TCK')/1e6
    except (OSError, TypeError, StopIteration): return 0
def tree_ticks(pid):
    """CPU time of a process, its children and the sandbox, so that only OTHER programs count as a disturbance. Tests of the supervisor also run in the sandbox and are not seen as a disturbance."""
    kids = {}; own = {}; boxed = set()
    for f in slice_dir().rglob('cgroup.procs') if slice_dir() else ():
        try: boxed |= set(map(int, f.read_text().split()))
        except OSError: pass
    for p in glob.glob('/proc/[0-9]*/stat'):
        try: f = Path(p).read_text().rsplit(')', 1)[1].split(); n = int(p.split('/')[2]); kids.setdefault(int(f[1]), []).append(n); own[n] = sum(map(int, f[11:15]))
        except (OSError, IndexError, ValueError): pass
    todo = [pid]; s = slice_ticks()
    while todo: n = todo.pop(); s += 0 if n in boxed else own.get(n, 0); todo += kids.get(n, [])
    return s
def nvidia():
    """Clock, power, temperature and other users of NVIDIA chips; {} on machines without them."""
    try: r = subprocess.run(['nvidia-smi', '--query-gpu=uuid,utilization.gpu,memory.used,temperature.gpu,power.draw,clocks.gr,clocks_event_reasons.active', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired): return {}
    out = {}
    for l in r.stdout.splitlines() if r.returncode == 0 else []:
        f = [x.strip() for x in l.split(',')]; num = lambda x: float(x) if x.replace('.', '', 1).isdigit() else None
        if len(f) >= 7: why = int(f[6], 16) if f[6].startswith('0x') else 0; out[f[0]] = {'busy': num(f[1]), 'used_mb': num(f[2]), 'temp_c': num(f[3]), 'power_w': num(f[4]), 'mhz': num(f[5]), 'thermal_limit': bool(why & 0x60), 'power_limit': bool(why & 0x4)}
    return out
def drm():
    """Load, power and temperature of chips whose driver reports them in the system files (AMD, some Intel)."""
    out = {}
    for d in glob.glob('/sys/class/drm/card[0-9]*/device'):
        e = {}
        for f, k, q in (('gpu_busy_percent', 'busy', 1), ('mem_info_vram_used', 'used_mb', 1 << 20)):
            try: e[k] = int(Path(d, f).read_text())/q
            except (OSError, ValueError): pass
        for f, k, q in (('power1_average', 'power_w', 1e6), ('temp1_input', 'temp_c', 1e3), ('freq1_input', 'mhz', 1e6)):
            for p in glob.glob(d+'/hwmon/hwmon*/'+f):
                try: e[k] = int(Path(p).read_text())/q
                except (OSError, ValueError): pass
        if e: out[d.split('/')[4]] = e
    return out
class Watch(threading.Thread):
    """Samples the machine once in 2 seconds: cheap enough not to matter, often enough to notice a disturbance or heat."""
    def __init__(s): super().__init__(daemon=True); s.rows = []; s.end = threading.Event(); s.e0 = energy_uj(); s.t0 = time.monotonic()
    def run(s):
        me = os.getpid(); t, i = ticks(); o = tree_ticks(me); e = energy_uj(); at = time.monotonic()
        while not s.end.wait(2):
            t2, i2 = ticks(); o2 = tree_ticks(me); e2 = energy_uj(); now = time.monotonic(); d = max(1, t2-t); s.rows.append({'t': round(now-s.t0, 1), 'others': round(max(0, (t2-t)-(i2-i)-max(0, o2-o))/d, 4), 'cpu_c': cpu_temperature(temperatures()), 'cpu_w': round(sum(power_w(e, e2, now-at).values()), 1), 'gpu': {**nvidia(), **drm()}}); t, i, o, e, at = t2, i2, o2, e2, now
    def stop(s): s.end.set(); s.join(5)
    def others(s, since=0): v = [r['others'] for r in s.rows if r['t'] >= since]; return sum(v)/len(v) if v else 0.0
    def summary(s):
        c = [r['cpu_c'] for r in s.rows if r['cpu_c']]; w = [r['cpu_w'] for r in s.rows if r['cpu_w']]; g = {}
        for r in s.rows:
            for k, v in r['gpu'].items(): 
                for a, b in v.items():
                    if b is not None: g.setdefault(k, {}).setdefault(a, []).append(b)
        return {'samples': len(s.rows), 'others_cpu_share': round(s.others(), 4), 'cpu_c': {'start': c[0], 'max': max(c), 'end': c[-1]} if c else None, 'cpu_w': {'mean': round(sum(w)/len(w), 1), 'max': max(w)} if w else None, 'gpu': {k: {a: ({'share': round(sum(b)/len(b), 3)} if a.endswith('limit') else {'mean': round(sum(b)/len(b), 1), 'max': max(b)}) for a, b in v.items()} for k, v in g.items()}}
@contextlib.contextmanager
def quiet(wait_s=900, need_mb=1500):
    """The machine for one measurement: local model workers yield (flag file), other GPU jobs are waited for (lock files named in config/local.json). Yields a dict with the reasons why it is contaminated, if any."""
    why = []; held = []; FLAG.write_text(str(os.getpid())); events.emit('measure.start')
    try:
        end = time.time()+wait_s
        for f in local().get('gpu_locks', []):
            h = open(os.path.expandvars(os.path.expanduser(f)), 'a')
            while True:
                try: fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB); held.append(h); break
                except BlockingIOError:
                    if time.time() > end: why.append(f'another job holds {os.path.basename(f)}'); h.close(); break
                    time.sleep(1)
        w = Watch(); w.start(); time.sleep(4.5)
        if w.others() > .10: why.append(f'other programs used {w.others():.0%} of the processor before the start')
        for k, v in (w.rows[-1]['gpu'] if w.rows else {}).items():
            if (v.get('busy') or 0) > 15: why.append(f'graphics chip {k} was {v["busy"]:.0f}% busy before the start')
        m = {l.split(':')[0]: int(l.split()[1])//1024 for l in open('/proc/meminfo')}['MemAvailable']
        if m < need_mb: why.append(f'only {m} MB of memory free')
        try: yield {'watch': w, 'contaminated': why}
        finally:
            w.stop()
            if w.others() > .12: why.append(f'other programs used {w.others():.0%} of the processor during the run')
    finally:
        for h in held: h.close()
        FLAG.unlink(missing_ok=True); events.emit('measure.end', contaminated=why)
