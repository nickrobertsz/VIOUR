"""What is this machine? Only system files and the benchmark program are asked; nothing is assumed about the brand."""
import glob, json, os, platform, re, shutil, subprocess
from pathlib import Path
def text(p, d=''):
    try: return Path(p).read_text().strip()
    except OSError: return d
def cpu():
    t = text('/proc/cpuinfo'); g = lambda k: (re.search(rf'^{k}\s*:\s*(.+)$', t, re.M) or [None, ''])[1].strip(); cores = {}; kinds = {}
    for d in glob.glob('/sys/devices/system/cpu/cpu[0-9]*'):
        n = int(re.search(r'(\d+)$', d)[1])
        if text(d+'/online', '1') == '0': continue
        cores.setdefault((text(d+'/topology/physical_package_id', '0'), text(d+'/topology/core_id', str(n))), []).append(n); kinds[n] = int(text(d+'/cpufreq/cpuinfo_max_freq', '0') or 0)//1000
    caches = {}
    for d in glob.glob('/sys/devices/system/cpu/cpu0/cache/index*'):
        if text(d+'/type') != 'Instruction': caches['L'+text(d+'/level')] = {'kb': int(re.sub(r'\D', '', text(d+'/size', '0')) or 0), 'shared_by': text(d+'/shared_cpu_list')}
    fl = set((g('flags') or g('Features')).split()); return {'model': g('model name') or g('Hardware') or platform.processor() or platform.machine(), 'arch': platform.machine(), 'threads': sum(map(len, cores.values())) or os.cpu_count(), 'cores': len(cores) or os.cpu_count(), 'siblings': sorted(cores.values()), 'max_mhz': kinds, 'mixed_cores': len(set(kinds.values())) > 1 and max(kinds.values()) > 1.25*max(1, min(kinds.values())), 'caches': caches, 'simd': [f for f in ('sse4_2', 'avx', 'avx2', 'fma', 'avx512f', 'avx512vl', 'avx_vnni', 'amx_tile', 'asimd', 'sve') if f in fl]}
def memory():
    m = {k: int(v) for k, v in re.findall(r'^(\w+):\s+(\d+)', text('/proc/meminfo'), re.M)}; return {'total_mb': m.get('MemTotal', 0)//1024, 'available_mb': m.get('MemAvailable', 0)//1024, 'swap_mb': m.get('SwapTotal', 0)//1024}
def power():
    ac = [text(p) for p in glob.glob('/sys/class/power_supply/*/online') if text(os.path.dirname(p)+'/type') in ('Mains', 'USB', 'USB_C')]; bat = [d for d in glob.glob('/sys/class/power_supply/*') if text(d+'/type') == 'Battery' and text(d+'/scope') != 'Device']
    return {'source': 'ac' if '1' in ac or not bat else 'battery', 'profile': text('/sys/firmware/acpi/platform_profile') or text('/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference'), 'governor': text('/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor'), 'battery': bool(bat)}
def storage(folder):
    """The disk behind a folder, and whether the system already reports trouble with it."""
    try: r = json.loads(subprocess.run(['findmnt', '-J', '-T', str(folder), '-o', 'SOURCE,FSTYPE,TARGET'], capture_output=True, text=True).stdout)['filesystems'][0]
    except (OSError, ValueError, KeyError, IndexError): return {'device': '', 'filesystem': ''}
    dev = os.path.basename(re.sub(r'\[.*', '', r['source'])); base = os.path.basename(os.path.dirname(os.path.realpath(f'/sys/class/block/{dev}'))) if os.path.exists(f'/sys/class/block/{dev}/partition') else dev; u = shutil.disk_usage(folder)
    return {'device': dev, 'disk': text(f'/sys/class/block/{base}/device/model') or base, 'filesystem': r['fstype'], 'rotational': text(f'/sys/class/block/{base}/queue/rotational') == '1', 'state': text(f'/sys/class/block/{base}/device/state'), 'free_mb': u.free >> 20}
def displays():
    """Which graphics chip drives a connected screen."""
    out = []
    for c in glob.glob('/sys/class/drm/card*-*'):
        if text(c+'/status') == 'connected':
            card = re.match(r'(card\d+)-(.+)', os.path.basename(c)); dev = os.path.realpath(f'/sys/class/drm/{card[1]}/device'); out.append({'output': card[2], 'vendor': text(dev+'/vendor'), 'device': text(dev+'/device'), 'enabled': text(c+'/enabled') == 'enabled', 'mode': (text(c+'/modes').splitlines() or [''])[0]})
    return out
def everything(bench, folder):
    i = bench.ask('info', timeout=60); os_ = dict(l.split('=', 1) for l in text('/etc/os-release').splitlines() if '=' in l); return {'cpu': cpu(), 'memory': memory(), 'power': power(), 'storage': storage(folder), 'displays': displays(), 'os': {'name': os_.get('PRETTY_NAME', '').strip('"'), 'kernel': platform.release(), 'session': os.environ.get('XDG_SESSION_TYPE', '')}, 'gpu': i.get('devices', []), 'cuda': i.get('cuda', ''), 'cuda_missing': i.get('cuda_missing', ''), 'vulkan_missing': i.get('vulkan', ''), 'bench': i.get('version', '')}
def real_gpus(hw): return [g for g in hw['gpu'] if g.get('usable') and g['type'] != 'cpu']
def main_gpu(hw):
    """The device with the most work done per time is found by measuring; before that: discrete first, then the larger memory."""
    g = sorted(real_gpus(hw), key=lambda g: (g['type'] != 'discrete', -g['memory_mb'])); return g[0] if g else next((g for g in hw['gpu'] if g.get('usable')), None)
def fingerprint(hw):
    f = {'cpu.model': hw['cpu']['model'], 'cpu.threads': str(hw['cpu']['threads']), 'ram.mb': str(round(hw['memory']['total_mb']/512)*512), 'storage.device': hw['storage'].get('disk', '')+' '+hw['storage'].get('filesystem', ''), 'power.source': hw['power']['source'], 'power.profile': hw['power']['profile'], 'os.kernel': hw['os']['kernel'], 'bench.version': hw['bench'], 'display.owner': ','.join(sorted({d['vendor']+':'+d['device'] for d in hw['displays'] if d['enabled']}))}
    for n, g in enumerate(sorted(real_gpus(hw), key=lambda g: g['uuid'])): f[f'gpu.{n}.uuid'] = g['uuid']; f[f'gpu.{n}.name'] = g['name']; f[f'gpu.{n}.driver'] = g['driver']; f[f'gpu.{n}.memory'] = str(g['memory_mb'])
    return f
