import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour.continuation import package, problems, messages
S = 'A crane lifts 32500 kg.'; p = package('Write x.h', S, ['32500'], 'int x;', 'error: y', ['use double'], ['int'])
assert problems(p, S) == [] and len(messages(p, S)) == 4 and 'use double' in messages(p, S)[1]['content']
assert problems(p, S+' ') and problems({**p, 'code': ''}, S) and problems(package('t', S, ['999']), S) == ['fact missing: 999'] and problems(package('', S, []), S)
try: messages({**p, 'task': 'other'}, S); raise SystemExit('a changed package was accepted')
except ValueError: pass
print('continuation ok')
