"""Engineering cards for Dory. A card names one file, the specification and a test that Dory does not write or change.
She never gets a shell: her answer is one file, checked against the policy, built and tested in the sandbox, and only then accepted and committed."""
import fcntl, json, re, shutil, subprocess, tempfile, threading, time
from pathlib import Path
from . import dory, events, hints, paths, policy, sandbox
CARDS = paths.ROOT/'cards'; WORK = paths.STATE/'cards'; GUIDE = paths.ROOT/'cards/guidance'; TRIES = 5
RULES = {'cpp': 'You write one C++20 header. Start with #pragma once, include every standard header you use, put all code in namespace viour, mark free functions inline. No exceptions, no global mutable state, only the standard library unless the card shows more. It must compile with -Wall -Wextra -Werror. Return ONLY the complete header in one ```cpp block.',
 'python': 'You write one Python 3.10+ module with only the standard library. No prints, no code that runs on import. Return ONLY the complete module in one ```python block.',
 'js': 'You write one JavaScript ES module for the browser. No libraries, no imports, no global state, short plain code. Return ONLY the complete module in one ```js block.',
 'glsl': 'You write one GLSL compute shader for Vulkan 1.3 (#version 460). Return ONLY the complete shader in one ```glsl block.'}
class Card:
    def __init__(s, f):
        s.file = Path(f); t = s.file.read_text(); m = re.match(r'---\n(.*?)\n---\n(.*)', t, re.S)
        s.meta = dict(l.split(': ', 1) for l in m[1].splitlines() if ': ' in l); s.body = m[2].strip(); s.id = s.file.stem; s.lang = s.meta['lang']; s.target = s.meta['target']; s.test = s.meta['test']; s.context = [c for c in s.meta.get('context', '').split(', ') if c]; s.needs = [c for c in s.meta.get('needs', '').split(', ') if c]; s.gpu = s.meta.get('gpu', '') == 'yes'; s.worker = s.meta.get('worker', 'any'); s.dir = WORK/s.id; s.dir.mkdir(parents=True, exist_ok=True)
    @property
    def state(s):
        try: return json.loads((s.dir/'state.json').read_text())
        except (OSError, ValueError): return {'status': 'open', 'tries': 0, 'owner': '', 'escalated': 0}
    def save(s, **k):
        j = {**s.state, **k, 'updated': time.time()}; t = s.dir/'state.tmp'; t.write_text(json.dumps(j)); t.replace(s.dir/'state.json')
def every(): return [Card(f) for f in sorted(CARDS.glob('[0-9]*.md'))]
LOCK = threading.Lock()
def claim(worker):
    """One card for this worker, or None. Works across processes."""
    with LOCK, open(WORK/'.lock', 'a') as l:
        fcntl.flock(l, fcntl.LOCK_EX); cs = sorted(every(), key=lambda c: (int(c.meta.get('priority', 5)), c.id)); done = {c.id for c in cs if c.state['status'] == 'done'}
        for c in cs:
            st = c.state
            if c.worker not in ('any', worker) or not (paths.ROOT/c.test).exists() or any(n not in done for n in c.needs): continue
            if st['status'] == 'open' or (st['status'] == 'blocked' and (GUIDE/f'{c.id}.md').exists() and (GUIDE/f'{c.id}.md').stat().st_mtime > st['updated']): c.save(status='working', owner=worker, tries=0); return c
def reopen_stale():
    for c in every():
        if c.state['status'] == 'working': c.save(status='open'); events.emit('card.reopened', card=c.id)
def shared():
    """The same beginning for all roles, so that the engine reads it once (see docs/SHARED-CONTEXT-RESULTS.md)."""
    return (paths.ROOT/'docs/PROJECT-CONTEXT.md').read_text()
def code_of(t, lang, whole=False):
    b = re.findall(r'```[\w+]*\s*\n(.*?)```', t, re.S)
    if b: return max(b, key=len)
    m = re.search(r'```[\w+]*\s*\n(.*)\Z', t, re.S); 
    if whole and not m and re.match(r'\s*(#include|#pragma|#version|import |from |def |export )', t): return t
    return m[1] if m and whole else ''      # the closing fence is missing, but the answer ended by itself
