"""One structured activity log for everything: logs/events.jsonl. The monitor, the interface and the report read it."""
import json, os, time
from . import paths
FILE = paths.LOGS/'events.jsonl'
def emit(kind, **f):
    r = {'t': time.time(), 'at': time.strftime('%F %T'), 'kind': kind, 'pid': os.getpid(), **f}
    with open(FILE, 'a') as h: h.write(json.dumps(r, ensure_ascii=False)+'\n')
    return r
def read(last=200, kinds=None):
    if not FILE.exists(): return []
    out = []
    with open(FILE, 'rb') as h:
        h.seek(0, 2); n = h.tell(); h.seek(max(0, n-2_000_000)); lines = h.read().splitlines()
    for l in lines:
        try: r = json.loads(l)
        except ValueError: continue
        if not kinds or r['kind'] in kinds: out.append(r)
    return out[-last:]
