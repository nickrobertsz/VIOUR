"""Changes to the system after an update: tried on an invented system, never on the real one. The last test builds a real, empty module when development files are there; it is never loaded."""
import json, os, sys, tempfile, unittest; from pathlib import Path
T = Path(tempfile.mkdtemp(prefix='viour-update-')); os.environ['VIOUR_STATE'] = str(T/'state'); os.environ['VIOUR_LOGS'] = str(T/'logs')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour import sandbox, update
REAL = update.MODULES; A, B = '6.1.0-1.x', '6.2.0-1.x'; ID = '0'*32
DIFF = '--- a/kernel/x.c\n+++ b/kernel/x.c\n@@ -1,3 +1,3 @@\n int a;\n-int b = 1;\n+int b = 2;\n int c;\n'
def put(p, s): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s)
class Case(unittest.TestCase):
    def setUp(s):
        s.d = Path(tempfile.mkdtemp(dir=T)); update.MODULES = s.d/'modules'; update.BOOT = s.d/'boot'; update.DIR = s.d/'patches'; update.OUT = s.d/'out'; update.PCI = s.d/'pci'; s.verm = {}
        update.modinfo = lambda k, f: s.verm.get(Path(k).name, Path(k).relative_to(update.MODULES).parts[0] if update.MODULES in Path(k).parents else None); update.platform.release = lambda: A
        for r in (A, B):
            put(update.MODULES/r/'modules.dep', ''); put(update.MODULES/r/'vmlinuz', 'image '+r); put(update.MODULES/r/'extra'/'gpu.ko', ''); put(update.MODULES/r/'build'/'Makefile', ''); put(update.BOOT/ID/r/'linux', 'image '+r); put(update.BOOT/ID/r/'initrd', 'x'*(2 << 20))
    def bad(s): return [(x['kernel'], x['text']) for x in update.audit() if x['level'] == 'problem']
    def patch(s, **k): put(update.DIR/'one'/'patch.json', json.dumps({'title': 't', 'author': 'Claude', **k})); return update.load()[0]
    def tree(s, r, t): put(update.paths.STATE/'sources'/('linux-'+r)/'kernel'/'x.c', t)
    def source(s, **k): put(update.DIR/'one'/'c.diff', DIFF); return s.patch(kind='source', source='linux-{version}', diff='c.diff', **k)
class Audit(Case):
    def test_a_sound_system(s): s.assertEqual(s.bad(), [])
    def test_wrong_image(s): put(update.BOOT/ID/B/'linux', 'image '+A); s.assertIn('NOT the one', s.bad()[0][1])
    def test_module_of_another_kernel(s): s.verm['gpu.ko'] = A; s.assertEqual([k for k, _ in s.bad()], [B])
    def test_missing_initramfs(s): (update.BOOT/ID/B/'initrd').unlink(); s.assertEqual(s.bad(), [(B, 'no initramfs found under /boot')])
    def test_running_kernel_without_modules(s): update.platform.release = lambda: '9.9.9'; s.assertTrue(any('running' in t for _, t in s.bad()))
    def test_no_way_back(s): import shutil; shutil.rmtree(update.MODULES/B); s.assertTrue(any('no way back' in t for _, t in s.bad()))
    def test_leftovers_are_only_warnings(s): (update.MODULES/'5.0.0-1.x').mkdir(); (update.BOOT/ID/'4.0').mkdir(); s.assertEqual(s.bad(), []); s.assertEqual(sum(x['level'] == 'warning' for x in update.audit()), 2)
