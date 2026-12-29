def contributions(events):
    result = {}
    for event in events:
        kind = event.get('kind')
        if kind == 'card.try':
            worker = event.get('worker')
            card = event.get('card')
            verdict = event.get('verdict')
            seconds = event.get('seconds', 0)
            written = event.get('written', 0)
            prompt = event.get('prompt', 0)
            if worker not in result:
                result[worker] = {
                    'done': 0,
                    'blocked': 0,
                    'tries': 0,
                    'first_try': 0,
                    'guided': 0,
                    'refused': 0,
                    'written': 0,
                    'read': 0,
                    'seconds': 0.0,
                    'cards': [],
                }
            r = result[worker]
            r['tries'] += 1
            r['seconds'] += float(seconds) if seconds is not None else 0.0
            r['written'] += int(written) if written is not None else 0
            r['read'] += int(prompt) if prompt is not None else 0
            if verdict == 'refused':
                r['refused'] += 1
        elif kind == 'card.done':
            worker = event.get('worker')
            card = event.get('card')
            tries = event.get('tries', 0)
            guided = event.get('guided', False)
            if worker not in result:
                result[worker] = {
                    'done': 0,
                    'blocked': 0,
                    'tries': 0,
                    'first_try': 0,
                    'guided': 0,
                    'refused': 0,
                    'written': 0,
                    'read': 0,
                    'seconds': 0.0,
                    'cards': [],
                }
            r = result[worker]
            r['done'] += 1
            if card not in r['cards']:
                r['cards'].append(card)
            if tries == 1 and not guided:
                r['first_try'] += 1
            if guided:
                r['guided'] += 1
        elif kind == 'card.blocked':
            worker = event.get('worker')
            card = event.get('card')
            if worker not in result:
                result[worker] = {
                    'done': 0,
                    'blocked': 0,
                    'tries': 0,
                    'first_try': 0,
                    'guided': 0,
                    'refused': 0,
                    'written': 0,
                    'read': 0,
                    'seconds': 0.0,
                    'cards': [],
                }
            result[worker]['blocked'] += 1
    for worker in result:
        result[worker]['seconds'] = round(result[worker]['seconds'], 1)
    return result


def totals(c):
    total_done = 0
    total_tries = 0
    total_written = 0
    total_read = 0
    total_seconds = 0.0
    for worker, data in c.items():
        total_done += data['done']
        total_tries += data['tries']
        total_written += data['written']
        total_read += data['read']
        total_seconds += data['seconds']
    share = {}
    if total_done > 0:
        for worker, data in c.items():
            share[worker] = round(data['done'] / total_done, 3)
    else:
        for worker in c:
            share[worker] = 0.0
    return {
        'done': total_done,
        'tries': total_tries,
        'written': total_written,
        'read': total_read,
        'seconds': round(total_seconds, 1),
        'share': share,
    }


def table(c):
    workers = sorted(c.keys(), key=lambda w: (-c[w]['done'], w))
    lines = ['| Worker | Tasks done | First try | With guidance | Blocked | Tries | Tokens written | Minutes |',
             '|---|---|---|---|---|---|---|---|']
    for worker in workers:
        data = c[worker]
        minutes = round(data['seconds'] / 60, 1)
        lines.append(
            f"| {worker} | {data['done']} | {data['first_try']} | {data['guided']} | {data['blocked']} | {data['tries']} | {data['written']} | {minutes:.1f} |"
        )
    return '\n'.join(lines)

