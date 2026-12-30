from viour.fit import fit
C = {'L1': {'kb': 48}, 'L2': {'kb': 1280}, 'L3': {'kb': 24576}}
N = {'NR': {'KERNEL': {'asm-8x6': 6, 'asm-8x4': 4}}}
KC = {'name': 'KC', 'values': ['1024', '64', '128', '256', '512'], 'level': 'L1', 'share': 0.5, 'unit': 8, 'times': ['NR']}
MC = {'name': 'MC', 'values': ['24', '72', '96', '144', '192', '384'], 'level': 'L2', 'share': 0.5, 'unit': 8, 'times': ['KC']}
start = {'KERNEL': 'asm-8x6', 'KC': '256', 'MC': '72'}
r = fit([KC, MC], start, N, C)
assert r[0] == {'setting': 'KC', 'value': '512', 'bytes': 24576, 'level': 'L1'}, ('512 * 8 * 6 = 24576 bytes is exactly half of 48 KB, and that still fits', r)
assert r[1] == {'setting': 'MC', 'value': '144', 'bytes': 589824, 'level': 'L2'}, ('the second rule must use the KC that the first rule has just chosen', r)
assert start == {'KERNEL': 'asm-8x6', 'KC': '256', 'MC': '72'}, 'start was changed: work on dict(start)'
assert len(r) == 2
assert [x['value'] for x in fit([MC, KC], start, N, C)] == ['192', '512'], 'the rules are used in the order of the list'
assert fit([KC], {'KERNEL': 'asm-8x4'}, N, C)[0]['value'] == '512' and fit([KC], {'KERNEL': 'asm-8x4'}, N, {'L1': {'kb': 32}})[0]['value'] == '512'
assert fit([KC], start, N, {'L1': {'kb': 1}})[0] == {'setting': 'KC', 'value': '64', 'bytes': 3072, 'level': 'L1'}, 'nothing fits: take the smallest number (as a number, not as a text)'
assert fit([KC, MC], start, N, {'L2': {'kb': 1280}}) == [{'setting': 'MC', 'value': '192', 'bytes': 393216, 'level': 'L2'}], 'without L1 the first rule is skipped and KC stays 256'
assert fit([KC], start, N, {'L1': {'kb': 0}}) == [] and fit([], start, N, C) == [] and fit([KC], start, N, {}) == []
assert fit([KC], {'KERNEL': 'unknown'}, N, C) == [], 'a kernel that is not in the table: skip the rule'
assert fit([KC], {'KERNEL': 'asm-8x6'}, {}, C) == [] and fit([KC], {}, N, C) == [], 'a name without a value: skip the rule'
two = {'name': 'NC', 'values': ['240', '1920', '4080'], 'level': 'L3', 'share': 0.25, 'unit': 8, 'times': ['KC', 'NR']}
assert fit([two], {**start, 'KC': '64'}, N, C)[0] == {'setting': 'NC', 'value': '1920', 'bytes': 5898240, 'level': 'L3'}, 'two names: the product of both'
assert fit([{**KC, 'times': []}], start, N, {'L1': {'kb': 2}})[0]['value'] == '128', 'no names: only the unit counts'
