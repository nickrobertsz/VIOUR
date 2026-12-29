import math
import statistics


def finish(input_ready, transfer_in, execute, transfer_out, sync, start=None):
    if start is None:
        start = input_ready
    else:
        start = max(input_ready, start)
    return start + transfer_in + execute + transfer_out + sync


def latest_start(deadline, transfer_in, execute, transfer_out, sync):
    return deadline - (transfer_in + execute + transfer_out + sync)


def classify(offset, frame_ms, input_kind):
    if input_kind == 'current':
        return {'legal': offset >= 0, 'stale_frames': 0}
    if input_kind == 'previous':
        if offset >= 0:
            return {'legal': True, 'stale_frames': 0}
        return {'legal': True, 'stale_frames': math.ceil(-offset / frame_ms)}
    if input_kind == 'predicted':
        return {'legal': True, 'stale_frames': 0}
    if input_kind == 'independent':
        return {'legal': True, 'stale_frames': 0}
    raise ValueError(input_kind)


def summary(rows):
    groups = {}
    for row in rows:
        offset = row['offset']
        groups.setdefault(offset, []).append(row)
    result = []
    for offset in sorted(groups):
        frames = groups[offset]
        n = len(frames)
        missed = sum(1 for r in frames if r['missed'])
        result.append({
            'offset': offset,
            'n': n,
            'median_ms': statistics.median([r['frame_ms'] for r in frames]),
            'missed': missed / n if n else 0.0,
        })
    return result


def best(summary_rows, max_missed=0.0):
    candidates = []
    for row in summary_rows:
        if row['missed'] <= max_missed:
            candidates.append(row)
    if not candidates:
        return None
    best_row = min(candidates, key=lambda r: (r['median_ms'], abs(r['offset'])))
    return best_row
