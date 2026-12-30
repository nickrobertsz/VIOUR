def moves(space, best, ordered, seen):
    def key(d):
        return tuple(sorted(d.items()))

    def steps(s):
        vals = space[s]
        cur = best.get(s)
        if cur not in vals:
            return []
        idx = vals.index(cur)
        out = []
        if idx < len(vals) - 1:
            out.append((s, vals[idx + 1], 'up'))
        if idx > 0:
            out.append((s, vals[idx - 1], 'down'))
        return out

    def apply(change):
        d = {**best, **change}
        if key(d) not in seen:
            return change
        return None

    result = []
    for s in ordered:
        for _s, v, _d in steps(s):
            change = apply({s: v})
            if change is not None:
                result.append(change)

    for i in range(len(ordered)):
        for j in range(i + 1, len(ordered)):
            a, b = ordered[i], ordered[j]
            steps_a = steps(a)
            steps_b = steps(b)
            for s_a, v_a, d_a in steps_a:
                for s_b, v_b, d_b in steps_b:
                    if d_a == 'up' and d_b == 'down':
                        change = apply({a: v_a, b: v_b})
                        if change is not None:
                            result.append(change)
                    elif d_a == 'down' and d_b == 'up':
                        change = apply({a: v_a, b: v_b})
                        if change is not None:
                            result.append(change)

    return result

