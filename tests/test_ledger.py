import sys; from pathlib import Path as _P; sys.path.insert(0, str(_P(__file__).resolve().parents[1]))
import sqlite3, tempfile, unittest
from pathlib import Path
from viour.ledger import Ledger
class T(unittest.TestCase):
    def setUp(s): s.d = tempfile.TemporaryDirectory(); s.l = Ledger(Path(s.d.name)/'l.sqlite')
    def tearDown(s): s.l.db.close(); s.d.cleanup()
    def test_only_independent_evidence_verifies(s):
        c = s.l.claim('O3 is faster', author='dory'); s.assertEqual(s.l.state(c), 'unverified'); s.l.evidence(c, 'dory', 'supports', data={'confidence': 0.99}); s.assertEqual(s.l.state(c), 'unverified')
        s.l.evidence(c, 'harness', 'supports'); s.assertEqual(s.l.state(c), 'unverified', 'evidence without an experiment proves nothing'); e = s.l.experiment('x', {}, {}); s.l.evidence(c, 'harness', 'supports', e); s.assertEqual(s.l.state(c), 'verified'); s.assertEqual(len(s.l.get(c)['evidence']), 3)
    def test_contaminated(s):
        c = s.l.claim('x'); e = s.l.experiment('x', {}, {}, 'another program used the GPU'); s.l.evidence(c, 'harness', 'supports', e); s.assertEqual(s.l.state(c), 'inconclusive')
    def test_failure_kinds_differ(s):
        e = s.l.experiment('x', {}, {}); a, b = s.l.claim('a'), s.l.claim('b'); s.l.evidence(a, 'harness', 'build_failed', e); s.l.evidence(b, 'harness', 'no_gain', e); s.assertEqual((s.l.state(a), s.l.state(b)), ('failed', 'contradicted')); s.assertIn('nothing about the technique', s.l.get(a)['history'][-1]['reason']); s.assertIn('this hardware', s.l.get(b)['history'][-1]['reason'])
    def test_invalidation_follows_dependencies(s):
        e = s.l.experiment('x', {}, {}); a = s.l.claim('a', depends=[('driver', 'gpu0', '1')]); b = s.l.claim('b', depends=[('claim', a, 'verified')]); c = s.l.claim('c', depends=[('driver', 'gpu0', '2')])
        for x in (a, b, c): s.l.evidence(x, 'benchmark', 'supports', e)
        s.assertEqual(set(s.l.invalidate('driver', 'gpu0', '2')), {a, b}); s.assertEqual([s.l.state(x) for x in (a, b, c)], ['invalidated', 'invalidated', 'verified']); s.assertEqual([h['state'] for h in s.l.get(a)['history']], ['unverified', 'verified', 'invalidated'])
    def test_history_is_kept(s):
        c = s.l.claim('x'); e = s.l.experiment('x', {}, {}); s.l.evidence(c, 'harness', 'supports', e)
        for q in ('DELETE FROM claim', 'DELETE FROM evidence', "UPDATE evidence SET outcome='supports'", "UPDATE state SET state='verified'", 'DELETE FROM state'):
            with s.assertRaises(sqlite3.IntegrityError): s.l.db.execute(q)
if __name__ == '__main__': unittest.main()
