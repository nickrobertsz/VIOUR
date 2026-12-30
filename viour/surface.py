import statistics


def plan(size, block, share):
    n = size // block
    if n == 0:
        return []
    k = max(1, min(n, int(n * share)))
    return [(i * n // k) * block for i in range(k)]


def quantile(v, q):
    if not v:
        return None
    s = sorted(v)
    n = len(s)
    place = q * (n - 1)
    i = int(place)
    if i + 1 < n:
        frac = place - i
        return s[i] + (s[i + 1] - s[i]) * frac
    return s[i]


def regions(samples, block, gap):
    ok_ms = [ms for (_, ms, ok) in samples if ok]
    if ok_ms:
        median = statistics.median(ok_ms)
        limit = max(50.0, 10 * median)
    else:
        limit = 50.0

    bad = [(offset, ms, ok) for (offset, ms, ok) in samples if not ok or ms > limit]
    bad.sort(key=lambda x: x[0])

    regions_list = []
    if not bad:
        return regions_list

    current_start = None
    current_end = None
    current_errors = 0
    current_slow = 0

    for offset, ms, ok in bad:
        if current_start is None:
            current_start = offset
            current_end = offset + block
            current_errors = 0
            current_slow = 0
        else:
            if offset - current_end <= gap:
                current_end = offset + block
            else:
                regions_list.append({
                    'start': current_start,
                    'end': current_end,
                    'errors': current_errors,
                    'slow': current_slow,
                })
                current_start = offset
                current_end = offset + block
                current_errors = 0
                current_slow = 0

        if not ok:
            current_errors += 1
        else:
            current_slow += 1

    regions_list.append({
        'start': current_start,
        'end': current_end,
        'errors': current_errors,
        'slow': current_slow,
    })
    return regions_list


def summary(samples, block, gap):
    ok_samples = [(ms, offset) for (offset, ms, ok) in samples if ok]
    all_ms = [ms for (offset, ms, ok) in samples if ok]
    errors = sum(1 for (offset, ms, ok) in samples if not ok)

    if all_ms:
        sorted_ms = sorted(all_ms)
        n = len(sorted_ms)
        p50 = quantile(sorted_ms, 0.5)
        p99 = quantile(sorted_ms, 0.99)
        max_ms = sorted_ms[-1]
    else:
        p50 = None
        p99 = None
        max_ms = None

    if all_ms:
        total_ms = sum(all_ms)
        mb_s = len(all_ms) * block / 1e6 / (total_ms / 1000) if total_ms != 0 else None
    else:
        mb_s = None

    regions_list = regions(samples, block, gap)

    return {
        'blocks': len(samples),
        'errors': errors,
        'p50': p50,
        'p99': p99,
        'max': max_ms,
        'mb_s': mb_s,
        'regions': regions_list,
    }
