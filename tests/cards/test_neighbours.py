from viour.neighbours import moves
S = {'KC': ['64', '128', '256', '512'], 'MC': ['24', '72', '144'], 'CC': ['gcc', 'clang'], 'NC': ['240', '4080']}
B = {'KC': '256', 'MC': '72', 'CC': 'gcc', 'NC': '4080'}
key = lambda d: tuple(sorted(d.items()))
r = moves(S, B, ['KC', 'MC'], set())
assert r[:4] == [{'KC': '512'}, {'KC': '128'}, {'MC': '144'}, {'MC': '24'}], ('single steps first: for each setting up, then down', r)
assert r[4:] == [{'KC': '512', 'MC': '24'}, {'KC': '128', 'MC': '144'}], ('then pairs: a up with b down, then a down with b up', r)
assert B == {'KC': '256', 'MC': '72', 'CC': 'gcc', 'NC': '4080'}, 'best was changed'
r = moves(S, B, ['KC', 'MC', 'NC'], set())
assert r[:5] == [{'KC': '512'}, {'KC': '128'}, {'MC': '144'}, {'MC': '24'}, {'NC': '240'}], ('NC is at the end of its list: there is no step up', r)
assert r[5:] == [{'KC': '512', 'MC': '24'}, {'KC': '128', 'MC': '144'}, {'KC': '512', 'NC': '240'}, {'MC': '144', 'NC': '240'}], ('a pair needs both steps; the order of pairs is KC-MC, KC-NC, MC-NC', r)
seen = {key({**B, 'KC': '512'}), key({**B, 'KC': '128', 'MC': '144'})}; n = len(seen)
r = moves(S, B, ['KC', 'MC'], seen)
assert r == [{'KC': '128'}, {'MC': '144'}, {'MC': '24'}, {'KC': '512', 'MC': '24'}], ('changes whose full setting is in seen are left out', r)
assert len(seen) == n, 'seen was changed'
assert moves(S, {**B, 'KC': '64'}, ['KC'], set()) == [{'KC': '128'}], 'at the start of the list there is no step down (index -1 would be the last value)'
assert moves(S, {**B, 'KC': '100'}, ['KC'], set()) == [], 'a value that is not in the list has no steps'
assert moves(S, {**B, 'KC': '100'}, ['KC', 'MC'], set()) == [{'MC': '144'}, {'MC': '24'}]
assert moves(S, B, [], set()) == [] and moves({'KC': ['1']}, {'KC': '1'}, ['KC'], set()) == []
