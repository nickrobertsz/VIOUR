from viour.claims import find_claims, suspicion
t = """# Turbo
Makes everything 1,000x faster!
On a 1920x1080 screen with 4x4 blocks at 0x10 in v2.0 nothing is claimed.
Measured: 12.5% less time (20 ms instead of 22.9 ms).
May give up to 45 % less memory and is 3 times faster.
The candle is a scan of a canal.
"""
c = find_claims(t); assert [(x['kind'], x['value'], x['line']) for x in c] == [('factor', 1000.0, 2), ('percent', 12.5, 4), ('percent', 45.0, 5), ('factor', 3.0, 5)], c
assert c[0]['sentence'] == 'Makes everything 1,000x faster!'; assert [x['hedged'] for x in c] == [False, False, True, True], c; assert [x['measured'] for x in c] == [False, True, False, False], c
assert suspicion(c[0]) == 'high' and suspicion(c[1]) == 'low' and suspicion(c[2]) == 'medium' and suspicion(c[3]) == 'high', [suspicion(x) for x in c]
assert find_claims('') == []; assert [x['value'] for x in find_claims('2.5x and 10x.')] == [2.5, 10.0]
assert [x['value'] for x in find_claims('10%,20% and 1,500x')] == [10.0, 20.0, 1500.0], ('a comma between two claims is not part of a number', find_claims('10%,20% and 1,500x'))
