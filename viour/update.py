"""Our own changes to the operating system, carried over from one system update to the next.

patches/ID/patch.json describes one change; its files lie beside it. After an update every change is tried again for every installed kernel, in the sandbox and in a folder of its own.
Nothing here installs, loads, removes or boots anything, and nothing needs root: the result is a folder of staged files and a report. What cannot be read counts as unknown, never as fine."""
import hashlib, json, os, platform, re, shutil, subprocess, time
from pathlib import Path
from . import events, paths, sandbox
from .discover import text
DIR = paths.ROOT/'patches'; OUT = paths.STATE/'update'; MODULES = Path('/usr/lib/modules'); BOOT = Path('/boot'); PCI = Path('/sys/bus/pci/devices')
ORDER = ['REFUSED', 'CONFLICT', 'BUILD FAILED', 'NOT REVIEWED', 'NEEDS NEW MEASUREMENT', 'READY', 'ALREADY INCLUDED', 'NOT FOR THIS KERNEL', 'NOT FOR THIS MACHINE']
def number(release): return tuple(map(int, re.findall(r'\d+', release.split('-')[0])[:3]))
def sha(p):
    try: return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    except OSError: return None
def has(p):
    """True, False, or None when we are not allowed to look."""
    try: os.stat(p); return True
    except PermissionError: return None
    except OSError: return False
def names(p):
    try: return sorted(x.name for x in Path(p).iterdir())
    except OSError: return []
def modinfo(ko, field):
    try: r = subprocess.run(['modinfo', '-F', field, str(ko)], capture_output=True, text=True, timeout=20); return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired): return None
def foreign(release):
    """Modules that did not come with the kernel itself."""
    d = MODULES/release; return sorted(k for s in ('extra', 'updates') for k in (d/s).rglob('*.ko*')) if d.is_dir() else []
def images(release):
    """Kernel image and initramfs in the usual places of the distributions."""
    ids = [d for d in names(BOOT) if re.fullmatch('[0-9a-f]{32}', d)]; k = [BOOT/f'vmlinuz-{release}', *(BOOT/i/release/'linux' for i in ids)]; r = [BOOT/f'initramfs-{release}.img', BOOT/f'initrd.img-{release}', *(BOOT/i/release/'initrd' for i in ids)]
    return next((p for p in k if has(p)), None), next((p for p in r if has(p)), None)
def releases(): return [r for r in names(MODULES) if (MODULES/r).is_dir()]
def usable(): return [r for r in releases() if (MODULES/r/'modules.dep').exists()]
def system():
    """What an update changes and our changes depend on."""
    f = {'running': platform.release(), 'bios': text('/sys/class/dmi/id/bios_version'), 'microcode': (re.search(r'^microcode\s*:\s*(\S+)', text('/proc/cpuinfo'), re.M) or [0, ''])[1]}
    for r in usable():
        f['kernel '+r] = (sha(MODULES/r/'vmlinuz') or 'unknown')[:16]
        for k in foreign(r): s = k.stat(); f[f'module {r} {k.name}'] = f'{s.st_size} {int(s.st_mtime)}'
    return f
def audit():
    """Do kernels, modules and boot files belong together? Rows of (level, kernel, text) with the levels ok, unknown, warning, problem."""
    out = []; say = lambda l, r, t: out.append({'level': l, 'kernel': r, 'text': t}); run = platform.release(); all_ = releases(); biggest = 0
    if run not in all_: say('problem', run, 'the running kernel has no module folder')
    for r in all_:
        d = MODULES/r
        if r not in usable(): say('problem' if any(images(r)) else 'warning', r, 'module folder without a module list'+(', but with boot files' if any(images(r)) else ' and without boot files: a leftover')); continue
        k, i = images(r)
        if not k: say('problem', r, 'no kernel image found under /boot')
        else:
            a, b = sha(k), sha(d/'vmlinuz')
            if a and b: say('ok' if a == b else 'problem', r, 'the image in /boot is '+('the one' if a == b else 'NOT the one')+' that belongs to the modules')
            else: say('unknown', r, 'the kernel images cannot be compared')
        if not i: say('problem', r, 'no initramfs found under /boot')
        else:
            z = i.stat(); biggest = max(biggest, z.st_size+(k.stat().st_size if k else 0)); say('problem' if z.st_size < 1 << 20 else 'ok', r, f'initramfs of {z.st_size >> 20} MB')
            if not os.access(i, os.R_OK): say('unknown', r, 'the contents of the initramfs can only be read by root')
        bad = [m.name for m in foreign(r) if (modinfo(m, 'vermagic') or '?').split()[0] != r]; n = len(foreign(r))
        if n: say('problem' if bad else 'ok', r, f'{n} additional modules, '+('built for another kernel: '+', '.join(bad) if bad else 'all built for exactly this kernel'))
        if not (d/'build'/'Makefile').exists(): say('warning', r, 'no development files: modules cannot be built for it')
    for i in names(BOOT):
        if re.fullmatch('[0-9a-f]{32}', i):
            for r in names(BOOT/i):
                if r not in all_ and 'rescue' not in r: say('warning', r, 'folder under /boot without modules'+('' if names(BOOT/i/r) else ' (empty)'))
    have = set().union(*({re.sub(r'\.ko.*', '', m.name) for m in foreign(r)} for r in usable())) if usable() else set()
    for r in usable():
        miss = have-{re.sub(r'\.ko.*', '', m.name) for m in foreign(r)}
        if miss: say('warning', r, 'additional modules that other kernels have are missing: '+', '.join(sorted(miss)))
    e = has(BOOT/'loader'/'entries'); readable = os.access(BOOT/'loader'/'entries', os.R_OK)
    say('ok' if readable else 'unknown', '', f"{len(names(BOOT/'loader'/'entries'))} boot entries" if readable else 'boot entries and default entry can only be read by root' if e is not False else 'no boot entries in the usual place')
    if len(usable()) < 2: say('problem', '', 'only one usable kernel: no way back')
    if BOOT.is_dir():
        free = shutil.disk_usage(BOOT).free
        if biggest: say('ok' if free > 2*biggest else 'problem', '', f'{free >> 20} MB free for boot files, a kernel needs about {biggest >> 20} MB')
    return out
