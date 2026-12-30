def fit(rules, start, numbers, caches):
    now = dict(start)
    out = []
    for rule in rules:
        level = rule['level']
        if level not in caches or caches[level]['kb'] == 0:
            continue
        times = []
        ok = True
        for t in rule['times']:
            if t in now:
                times.append(int(now[t]))
            else:
                if t not in numbers:
                    ok = False
                    break
                s = list(numbers[t].keys())[0]
                if s not in now or now[s] not in numbers[t][s]:
                    ok = False
                    break
                times.append(numbers[t][s][now[s]])
        if not ok:
            continue
        size = rule['unit'] * (1 if not times else 1)
        for v in times:
            size *= v
        room = rule['share'] * caches[level]['kb'] * 1024
        vals = [int(v) for v in rule['values']]
        best = None
        for v in vals:
            if v * size <= room:
                if best is None or v > best:
                    best = v
        if best is None:
            best = min(vals)
        now[rule['name']] = str(best)
        out.append({'setting': rule['name'], 'value': str(best), 'bytes': best * size, 'level': level})
    return out
