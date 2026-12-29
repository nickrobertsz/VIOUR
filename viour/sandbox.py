"""Every generated or third-party program is built and run here, never directly.

Prevention, not observation:
  bubblewrap  only the given work folder is writable, the home folder and other disks do not exist inside, no network, own process space
  systemd     a cgroup inside viour.slice with limits for memory, processes and time (when systemd is there)
Without bubblewrap nothing generated is run at all (Unavailable). `viour stop` kills the whole slice, whatever the AI sessions are doing."""
import os, shutil, signal, subprocess, time, uuid
from dataclasses import dataclass, field
from pathlib import Path
from . import paths
STOP = paths.STATE/'STOP'      # exists = nothing may start
PAUSE = paths.STATE/'PAUSE'
SLICE = os.environ.get('VIOUR_SLICE', 'viour.slice')
class Unavailable(RuntimeError): pass
class Stopped(RuntimeError): pass
class Refused(PermissionError): pass
@dataclass
class Result:
    code: int; out: str; err: str; seconds: float; timed_out: bool = False; unit: str = ''
    @property
    def ok(self): return self.code == 0 and not self.timed_out
def have_systemd():
    return bool(shutil.which('systemd-run')) and Path(f'/run/user/{os.getuid()}/systemd').exists()
def inside(path, root):
    """The real path if it is inside root, else Refused. Symbolic links are resolved first."""
    root = Path(root).resolve(); p = Path(path); p = (p if p.is_absolute() else root/p).resolve()
    if p != root and root not in p.parents: raise Refused(f'{path} is outside {root}')
    return p
def command(argv, work, ro=(), env=None, gpu=False, net=False):
    b = shutil.which('bwrap')
    if not b: raise Unavailable('bubblewrap (bwrap) is not installed; generated code is not run without it')
    work = Path(work).resolve()
    a = [b, '--unshare-all', '--die-with-parent', '--new-session', '--clearenv', '--cap-drop', 'ALL']
    if net: a += ['--share-net']
    a += ['--ro-bind', '/usr', '/usr']
    for d in ('/bin', '/sbin', '/lib', '/lib64', '/lib32'):
        if os.path.islink(d): a += ['--symlink', os.readlink(d), d]
        elif os.path.isdir(d): a += ['--ro-bind', d, d]
    for f in ('/etc/ld.so.cache', '/etc/ld.so.conf', '/etc/ld.so.conf.d', '/etc/alternatives', '/etc/vulkan'): a += ['--ro-bind-try', f, f]
    a += ['--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp']
    if gpu:
        a += ['--dev-bind-try', '/dev/dri', '/dev/dri', '--ro-bind-try', '/sys', '/sys']
        for d in Path('/dev').glob('nvidia*'): a += ['--dev-bind-try', str(d), str(d)]
    for r in ro: r = str(Path(r).resolve()); a += ['--ro-bind', r, r]
    a += ['--bind', str(work), str(work), '--remount-ro', '/', '--chdir', str(work)]
    for k, v in {'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(work), 'LANG': 'C.UTF-8', 'TMPDIR': '/tmp', **(env or {})}.items(): a += ['--setenv', k, str(v)]
    return a+['--', *map(str, argv)]
def run(argv, work, timeout=60, mem_mb=2048, tasks=256, ro=(), env=None, gpu=False, cpus=None, stdin=None, max_out=4_000_000):
    if STOP.exists(): raise Stopped('the emergency stop is set (viour resume clears it)')
    while PAUSE.exists():
        if STOP.exists(): raise Stopped('the emergency stop is set')
        time.sleep(.5)
    a = command(argv, work, ro, env, gpu); unit = ''
    if cpus: a = ['taskset', '-c', cpus, *a]
    if have_systemd():
        unit = f'viour-{uuid.uuid4().hex[:12]}.scope'
        a = ['systemd-run', '--user', '--scope', '--quiet', '--collect', f'--slice={SLICE}', f'--unit={unit}', '-p', f'MemoryMax={mem_mb}M', '-p', 'MemorySwapMax=0', '-p', f'TasksMax={tasks}', '-p', f'RuntimeMaxSec={int(timeout)+5}', *a]
    t = time.monotonic(); p = subprocess.Popen(a, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    late = False
    try: o, e = p.communicate(stdin.encode() if isinstance(stdin, str) else stdin, timeout=timeout)
    except subprocess.TimeoutExpired: late = True; kill(p, unit); o, e = p.communicate()
    except BaseException: kill(p, unit); p.wait(); raise
    return Result(p.returncode, o[:max_out].decode(errors='replace'), e[:max_out].decode(errors='replace'), time.monotonic()-t, late, unit)
def kill(p, unit=''):
    if unit: subprocess.run(['systemctl', '--user', 'kill', '-s', 'KILL', unit], capture_output=True)
    try: os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError: pass
def kill_all():
    """Part of the emergency stop: everything in the slice, nothing outside it."""
    if have_systemd(): subprocess.run(['systemctl', '--user', 'kill', '-s', 'KILL', SLICE], capture_output=True)
