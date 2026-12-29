"""NURE2 evidence ledger: append-only claims, evidence and state changes in SQLite.
A claim becomes 'verified' only through evidence of an independent source (the harness or the benchmark), never through its author or a model's confidence. History is never rewritten: every change of state is a row of its own."""
import json, sqlite3, threading, time, uuid
from contextlib import contextmanager
from . import paths
KINDS = ('measurement', 'fact', 'hypothesis', 'recommendation')
STATES = ('observed', 'unverified', 'verified', 'contradicted', 'failed', 'inconclusive', 'invalidated')
OUTCOMES = ('supports', 'contradicts', 'inconclusive', 'build_failed', 'run_failed', 'no_gain', 'incorrect')
INDEPENDENT = ('harness', 'benchmark')
SCHEMA = '''
CREATE TABLE IF NOT EXISTS claim(id TEXT PRIMARY KEY, created REAL, kind TEXT, statement TEXT, mechanism TEXT, origin TEXT, author TEXT, source TEXT, source_hash TEXT, license TEXT, app TEXT, app_hash TEXT, hardware TEXT, driver TEXT, conditions TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, claim TEXT REFERENCES claim(id), created REAL, producer TEXT, outcome TEXT, experiment TEXT, data TEXT, uncertainty TEXT, hardware TEXT);
CREATE TABLE IF NOT EXISTS state(n INTEGER PRIMARY KEY AUTOINCREMENT, claim TEXT REFERENCES claim(id), created REAL, state TEXT, reason TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS depends(claim TEXT REFERENCES claim(id), on_kind TEXT, on_key TEXT, on_value TEXT);
CREATE TABLE IF NOT EXISTS experiment(id TEXT PRIMARY KEY, created REAL, name TEXT, config TEXT, result TEXT, contaminated TEXT);
CREATE INDEX IF NOT EXISTS i1 ON evidence(claim); CREATE INDEX IF NOT EXISTS i2 ON state(claim); CREATE INDEX IF NOT EXISTS i3 ON depends(on_kind, on_key);
CREATE TRIGGER IF NOT EXISTS keep_claim BEFORE DELETE ON claim BEGIN SELECT RAISE(ABORT, 'the ledger keeps its history'); END;
CREATE TRIGGER IF NOT EXISTS keep_evidence BEFORE DELETE ON evidence BEGIN SELECT RAISE(ABORT, 'the ledger keeps its history'); END;
CREATE TRIGGER IF NOT EXISTS fixed_evidence BEFORE UPDATE ON evidence BEGIN SELECT RAISE(ABORT, 'evidence is never changed'); END;
CREATE TRIGGER IF NOT EXISTS fixed_claim BEFORE UPDATE ON claim BEGIN SELECT RAISE(ABORT, 'claims are never changed'); END;
CREATE TRIGGER IF NOT EXISTS keep_state BEFORE DELETE ON state BEGIN SELECT RAISE(ABORT, 'the ledger keeps its history'); END;
CREATE TRIGGER IF NOT EXISTS fixed_state BEFORE UPDATE ON state BEGIN SELECT RAISE(ABORT, 'states are never changed'); END;
'''
def _j(v): return json.dumps(v, sort_keys=True, ensure_ascii=False)
class Ledger:
    def __init__(s, file=None):
        s.file = str(file or paths.STATE/'ledger.sqlite'); s.lock = threading.RLock(); s.db = sqlite3.connect(s.file, check_same_thread=False, isolation_level=None, timeout=30); s.db.row_factory = sqlite3.Row; s.db.executescript('PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;'+SCHEMA)
    @contextmanager
    def tx(s):
        with s.lock:
            s.db.execute('BEGIN IMMEDIATE')
            try: yield s.db; s.db.execute('COMMIT')
            except BaseException: s.db.execute('ROLLBACK'); raise
    def claim(s, statement, kind='hypothesis', author='', origin='', mechanism='', source='', source_hash='', license='', app='', app_hash='', hardware=None, driver='', conditions=None, depends=(), expires=None):
        if kind not in KINDS: raise ValueError(kind)
        i = 'C-'+uuid.uuid4().hex[:10]
        with s.tx() as d:
            d.execute('INSERT INTO claim VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (i, time.time(), kind, statement, mechanism, origin, author, source, source_hash, license, app, app_hash, _j(hardware or {}), driver, _j(conditions or {}), expires))
            d.executemany('INSERT INTO depends VALUES(?,?,?,?)', [(i, k, key, str(v)) for k, key, v in depends])
            d.execute('INSERT INTO state(claim,created,state,reason,evidence) VALUES(?,?,?,?,?)', (i, time.time(), 'observed' if kind == 'measurement' and origin in INDEPENDENT else 'unverified', 'new', None))
        return i
    def experiment(s, name, config, result, contaminated=''):
        i = 'E-'+uuid.uuid4().hex[:10]
        with s.tx() as d: d.execute('INSERT INTO experiment VALUES(?,?,?,?,?,?)', (i, time.time(), name, _j(config), _j(result), contaminated))
        return i
    def evidence(s, claim, producer, outcome, experiment='', data=None, uncertainty=None, hardware=None):
        """Adds evidence and derives the new state. A producer that is not independent can never verify anything."""
        if outcome not in OUTCOMES: raise ValueError(outcome)
        c = s.get(claim)
        if not c: raise KeyError(claim)
        dirty = False
        if experiment:
            r = s.db.execute('SELECT contaminated FROM experiment WHERE id=?', (experiment,)).fetchone()
            if not r: raise KeyError(experiment)
            dirty = bool(r['contaminated'])
        i = 'V-'+uuid.uuid4().hex[:10]; trusted = producer in INDEPENDENT and producer != c['author'] and bool(experiment) and not dirty
        new = {'supports': 'verified', 'contradicts': 'contradicted', 'incorrect': 'contradicted', 'no_gain': 'contradicted', 'inconclusive': 'inconclusive', 'build_failed': 'failed', 'run_failed': 'failed'}[outcome]
        why = {'supports': 'independent measurement supports it', 'contradicts': 'independent measurement contradicts it', 'incorrect': 'the results were wrong', 'no_gain': 'no measurable gain on this hardware under these conditions', 'inconclusive': 'the difference is inside the uncertainty', 'build_failed': 'this implementation did not build: says nothing about the technique', 'run_failed': 'this implementation did not run: says nothing about the technique'}[outcome]
        with s.tx() as d:
            d.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?,?)', (i, claim, time.time(), producer, outcome, experiment, _j(data or {}), _j(uncertainty or {}), _j(hardware or {})))
            if trusted or outcome in ('build_failed', 'run_failed') and producer in INDEPENDENT: d.execute('INSERT INTO state(claim,created,state,reason,evidence) VALUES(?,?,?,?,?)', (claim, time.time(), new, why, i))
            elif dirty: d.execute('INSERT INTO state(claim,created,state,reason,evidence) VALUES(?,?,?,?,?)', (claim, time.time(), 'inconclusive', 'the measurement was contaminated', i))
        return i
    def invalidate(s, on_kind, on_key, now, reason=''):
        """Something that conclusions depend on has a new value: every conclusion that relied on another value is invalidated, together with what depends on it."""
        out = []; todo = [(on_kind, on_key, str(now))]
        while todo:
            k, key, v = todo.pop()
            for r in s.db.execute('SELECT claim FROM depends WHERE on_kind=? AND on_key=? AND on_value<>?', (k, key, v)).fetchall():
                c = r['claim']
                if c in out or s.state(c) == 'invalidated': continue
                with s.tx() as d: d.execute('INSERT INTO state(claim,created,state,reason,evidence) VALUES(?,?,?,?,?)', (c, time.time(), 'invalidated', reason or f'{k} {key} is now {v}', None))
                out.append(c); todo.append(('claim', c, 'invalidated'))
        return out
    def state(s, claim):
        r = s.db.execute('SELECT state FROM state WHERE claim=? ORDER BY n DESC LIMIT 1', (claim,)).fetchone(); return r['state'] if r else None
    def get(s, claim):
        with s.lock:
            r = s.db.execute('SELECT * FROM claim WHERE id=?', (claim,)).fetchone()
            if not r: return None
            c = dict(r); c['hardware'] = json.loads(c['hardware']); c['conditions'] = json.loads(c['conditions']); c['history'] = [dict(x) for x in s.db.execute('SELECT created,state,reason,evidence FROM state WHERE claim=? ORDER BY n', (claim,))]; c['state'] = c['history'][-1]['state']
            if c['expires'] and time.time() > c['expires'] and c['state'] in ('verified', 'observed'): c['state'] = 'invalidated'
            c['evidence'] = [{**dict(x), 'data': json.loads(x['data']), 'uncertainty': json.loads(x['uncertainty'])} for x in s.db.execute('SELECT * FROM evidence WHERE claim=? ORDER BY created', (claim,))]; c['depends'] = [dict(x) for x in s.db.execute('SELECT on_kind,on_key,on_value FROM depends WHERE claim=?', (claim,))]; return c
    def find(s, state=None, app=None, kind=None, limit=500):
        with s.lock: ids = [r['id'] for r in s.db.execute('SELECT id FROM claim WHERE (?1 IS NULL OR app=?1) AND (?2 IS NULL OR kind=?2) ORDER BY created DESC LIMIT ?3', (app, kind, limit))]
        r = [s.get(i) for i in ids]; return [c for c in r if not state or c['state'] == state]
    def counts(s):
        n = {}
        for c in s.find(limit=100000): n[c['state']] = n.get(c['state'], 0)+1
        return n
