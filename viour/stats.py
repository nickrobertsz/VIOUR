import statistics
import random


def median(v):
    if not v:
        raise ValueError("median of empty list")
    return statistics.median(v)


def mad(v):
    return 1.4826 * statistics.median([abs(x - median(v)) for x in v])


def bootstrap_ratio(pairs, rounds=1000, seed=1):
    ratios = [c / b for b, c in pairs]
    rng = random.Random(seed)
    medians = [statistics.median(rng.choices(ratios, k=len(ratios))) for _ in range(rounds)]
    medians.sort()
    low = medians[int(0.025 * rounds)]
    high = medians[min(rounds - 1, int(0.975 * rounds))]
    return (medians[rounds // 2] if rounds % 2 == 1 else (medians[rounds // 2 - 1] + medians[rounds // 2]) / 2, low, high)


def verdict(pairs, min_gain=0.0):
    if len(pairs) < 3:
        return 'inconclusive'
    estimate, low, high = bootstrap_ratio(pairs)
    if high < 1 - min_gain:
        return 'faster'
    if low > 1 + min_gain:
        return 'slower'
    return 'inconclusive'
