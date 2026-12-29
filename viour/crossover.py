import math


def crossover(compare, low, high, steps=6, log=False):
    def call(x):
        return compare(x)

    ans_low = call(low)
    ans_high = call(high)
    calls = 2

    if ans_low == ans_high or ans_low == 'inconclusive' or ans_high == 'inconclusive':
        return {
            'found': False,
            'low': ans_low,
            'high': ans_high,
            'calls': calls,
        }

    a = low
    b = high
    inconclusive_pos = None

    for _ in range(steps):
        if log:
            mid = math.sqrt(a * b)
        else:
            mid = (a + b) / 2.0

        ans_mid = call(mid)
        calls += 1

        if ans_mid == 'inconclusive':
            inconclusive_pos = mid
            break

        if ans_mid == ans_low:
            a = mid
        else:
            b = mid

    if inconclusive_pos is not None:
        at = inconclusive_pos
    else:
        at = (a + b) / 2.0 if not log else math.sqrt(a * b)

    return {
        'found': True,
        'from': a,
        'to': b,
        'at': at,
        'low': ans_low,
        'high': ans_high,
        'calls': calls,
    }
