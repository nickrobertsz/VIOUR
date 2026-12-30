def quantile(v, q):
    if not v:
        return None
    w = sorted(v)
    n = len(w)
    p = q * (n - 1)
    a = int(p)
    b = a + 1
    if b >= n:
        return w[a]
    frac = p - a
    return w[a] + frac * (w[b] - w[a])


def low_fps(ms, share):
    if not ms:
        return None
    k = max(1, int(len(ms) * share))
    w = sorted(ms, reverse=True)[:k]
    return 1000.0 / sum(w) / k


def stutters(ms, factor=2.0, window=30):
    out = []
    for i in range(1, len(ms)):
        start = max(0, i - window)
        sub = ms[start:i]
        if not sub:
            continue
        med = quantile(sub, 0.5)
        if med is None:
            continue
        if ms[i] > factor * med:
            out.append(i)
    return out


def summary(ms):
    if not ms:
        return {'frames': 0}
    n = len(ms)
    total = sum(ms)
    p50 = quantile(ms, 0.5)
    p99 = quantile(ms, 0.99)
    p999 = quantile(ms, 0.999)
    low1 = low_fps(ms, 0.01)
    low01 = low_fps(ms, 0.001)
    st = stutters(ms)
    jitter = sum(abs(ms[i] - ms[i - 1]) for i in range(1, n)) / (n - 1) if n > 1 else 0.0
    return {
        'frames': n,
        'fps': 1000.0 * n / total,
        'p50': p50,
        'p99': p99,
        'p999': p999,
        'low1': low1,
        'low01': low01,
        'stutters': len(st),
        'jitter': jitter,
    }
