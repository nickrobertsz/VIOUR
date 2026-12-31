"""Application adapters: a JSON file says how a program is recognised, built, run and judged. No adapter: an honest report of what is there, nothing else."""
import hashlib, json, os, re, shutil
from pathlib import Path
from . import paths, sandbox
HERE = Path(__file__).parent/'adapters'
def adapters():
    out = []
    for d in (HERE, paths.CONFIG/'adapters'):
        for f in sorted(d.glob('*.json')) if d.is_dir() else []: a = json.loads(f.read_text()); a['_file'] = str(f); out.append(a)
    return out
def matches(a, folder):
    f = Path(folder); m = a['match']
    try: return all((f/x).is_file() for x in m.get('files', [])) and all(t in (f/x).read_text(errors='replace') for x, t in m.get('contains', {}).items())
    except OSError: return False
def identify(folder): return next((a for a in adapters() if matches(a, folder)), None)
def tree_hash(folder):
    h = hashlib.sha256(); f = Path(folder)
    for p in sorted(x for x in f.rglob('*') if x.is_file() and '.git' not in x.relative_to(f).parts): h.update(str(p.relative_to(f)).encode()+b'\0'+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()
API = {'Vulkan': rb'vulkan/vulkan|vkCreateInstance', 'OpenGL': rb'GL/gl|glfw|glew', 'CUDA': rb'\.cuh?\b|cuda_runtime|cuCtxCreate', 'OpenCL': rb'CL/cl', 'Direct3D': rb'd3d1[12]|dxgi', 'SDL': rb'SDL[23]?\.h', 'threads': rb'pthread|std::thread|omp parallel', 'SIMD intrinsics': rb'immintrin|arm_neon', 'GTK or Qt': rb'gtk/gtk|QApplication'}
BUILD = {'CMake': 'CMakeLists.txt', 'Make': 'Makefile', 'Meson': 'meson.build', 'Cargo': 'Cargo.toml', 'configure': 'configure', 'npm': 'package.json', 'Python': 'pyproject.toml', 'Go': 'go.mod'}
def report(folder):
    """What can be said about any folder, without running anything of it."""
    f = Path(folder); a = identify(f); files = []; size = 0; langs = {}; api = {}; binaries = []; loops = 0
    for p in f.rglob('*'):
        if len(files) > 20000: break
        if not p.is_file() or '.git' in p.parts: continue
        files.append(p); size += p.stat().st_size; e = p.suffix.lower()
        if e in ('.c', '.h', '.cpp', '.hpp', '.cc', '.cu', '.comp', '.frag', '.vert', '.glsl', '.hlsl', '.rs', '.py', '.go', '.js', '.ts', '.cs'):
            langs[e] = langs.get(e, 0)+1
            if p.stat().st_size < 2_000_000:
                t = p.read_bytes()
                for k, rx in API.items():
                    if re.search(rx, t): api.setdefault(k, []).append(str(p.relative_to(f)))
        elif os.access(p, os.X_OK) or e in ('.exe', '.dll', '.so'):
            with open(p, 'rb') as h: m = h.read(4)
            if m == b'\x7fELF' or m[:2] == b'MZ': binaries.append({'file': str(p.relative_to(f)), 'format': 'ELF' if m[0] == 0x7f else 'PE', 'imports': elf_needs(p) if m[0] == 0x7f else []})
    b = [k for k, v in BUILD.items() if (f/v).exists()]; r = {'folder': str(f), 'files': len(files), 'mb': round(size/1e6, 1), 'languages': langs, 'interfaces': {k: v[:5] for k, v in api.items()}, 'build_systems': b, 'binaries': binaries[:20], 'adapter': a and {k: a[k] for k in ('id', 'name', 'kind', 'license', 'language')}}
    r['supported'] = bool(a); r['can'] = ['build in the sandbox', 'search its settings', 'change its source', 'check its results', 'keep the original untouched'] if a else ['read the source and the references', 'show interfaces and imports']; r['cannot'] = [] if a else ['build, measure or optimise it: there is no adapter that knows how to judge its results'+('; only binaries without source are here' if binaries and not langs else '')]; return r
def elf_needs(p):
    import subprocess
    try: return re.findall(r'\(NEEDED\).*\[(.+?)\]', subprocess.run(['readelf', '-d', str(p)], capture_output=True, text=True, timeout=10).stdout)
    except (OSError, subprocess.TimeoutExpired): return []
def tool(names, hints=()):
    for h in hints:
        if Path(h).exists(): return str(h)
    return next((w for n in names if (w := shutil.which(n))), None)
def facts(hw):
    """The values behind $names in adapters; from the discovered hardware."""
    from . import discover
    lib = next((p for d in ('/usr/lib64', '/usr/lib/x86_64-linux-gnu', '/usr/lib/aarch64-linux-gnu', '/usr/lib') for n in ('libvulkan.so', 'libvulkan.so.1') if (p := Path(d, n)).exists()), None); inc = next((p for p in (Path('/usr/include'), paths.ROOT/'third_party/Vulkan-Headers/include') if (p/'vulkan/vulkan.h').exists()), None)
    from . import machine; home = os.environ.get('CUDA_HOME'); nv = machine.local().get('nvcc')
    return {'nvcc': tool(['nvcc'], [p for p in (nv and os.path.expandvars(nv), home and f'{home}/bin/nvcc', '/usr/local/cuda/bin/nvcc', '/opt/cuda/bin/nvcc') if p]), 'threads': hw['cpu']['threads'], 'cores': hw['cpu']['cores'], 'caches': hw['cpu'].get('caches', {}), 'gpus': [f"{g['vendor']:#06x}:{g['device']:#06x}" for g in discover.real_gpus(hw)], 'gpu_names': {f"{g['vendor']:#06x}:{g['device']:#06x}": g['name'] for g in discover.real_gpus(hw)}, 'main_gpu': (lambda g: g and f"{g['vendor']:#06x}:{g['device']:#06x}")(discover.main_gpu(hw)), 'glslang': tool(['glslang', 'glslangValidator'], [paths.ROOT/'third_party/glslang/build/StandAlone/glslang']), 'vulkan_loader': lib and str(lib), 'vulkan_headers': inc and str(inc),
            'blender': tool(['blender'], sorted(paths.ROOT.glob('third_party/blender-*/blender'), reverse=True)), 'cycles_devices': cycles(discover.real_gpus(hw))}
def cycles(gpus):
    """What Cycles may compute on here. A device that turns out not to work fails by itself, loudly; the scene never falls back to the processor."""
    return ['CPU', *dict.fromkeys(d for g in gpus for d in {0x10de: ('CUDA', 'OPTIX'), 0x1002: ('HIP',), 0x8086: ('ONEAPI',) if g['type'] == 'discrete' else ()}.get(g['vendor'], ()))]
def expand(v, f):
    """'$threads*2' -> ['32']; '$gpus' -> one value for each chip."""
    if v.startswith('$') and isinstance(f.get(v[1:]), list): return list(f[v[1:]])
    m = re.fullmatch(r'\$(\w+)(?:\*(\d+))?', v)
    return [v] if not m else [str(int(f[m[1]])*int(m[2]))] if m[2] else [str(f[m[1]])]
def space(a, f):
    """Dimension -> allowed values on this machine."""
    out = {}
    for k, d in a['dims'].items():
        v = list(dict.fromkeys(x for y in d['values'] for x in expand(y, f)))
        if k == 'CC': v = [x for x in v if shutil.which(x)]
        if d['stage'] == 'source' and k == 'GROUP' and not f['glslang']: v = [a['default'][k]]
        out[k] = v
    return out
def default(a, f): return {k: expand(v, f)[0] for k, v in a['default'].items()}
