import random


def median(v):
    if not v:
        raise ValueError("median of empty list")
    w = sorted(v)
    n = len(w)
    if n % 2:
        return w[n // 2]
    return (w[n // 2 - 1] + w[n // 2]) / 2


def mad(v):
    return 1.4826 * median([abs(x - median(v)) for x in v])


def bootstrap_ratio(pairs, rounds=1000, seed=1):
    ratios = [c / b for b, c in pairs]
    r = random.Random(seed)
    meds = []
    for _ in range(rounds):
        sample = [ratios[i] for i in random.sample(range(len(ratios)), len(ratios))]
        meds.append(median(sample))
    meds.sort()
    low = meds[int(0.025 * rounds)]
    high = meds[min(rounds - 1, int(0.975 * rounds))]
    return (median(meds), low, high)


def verdict(pairs, min_gain=0.0):
    if len(pairs) < 3:
        return "inconclusive"
    e, lo, hi = bootstrap_ratio(pairs)
    if hi < 1 - min_gain:
        return "faster"
    if lo > 1 + min_gain:
        return "slower"
    return "inconclusive"
