def median(v):
    if not v:
        return None
    v = sorted(v)
    n = len(v)
    if n % 2:
        return v[n // 2]
    return (v[n // 2 - 1] + v[n // 2]) / 2


def effect(runs, main, task):
    target_runs = [r for r in runs if r['main'] == main and r['task'] == task]
    if not target_runs:
        return None
    none_by_round = {}
    for r in runs:
        if r['main'] == main and r['task'] == 'none':
            none_by_round[r['round']] = r
    ratios = []
    p99s = []
    paces = []
    for r in target_runs:
        rnd = r['round']
        if rnd not in none_by_round:
            continue
        none = none_by_round[rnd]
        ratio = r['speed'] / none['speed']
        ratios.append(ratio)
        if r.get('p99_ms') is not None and none.get('p99_ms') is not None:
            p99s.append(r['p99_ms'] / none['p99_ms'])
        if r.get('pace') is not None:
            paces.append(r['pace'])
    if not ratios:
        return None
    keeps = median([r['speed'] for r in target_runs if r['round'] in none_by_round]) / median([none_by_round[r['round']]['speed'] for r in target_runs if r['round'] in none_by_round])
    # Wait, 'keeps' is median of speed / speed of the none run. 
    # Actually it says: 'keeps' = median of speed / speed of the none run
    # But there are multiple rounds. It likely means median of (speed / none_speed) per round?
    # Let's check the test: scene@small: 98/100=0.98, 200/200=1.0, 49/50=0.98. Median of these is 0.98.
    # So 'keeps' is median of the ratios.
    keeps = median(ratios)
    low = min(ratios) if ratios else None
    high = max(ratios) if ratios else None
    p99 = median(p99s) if p99s else None
    pace = min(paces) if paces else None
    return {
        'keeps': keeps,
        'low': low,
        'high': high,
        'p99': p99,
        'pace': pace,
        'rounds': len(ratios)
    }


def candidates(runs, main, kind):
    result = {}
    for r in runs:
        if r['main'] != main:
            continue
        task = r['task']
        if task == 'none':
            continue
        if '@' in task:
            k, chip = task.split('@', 1)
            if k == kind:
                e = effect(runs, main, task)
                if e is not None:
                    result[chip] = e
    return result


def choose(runs, main, kind, margin=0.03, min_pace=0.95):
    cands = candidates(runs, main, kind)
    if not cands:
        return {'chip': None, 'reason': 'no measurement', 'ranking': []}
    filtered = []
    for chip, e in cands.items():
        if e['pace'] is not None and e['pace'] < min_pace:
            continue
        cost = (1 - e['keeps']) + (max(0, e['p99'] - 1) * 0.1 if e['p99'] is not None else 0)
        filtered.append((chip, cost))
    if not filtered:
        return {'chip': None, 'reason': 'too slow', 'ranking': []}
    filtered.sort(key=lambda x: (x[1], x[0]))
    ranking = [(chip, round(cost, 4)) for chip, cost in filtered]
    best_cost = ranking[0][1]
    group = [chip for chip, cost in ranking if cost <= best_cost + margin]
    order = ['small', 'gna', 'big', 'cpu']
    chip = None
    for o in order:
        if o in group:
            chip = o
            break
    if chip is None:
        chip = ranking[0][0]
    if len(group) == 1:
        reason = 'measured'
    else:
        reason = 'equal'
    return {'chip': chip, 'reason': reason, 'ranking': ranking}


def table(runs, margin=0.03, min_pace=0.95):
    result = {}
    for r in runs:
        main = r['main']
        task = r['task']
        if task == 'none':
            continue
        if '@' in task:
            k, chip = task.split('@', 1)
            if main not in result:
                result[main] = {}
            if k not in result[main]:
                result[main][k] = choose(runs, main, k, margin, min_pace)
    return result

