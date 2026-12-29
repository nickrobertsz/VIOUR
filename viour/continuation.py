"""Leaving a full context without losing the work. The package is made by code from the files, not by a model from memory, and is checked before the old conversation is given up."""
import hashlib, json
VERSION = 1
def package(task, shared, facts, code='', result='', decisions=(), tried=()):
    """facts: strings that the task needs; they must stand in the shared context or in the task."""
    p = {'version': VERSION, 'shared_hash': hashlib.sha256(shared.encode()).hexdigest(), 'task': task, 'facts': list(facts), 'code': code, 'result': result, 'decisions': list(decisions), 'tried': list(tried)}
    p['hash'] = hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest(); return p
def problems(p, shared):
    """Why the old context may not be dropped yet; empty = safe."""
    out = []; q = {k: v for k, v in p.items() if k != 'hash'}
    if p.get('version') != VERSION: out.append('another version of the package')
    if hashlib.sha256(json.dumps(q, sort_keys=True).encode()).hexdigest() != p.get('hash'): out.append('the package was changed or is cut off')
    if hashlib.sha256(shared.encode()).hexdigest() != p.get('shared_hash'): out.append('the shared context is not the one of the package')
    out += [f'fact missing: {f}' for f in p.get('facts', []) if f not in shared and f not in p.get('task', '')]
    if p.get('result') and not p.get('code'): out.append('there is a result without its code')
    if not p.get('task'): out.append('no task')
    return out
def messages(p, shared):
    bad = problems(p, shared)
    if bad: raise ValueError('; '.join(bad))
    m = [{'role': 'system', 'content': shared}, {'role': 'user', 'content': p['task']+(''.join('\nDecided: '+d for d in p['decisions']))+(''.join('\nAlready tried without success: '+t for t in p['tried']))}]
    if p['code']: m += [{'role': 'assistant', 'content': p['code']}, {'role': 'user', 'content': p['result']}]
    return m