def check(c, code):
    bad = policy.violations(code, c.lang)
    if bad: events.emit('policy.refused', card=c.id, what=bad); return 'refused', 'The answer was refused before it was compiled: '+'; '.join(bad)+'. Write it without that.'
    with tempfile.TemporaryDirectory(dir=paths.STATE) as d:
        d = Path(d)
        for f in [*c.context, c.test, *c.meta.get('extra', '').split(', ')]:
            if f: (d/f).parent.mkdir(parents=True, exist_ok=True); shutil.copy(paths.ROOT/f, d/f)
        t = d/c.target; t.parent.mkdir(parents=True, exist_ok=True); t.write_text(code)
        if c.lang == 'cpp':
            r = sandbox.run(['g++', '-std=c++20', '-O2', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-misleading-indentation', '-fmax-errors=5', *(['-fsanitize=address,undefined', '-fno-sanitize-recover=all'] if c.meta.get('sanitize', 'yes') == 'yes' else []), '-pthread', '-I', 'native/src', '-I', 'native/include', c.test, '-o', 'test.bin'], d, 120, mem_mb=3000)
            if not r.ok: return 'compile', 'Compiler errors:\n'+hints.explain(r.err[:2500])
            r = sandbox.run(['./test.bin'], d, 90, mem_mb=6000 if 'sanitize' in c.meta else 3000, gpu=c.gpu)
        elif c.lang == 'python': (d/'viour/__init__.py').parent.mkdir(exist_ok=True); (d/'viour/__init__.py').touch(); shutil.copy(paths.ROOT/'tests/cards/run_test.py', d/'run_test.py'); r = sandbox.run(['python3', '-B', 'run_test.py', c.test], d, 30, env={'PYTHONPATH': str(d)})
        elif c.lang == 'js': r = sandbox.run(['node', c.test], d, 30)
        else:
            g = paths.ROOT/'third_party/glslang/build/StandAlone/glslang'
            r = sandbox.run([g, '-V', '--target-env', 'vulkan1.3', '-I'+str(d/'native/shaders'), c.target, '-o', 'out.spv'], d, 60, ro=[g.parent])
            if not r.ok: return 'compile', 'Shader compiler errors:\n'+(r.out+r.err)[:2000]
            r = sandbox.run(['python3', '-B', c.test, 'out.spv'], d, 120, env={'PYTHONPATH': str(d), 'VIOUR_BUILD': str(paths.BUILD)}, ro=[paths.BUILD], gpu=True)
        if r.timed_out: return 'timeout', 'The test did not finish in time: there is an endless loop. Check that every round really ends or makes progress, also when nothing is dropped.'
        return ('pass', '') if r.ok else ('test', 'The test failed:\n'+hints.explain((r.out[-1500:]+r.err[-2200:]).strip() or f'exit code {r.code}', c.lang))
def accept(c, code, worker):
    t = paths.ROOT/c.target; t.parent.mkdir(parents=True, exist_ok=True); t.write_text(code)
    with LOCK: subprocess.run(['git', '-C', str(paths.ROOT), 'add', c.target], check=True); subprocess.run(['git', '-C', str(paths.ROOT), 'commit', '-q', f'--author=Dory ({worker}) <dory@nicklabs.local>', '-m', f'{c.id}: {c.target} by Dory on {worker}', '--', c.target], check=False)
def spoken_of(c):
    """The number of the answer that the hint speaks about: the last one before the hint was written that got as far as the compiler or the test. 0: none."""
    g = (GUIDE/f'{c.id}.md').stat().st_mtime; n = [int(f.stem[6:]) for f in c.dir.glob('result*.txt') if f.stat().st_mtime <= g and f.read_text().split('\n')[0] in ('test', 'compile', 'timeout')]; return max(n, default=0)
def work(c, w):
    """Up to TRIES attempts. Repairs see the exact error; the same failure twice raises the temperature; guidance of the supervisor is read when there is any."""
    guide = (GUIDE/f'{c.id}.md').read_text() if (GUIDE/f'{c.id}.md').exists() else ''
    ctx = ''.join(f'\n\nFile {f}:\n```\n{(paths.ROOT/f).read_text()}\n```' for f in c.context); test = (paths.ROOT/c.test).read_text()
    base = [{'role': 'system', 'content': shared()}, {'role': 'user', 'content': f'{RULES[c.lang]}\n\nTask {c.id}: write {c.target}.\n\n{c.body}{ctx}\n\nThis test must pass:\n```\n{test}\n```'+(f'\n\nThe supervisor says:\n{guide}' if guide else '')}]
    msgs = base; last = ''; same = 0; t0 = time.time(); total = 0; events.emit('card.start', card=c.id, worker=w.name, guided=bool(guide))
    k = c.state.get('attempts', 0); old = paths.ROOT/c.target
    if old.exists():        # opened again after a review: repair what is there instead of starting from nothing
        v, why = check(c, old.read_text())
        if v != 'pass': msgs = base+[{'role': 'assistant', 'content': f'```\n{old.read_text()}\n```'}, {'role': 'user', 'content': 'A review found that this version is not right yet.\n'+why+'\n\nFind the cause, fix it, and return the complete corrected file.'}]
    elif guide and (n := spoken_of(c)) and (code := code_of((c.dir/f'answer{n}.md').read_text(), c.lang, True)):        # the hint speaks about her last version: without it she starts from nothing and loses what was right
        why = (c.dir/f'result{n}.txt').read_text().partition('\n')[2]; msgs = base+[{'role': 'assistant', 'content': f'```\n{code}\n```'}, {'role': 'user', 'content': f'{why}\n\nWhat to change:\n{guide}\n\nChange only that and return the complete corrected file.'}]
    for i in range(1, TRIES+1):
        if sandbox.STOP.exists(): c.save(status='open'); return 'stopped'
        t = time.time(); room = w.context-len(json.dumps(msgs))//3-200
        a = w.chat(msgs, max_tokens=max(1500, min(room, 4500 if i == 1 else 5500)), temperature=0.2 if same == 0 else 0.7, think='medium' if i > 1 else False)
        code = code_of(a['text'], c.lang, a['finish'] == 'stop'); k += 1; (c.dir/f'answer{k}.md').write_text(a['text'])
        v, why = check(c, code) if code else ('empty', 'There was no code block in the answer, or it was cut off.'); (c.dir/f'result{k}.txt').write_text(v+'\n'+why); total += a['usage'].get('completion_tokens') or 0; c.save(attempts=k, tries=i)
        events.emit('card.try', card=c.id, worker=w.name, attempt=k, verdict=v, seconds=round(time.time()-t, 1), written=a['usage'].get('completion_tokens'), prompt=a['usage'].get('prompt_tokens'), ttft=round(a['ttft_s'], 1), guided=bool(guide), why=next((l for l in why.splitlines() if 'rror' in l and 'errors:' not in l), why)[:240])
        if v == 'pass': accept(c, code, w.name); c.save(status='done', owner=w.name, seconds=round(time.time()-t0), written=total, guided=bool(guide)); events.emit('card.done', card=c.id, worker=w.name, tries=i, guided=bool(guide), seconds=round(time.time()-t0)); return 'done'
        key = re.sub(r'\d+', '', why)[:300]; same = same+1 if key == last else 0; last = key
        if same >= 2: break       # the same failure three times: more of the same is waste
        msgs = base+([{'role': 'assistant', 'content': f'```\n{code}\n```'}] if code else [{'role': 'assistant', 'content': a['text'][-1500:] or '(nothing)'}])+[{'role': 'user', 'content': why+'\n\nFind the cause, fix it, and return the complete corrected file.'}]
    c.save(status='blocked', escalated=c.state.get('escalated', 0)+1); events.emit('card.blocked', card=c.id, worker=w.name, why=why[:600]); return 'blocked'
