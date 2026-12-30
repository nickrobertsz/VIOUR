"""Where background work belongs on this machine: `viour place`. The measuring is experiments/engines/secondary.py, the rule is viour/placement.py.
No measurement, no advice. Guessing is what the scheduler in people's heads is for."""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
from . import paths
from .placement import choose, effect, table
FILE = paths.STATE/'background.json'
CHIPS = {'small': 'integrated graphics', 'big': 'graphics card', 'gna': 'Intel GNA', 'cpu': 'processor'}
KINDS = {'video': 'video, decoded and encoded', 'scene': 'a second 3D program', 'net': 'a neural network layer'}
MAINS = {'game': 'a game', 'cuda': 'a CUDA program', 'cpu': 'a program on all processor threads'}


def text(p):
    try: return Path(p).read_text().strip()
    except OSError: return ''


def cards():
    """Every graphics device by its PCI address, name of the driver included. Readable without a driver, a bench or a prayer."""
    out = []
    for n in sorted(Path('/sys/class/drm').glob('renderD*')):
        d = (n/'device').resolve()
        out.append({'node': f'/dev/dri/{n.name}', 'pci': d.name, 'vendor': text(d/'vendor'), 'device': text(d/'device'), 'driver': (d/'driver').resolve().name})
    return out


def machine():
    """What a measurement belongs to. A new kernel does not void it, a new chip or processor does."""
    c = next((l.split(':', 1)[1].strip() for l in text('/proc/cpuinfo').splitlines() if l.startswith('model name')), '')
    return {'cpu': c, 'threads': os.cpu_count(), 'gpus': [[g['pci'], g['vendor'], g['device']] for g in cards() if g['driver'] != 'gna']}


def load(file=None, here=None):
    """(runs, problem). Results of another machine are refused: its opinion about your chips is interesting, and useless."""
    f = Path(file or FILE)
    try: d = json.loads(f.read_text())
    except (OSError, ValueError): return None, 'There is no measurement yet: viour place --measure'
    if d.get('machine') != (here or machine()): return None, 'The measurement belongs to other hardware: viour place --measure'
    return d['runs'], None


def measure(rounds=4, seconds=3):
    if (paths.STATE/'STOP').exists(): raise RuntimeError('STOP is set: viour resume')
    t = FILE.with_suffix('.new'); t.unlink(missing_ok=True)
    limits = ['systemd-run', '--user', '--scope', '--slice=viour.slice', '--quiet', '--collect', '-p', 'MemoryMax=5G', '-p', 'RuntimeMaxSec=1800'] if shutil.which('systemd-run') else []
    lock = ['flock', '-E', '75', '-w', '60', f"{os.environ.get('XDG_RUNTIME_DIR', '/tmp')}/nicklabs-gpu.lock"] if shutil.which('flock') else []
    r = subprocess.run([*limits, *lock, sys.executable, '-B', str(paths.ROOT/'experiments/engines/secondary.py'), str(t), str(rounds), str(seconds)]).returncode
    if r: raise RuntimeError('Somebody else is using the graphics card. Try again later.' if r == 75 else f'The measurement failed with exit code {r}; nothing was saved.')
    d = json.loads(t.read_text()); d |= {'machine': machine(), 'at': time.strftime('%F %T')}; t.write_text(json.dumps(d, indent=1)+'\n'); t.replace(FILE)


def pick(runs, kind, main='any'):
    """Like choose. For `any` main work: the chip whose worst case is the least bad, because nobody warns us before starting the game."""
    if main != 'any': return choose(runs, main, kind)
    mains = [m for m in dict.fromkeys(r['main'] for r in runs) if choose(runs, m, kind)['reason'] != 'no measurement']; ranks = [dict(choose(runs, m, kind)['ranking']) for m in mains]
    worst = {c: max(r[c] for r in ranks) for c in ranks[0] if all(c in r for r in ranks)} if ranks else {}
    flat = [x for c, w in worst.items() for x in ({'round': 0, 'main': 'any', 'task': f'{kind}@{c}', 'speed': 1-w},)]
    if not flat: return {'chip': None, 'reason': 'too slow' if mains else 'no measurement', 'ranking': []}
    return choose([{'round': 0, 'main': 'any', 'task': 'none', 'speed': 1}, *flat], 'any', kind)


def environment(chip, gpus=None):
    """Variables that send a 3D program to a chip; None removes one, because Mesa takes offence at DRI_PRIME=0. OpenGL and most Vulkan programs obey; one that picks its own device will do as it pleases."""
    g = [x for x in (cards() if gpus is None else gpus) if x['driver'] != 'gna']; nv = [x for x in g if x['vendor'] == '0x10de']
    if chip == 'big' and nv: return {'__NV_PRIME_RENDER_OFFLOAD': '1', '__GLX_VENDOR_LIBRARY_NAME': 'nvidia', '__VK_LAYER_NV_optimus': 'NVIDIA_only'}
    if chip == 'big': return {'DRI_PRIME': '1'} if len(g) > 1 else {}
    if chip == 'small' and nv and len(g) > len(nv): return {'__GLX_VENDOR_LIBRARY_NAME': 'mesa', 'DRI_PRIME': None, '__VK_LAYER_NV_optimus': 'non_NVIDIA_only', '__NV_PRIME_RENDER_OFFLOAD': '1'}
    return {'DRI_PRIME': None} if chip == 'small' else {}


def report(runs):
    out = []
    for m, kinds in table(runs).items():
        out.append(f'While {MAINS.get(m, m)} is running:')
        for k in kinds:
            c = kinds[k]; e = effect(runs, m, f"{k}@{c['chip']}") if c['chip'] else None
            worst = c['ranking'][-1] if len(c['ranking']) > 1 else None
            out.append(f"  {KINDS.get(k, k):28} -> {CHIPS.get(c['chip'], c['chip'] or c['reason']):20}"+(f" main work keeps {min(e['keeps'], 1):.0%}" if e else '')+(f"; worst choice: {CHIPS.get(worst[0], worst[0])}, {effect(runs, m, f'{k}@{worst[0]}')['keeps']:.0%}" if worst and c['reason'] == 'measured' else '; the choice hardly matters' if worst and worst[1]-c['ranking'][0][1] <= .03 else ''))
    return '\n'.join(out)


def command(a):
    if a.measure:
        try: measure()
        except RuntimeError as x: sys.exit(str(x))
    runs, problem = load()
    if problem: sys.exit(problem)
    if not a.kind: print(report(runs)); return
    c = pick(runs, a.kind, a.main)
    if not c['chip']: sys.exit(f"No chip for {a.kind}: {c['reason']}")
    if not a.program: print(json.dumps(c) if a.json else f"{c['chip']} ({CHIPS.get(c['chip'], c['chip'])}, {c['reason']})"); return
    if a.kind != 'scene': sys.exit('Only 3D programs can be sent to a chip from outside. A video program has to be told in its own settings.')
    e = {k: v for k, v in {**os.environ, **environment(c['chip'])}.items() if v is not None}
    try: os.execvpe(a.program[0], a.program, e)
    except OSError as x: sys.exit(f'{a.program[0]}: {x.strerror}')