class Changes(Case):
    def test_source(s):
        p = s.source(critical=False); s.tree('6.1.0', 'int a;\nint b = 1;\nint c;\n'); s.assertEqual(update.attempt(p, A)[0], 'NEEDS NEW MEASUREMENT'); s.assertIn('b = 2', (update.OUT/'staged'/A/'one'/'files'/'kernel'/'x.c').read_text())
        s.assertIn('b = 1', (update.paths.STATE/'sources'/'linux-6.1.0'/'kernel'/'x.c').read_text(), 'the source itself stays as it is')
        s.tree('6.2.0', 'int a;\nint b = 2;\nint c;\n'); s.assertEqual(update.attempt(p, B)[0], 'ALREADY INCLUDED'); s.tree('6.2.0', 'int a;\nint b = 7;\nint c;\n'); s.assertEqual(update.attempt(p, B)[0], 'CONFLICT')
    def test_a_diff_cannot_leave_the_source(s):
        put(update.DIR/'one'/'c.diff', DIFF.replace('kernel/x.c', '../../x.c')); p = s.patch(kind='source', source='linux-{version}', diff='c.diff'); s.tree('6.1.0', ''); s.assertRaises(sandbox.Refused, update.attempt, p, A); s.assertEqual(update.prepare()['patches'][0]['state'], 'REFUSED')
    def test_only_where_it_belongs(s): s.assertEqual(update.attempt(s.source(kernels=['6.2', '6.3']), A)[0], 'NOT FOR THIS KERNEL'); s.assertEqual(update.attempt(s.source(pci=['8086:9a11']), A)[0], 'NOT FOR THIS MACHINE')
    def test_review_and_measurement(s):
        s.tree('6.1.0', 'int a;\nint b = 1;\nint c;\n'); go = lambda **k: update.attempt(s.source(**k), A); s.assertEqual(go(), ('NOT REVIEWED', 'no independent review')); d = update.digest(s.source())
        s.assertIn('own author', go(review={'by': 'claude', 'verdict': 'approved', 'digest': d})[1]); s.assertIn('changed', go(review={'by': 'Codex', 'verdict': 'approved', 'digest': 'old'})[1]); R = {'by': 'Codex', 'verdict': 'approved', 'digest': d}
        s.assertEqual(go(review=R)[0], 'NEEDS NEW MEASUREMENT'); s.assertEqual(go(review=R, measured={'kernel': B, 'digest': d})[0], 'NEEDS NEW MEASUREMENT'); s.assertEqual(go(review=R, measured={'kernel': A, 'digest': d})[0], 'READY')
    def test_setting(s):
        f = s.d/'sched'; f.write_text('[none] kyber bfq\n'); p = lambda d: s.patch(kind='setting', path=str(f), value='kyber', default=d, critical=False); s.assertIn('never measured', update.attempt(p('none'), A)[1]); s.assertIn('now uses none', update.attempt(p('bfq'), A)[1]); s.assertEqual(f.read_text(), '[none] kyber bfq\n')
class Noticing(Case):
    def test_waits_until_the_update_is_over(s):
        l = update.Look(every=10); s.assertFalse(l.step(0, False)); s.assertTrue(l.step(10, False)); s.assertFalse(l.step(20, False)); put(update.MODULES/B/'vmlinuz', 'half'); s.assertFalse(l.step(30, False)); put(update.MODULES/B/'vmlinuz', 'whole'); s.assertFalse(l.step(40, False)); s.assertFalse(l.step(50, True)); s.assertTrue(l.step(51, False)); s.assertEqual([x['what'] for x in update.last()['changed']], ['kernel '+B])
class Real(Case):
    def test_build(s):
        have = [r.name for r in REAL.glob('*') if (r/'build'/'Makefile').exists()]
        if not have: s.skipTest('no development files')
        import importlib; importlib.reload(update); update.DIR = s.d/'patches'; update.OUT = s.d/'out'; put(update.DIR/'one'/'files'/'Makefile', 'obj-m := viour_empty.o\n'); src = update.DIR/'one'/'files'/'viour_empty.c'
        put(src, '#include <linux/module.h>\nstatic int __init a(void) { return 0; }\nstatic void __exit b(void) { }\nmodule_init(a);\nmodule_exit(b);\nMODULE_LICENSE("GPL");\nMODULE_DESCRIPTION("test, never loaded");\n'); p = s.patch(kind='module')
        for r in have: v = update.attempt(p, r); s.assertEqual(v, ('NOT REVIEWED', 'no independent review'), r); s.assertTrue((update.OUT/'staged'/r/'one'/'SHA256').read_text())
        src.write_text(src.read_text().replace('return 0', 'return no_such_function()')); s.assertEqual(update.attempt(p, have[0])[0], 'BUILD FAILED')
unittest.main()