def load():
    out = []
    for f in sorted(DIR.glob('*/patch.json')): p = json.loads(f.read_text()); p['folder'] = str(f.parent); p['id'] = f.parent.name; out.append(p)
    return out
def digest(p):
    """Everything that a review is about: a review of other contents does not count."""
    d = Path(p['folder']); core = {k: v for k, v in p.items() if k not in ('folder', 'review', 'measured')}; h = hashlib.sha256(json.dumps(core, sort_keys=True).encode())
    for f in sorted(x for x in d.rglob('*') if x.is_file() and x.name != 'patch.json'): h.update(b'\0'+str(f.relative_to(d)).encode()+b'\0'+f.read_bytes())
    return h.hexdigest()
def reviewed(p):
    """Critical changes need a review of exactly this version by somebody who did not write them."""
    r = p.get('review') or {}
    if p.get('critical', True) is False: return ''
    if not r: return 'no independent review'
    if r.get('by', '').strip().lower() in ('', p.get('author', '').strip().lower()): return 'reviewed by its own author'
    if r.get('verdict') != 'approved': return 'the review did not approve it'
    return '' if r.get('digest') == digest(p) else 'changed since the review'
def devices(): return {f"{text(d/'vendor')[2:]}:{text(d/'device')[2:]}" for d in PCI.glob('*')} if PCI.is_dir() else set()
def attempt(p, release, build=True):
    """Try one change for one kernel. Returns (state, reason)."""
    v = number(release); lo, hi = (p.get('kernels') or [None, None]); pci = p.get('pci') or []
    if pci and not set(pci) & devices(): return 'NOT FOR THIS MACHINE', 'none of '+', '.join(pci)+' is here'
    if (lo and v < number(lo)) or (hi and v >= number(hi)): return 'NOT FOR THIS KERNEL', f'made for {lo or "any"} up to, not including, {hi or "any"}'
    src = Path(p['folder']); work = OUT/'staged'/release/p['id']; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
    for f in src.rglob('*'):
        if f.is_symlink(): return 'REFUSED', f'{f.name} is a link'
    kind = p.get('kind'); steps = []
    if kind == 'module': shutil.copytree(src/'files', work/'files'); base = work/'files'; steps = p.get('build') or [['make', '-C', f'/usr/lib/modules/{release}/build', f'M={base}', 'modules']]
    elif kind == 'source':
        name = p['source'].replace('{version}', '.'.join(map(str, v))); tree = sandbox.inside(name, paths.STATE/'sources')
        if not tree.is_dir(): return 'CONFLICT', f'the source {name} for this kernel is not there yet'
        base = work/'files'; base.mkdir(); diff = src/p['diff']; touched = sorted(set(re.findall(r'^(?:---|\+\+\+) [ab]/(\S+)', diff.read_text(), re.M)))
        for t in touched:
            f = sandbox.inside(t, tree); g = sandbox.inside(t, base); g.parent.mkdir(parents=True, exist_ok=True)
            if f.is_file(): shutil.copy2(f, g)
        shutil.copy2(diff, work/'change.diff'); go = lambda *a: sandbox.run(['patch', '-d', str(base), '-p1', '--force', '--fuzz=0', *a, '-i', str(work/'change.diff')], work, 60)
        if go('-R', '--dry-run').ok: return 'ALREADY INCLUDED', 'the new version has this change: ours can go'
        r = go('--forward', '--dry-run')
        if not r.ok: return 'CONFLICT', (r.out+r.err).strip()[-600:]
        go('--forward'); steps = p.get('build') or []
    elif kind == 'setting':
        now = text(p['path'], None)
        if now is None: return 'CONFLICT', p['path']+' does not exist any more or cannot be read'
        if (m := re.search(r'\[(.+?)\]', now)): now = m[1]
        (work/'setting.json').write_text(json.dumps({'path': p['path'], 'now': now, 'before': p.get('default'), 'wanted': p['value']}))
        if release == platform.release() and p.get('default') is not None and now not in (p['default'], p['value']): return 'NEEDS NEW MEASUREMENT', f"the system now uses {now}, it was {p['default']} when this was measured"
    else: return 'REFUSED', f'unknown kind {kind}'
    if steps and not build: return 'NEEDS NEW MEASUREMENT', 'fits, not built yet'
    if kind == 'module' and not (MODULES/release/'build'/'Makefile').exists(): return 'BUILD FAILED', 'the development files of this kernel are not installed'
    log = ''
    for c in steps:
        c = [str(x).replace('{release}', release).replace('{files}', str(base)) for x in c]; r = sandbox.run(c, work, p.get('timeout', 900), 4096); log += f'$ {" ".join(c)}\n{r.out}{r.err}'; (work/'build.log').write_text(log)
        if not r.ok: return 'BUILD FAILED', (r.err or r.out).strip()[-600:]
    if kind == 'module':
        ko = sorted(base.rglob('*.ko'))
        if not ko: return 'BUILD FAILED', 'no module came out'
        for k in ko:
            if (m := (modinfo(k, 'vermagic') or '?').split()[0]) != release: return 'BUILD FAILED', f'{k.name} was built for {m}'
        if re.search(r'WARNING: modpost|undefined!', log): return 'BUILD FAILED', 'warnings about symbols, see build.log'
        (work/'SHA256').write_text(''.join(f'{sha(k)}  {k.relative_to(work)}\n' for k in ko))
    if (why := reviewed(p)): return 'NOT REVIEWED', why
    m = p.get('measured') or {}
    if m.get('kernel') != release or m.get('digest') != digest(p): return 'NEEDS NEW MEASUREMENT', f"last measured with {m['kernel']}" if m.get('kernel') else 'never measured'
    return 'READY', 'waits for the owner: nothing is installed by VIOUR'
