"""What the machine suggests for a program: cache sizes, which can be read for free, and the measured profile. Only where to look first: every suggestion is measured like any other candidate."""
from . import apps
from .fit import fit
def blocks(app, sp, facts, now):
    """Block sizes that fit into the caches, for the settings that the adapter describes with "fit". now: the present settings."""
    rules = [{'name': k, 'values': sp[k], **d['fit']} for k, d in app['dims'].items() if d.get('fit')]
    return fit(rules, now, app.get('numbers', {}), facts.get('caches', {}))
def suggest(app, sp, prof, facts, plain=False):
    out = []; prof = prof or {}; s = {k: v for k, v in prof.get('sections', {}).items() if k not in (prof.get('stale') or {})}; c = s.get('cpu', {}); g = s.get('gpu', {}); add = lambda k, v, why: k in sp and str(v) in sp[k] and out.append({'setting': k, 'value': str(v), 'why': why}); dims = app['dims']
    for x in blocks(app, sp, facts, apps.default(app, facts)): add(x['setting'], x['value'], f"{x['bytes']//1024} KB fit into the {x['level']} cache")
    if plain: add('MARCH', '-march=native', 'the compiler may use everything that this processor has (plain rule, nothing measured)')
    if c:
        if c.get('best_simd') in ('avx2', 'avx512') and c.get('simd_gflops', {}).get('scalar'): add('MARCH', '-march=native', f"{c['best_simd']} is {c['simd_gflops'][c['best_simd']]/c['simd_gflops']['scalar']:.1f} times as fast as scalar code here")
        sch = c.get('scheduling', {}).get('clustered', {}); T = facts['threads']; r = sch.get('static_over_best') or 1
        if 'T' in dims and 'scheduling' in dims['T']['topics'] and r > 1.15:
            for m in (32, 8): add('T', T*m, f'fixed blocks take {r} times as long as the best way when costs are clustered: smaller blocks')
        if c.get('smt_gain') and c['smt_gain'] < 1.03: add('T', facts['cores'], 'a second thread for each core gives nothing here')
    if 'GPU' in dims and g:
        best = max(((v.get('f32_gops') or 0, k) for k, v in g.items() if isinstance(v, dict) and 'f32_gops' in v), default=None); hw = {x['uuid']: f"{x['vendor']:#06x}:{x['device']:#06x}" for x in prof['hardware']['gpu']}
        if best: add('GPU', hw.get(best[1]), f"{g[best[1]]['name']} has the highest measured rate, {best[0]:.0f} Gop/s")
        w = g.get(best[1], {}).get('workgroup', {}) if best else {}
        if w: b = min(w, key=w.get); add('GROUP', {'64': 8, '256': 16}.get(b, 32 if int(b) > 256 else 8), f'groups of {b} were the fastest')
        d = [v for k, v in g.items() if isinstance(v, dict) and v.get('transfer')]
        if 'READBACK' in dims and d: add('READBACK', 'cached', 'results have to be read by the processor; cached memory is made for that')
    return out
