from viour.contributions import contributions, totals, table
E = [{'kind': 'card.start', 't': 1, 'card': 'a', 'worker': 'p'}, {'kind': 'card.try', 't': 2, 'worker': 'p', 'card': 'a', 'verdict': 'compile', 'seconds': 30.04, 'written': 100, 'prompt': None}, {'kind': 'card.try', 't': 3, 'worker': 'p', 'card': 'a', 'verdict': 'pass', 'seconds': 30.04, 'written': 50, 'prompt': 1000}, {'kind': 'card.done', 't': 3, 'worker': 'p', 'card': 'a', 'tries': 2, 'guided': False},
 {'kind': 'card.try', 't': 4, 'worker': 'q', 'card': 'b', 'verdict': 'refused', 'seconds': None, 'written': None, 'prompt': 5}, {'kind': 'card.blocked', 't': 5, 'worker': 'q', 'card': 'b'}, {'kind': 'card.try', 't': 6, 'worker': 'q', 'card': 'b', 'verdict': 'pass', 'seconds': 6, 'written': 7, 'prompt': 5}, {'kind': 'card.done', 't': 6, 'worker': 'q', 'card': 'b', 'tries': 1, 'guided': True},
 {'kind': 'card.try', 't': 7, 'worker': 'p', 'card': 'a', 'verdict': 'pass', 'seconds': 1, 'written': 1, 'prompt': 1}, {'kind': 'card.done', 't': 7, 'worker': 'p', 'card': 'a', 'tries': 1, 'guided': False}, {'kind': 'stop', 't': 8}]
c = contributions(E)
assert c['p'] == {'done': 2, 'blocked': 0, 'tries': 3, 'first_try': 1, 'guided': 0, 'refused': 0, 'written': 151, 'read': 1001, 'seconds': 61.1, 'cards': ['a']}, c['p']
assert c['q'] == {'done': 1, 'blocked': 1, 'tries': 2, 'first_try': 0, 'guided': 1, 'refused': 1, 'written': 7, 'read': 10, 'seconds': 6, 'cards': ['b']}, c['q']
assert totals(c) == {'done': 3, 'tries': 5, 'written': 158, 'read': 1011, 'seconds': 67.1, 'share': {'p': 0.667, 'q': 0.333}}, totals(c)
assert contributions([]) == {} and totals({}) == {'done': 0, 'tries': 0, 'written': 0, 'read': 0, 'seconds': 0, 'share': {}}
t = table(c).split('\n'); assert len(t) == 4 and t[0].startswith('| Worker | Tasks done |') and t[2] == '| p | 2 | 1 | 0 | 0 | 3 | 151 | 1.0 |' and t[3] == '| q | 1 | 0 | 1 | 1 | 2 | 7 | 0.1 |', t
assert totals(contributions([{'kind': 'card.blocked', 't': 1, 'worker': 'z', 'card': 'x'}]))['share'] == {'z': 0.0}
print('ok')