def difference(old, new): return [{'what': k, 'old': old.get(k), 'new': new.get(k)} for k in sorted({*old, *new}) if old.get(k) != new.get(k)]
def last():
    try: return json.loads((OUT/'report.json').read_text())
    except (OSError, ValueError): return {}
def prepare(build=True, on=lambda x: None):
    """After an update, or whenever asked: what changed, does everything belong together, do our changes still fit?"""
    now = system(); old = last(); rows = []
    for p in load():
        for r in usable():
            on(f"{p['id']} for {r}")
            try: s, why = attempt(p, r, build)
            except (sandbox.Refused, sandbox.Unavailable, KeyError, OSError, ValueError) as e: s, why = 'REFUSED', f'{type(e).__name__}: {e}'
            rows.append({'patch': p['id'], 'title': p.get('title', ''), 'critical': p.get('critical', True), 'kernel': r, 'state': s, 'why': why})
    rep = {'at': time.time(), 'system': now, 'first': not old, 'changed': difference(old['system'], now) if old.get('system') else [], 'audit': audit(), 'patches': rows}
    OUT.mkdir(parents=True, exist_ok=True); h = OUT/'history'; h.mkdir(exist_ok=True)
    if old: (h/f"{int(old['at'])}.json").write_text(json.dumps(old, indent=1))
    t = OUT/'report.json.new'; t.write_text(json.dumps(rep, indent=1)); t.replace(OUT/'report.json'); events.emit('update.report', changed=len(rep['changed']), problems=sum(x['level'] == 'problem' for x in rep['audit']), patches=len(rows)); return rep
def show(rep):
    o = ['Changed since the last look:', *(f"  {x['what']}: {x['old'] or 'new'} -> {x['new'] or 'gone'}" for x in rep['changed'])] if rep['changed'] else ['First look: nothing to compare with.' if rep.get('first') else 'Nothing has changed since the last look.']
    o += ['', 'Kernels and boot files:', *(f"  {x['level'].upper():<8} {x['kernel']+': ' if x['kernel'] else ''}{x['text']}" for x in sorted(rep['audit'], key=lambda x: ['problem', 'warning', 'unknown', 'ok'].index(x['level'])))]
    o += ['', 'Our changes:', *(f"  {x['state']:<22} {x['patch']} for {x['kernel']}: {x['why'].splitlines()[-1] if x['why'] else ''}" for x in sorted(rep['patches'], key=lambda x: ORDER.index(x['state'])))] if rep['patches'] else ['', 'Our changes: none yet (folder patches/).']
    return '\n'.join(o+['', 'Nothing was installed. Staged files: '+str(OUT/'staged')])
def yield_(_):
    """Between two builds a measurement goes first."""
    from .machine import measuring
    while measuring() and not sandbox.STOP.exists(): time.sleep(5)
class Look:
    """For the supervisor: notices an update and prepares by itself, but only when the system stands still and no measurement runs."""
    def __init__(s, every=600): s.every = every; s.next = 0; s.seen = None
    def step(s, now, busy):
        if now < s.next or busy: return False
        s.next = now+s.every; f = system()
        if f == last().get('system'): s.seen = None; return False
        if f != s.seen: s.seen = f; return False       # an update may still be going on: wait until two looks are equal
        s.seen = None; prepare(on=yield_); return True
