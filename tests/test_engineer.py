"""Patches of a worker, with a pretend worker and a pretend build: nothing is compiled or run."""
import sys, tempfile, unittest; from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viour import engineer, hints
SRC = 'int add(int a, int b) {\n\treturn a+b;\n}\n'
def block(new): return f'FILE: a.c\n<<<<<<< OLD\n\treturn a+b;\n=======\n\t{new}\n>>>>>>> NEW'
class H:
    def __init__(s, d): s.src = d/'src'; s.src.mkdir(); (s.src/'a.c').write_text(SRC); s.d = d; s.n = 0; s.a = {'output': 'out.ppm'}
    def build(s, c):        # this "compiler" gives the same program for a+b and b+a
        s.n += 1; o = s.d/f'b{s.n}'; o.mkdir(); t = c.get('files', {}).get('a.c', SRC); (o/'a.c').write_text(t); (o/'prog').write_text(t.replace('b+a', 'a+b')); (o/'.ok').write_text(str(s.n)); return o, ''
    def measure(s, c):
        t = c['files']['a.c']; return (None, {'verdict': 'REJECTED', 'why': 'wrong output'}) if '0;' in t else (None, {'verdict': 'FAILED TO EXECUTE', 'why': 'double free'}) if 'crash' in t else (1.0, None)
class Worker:
    name = 'pretend'; context = 20000
    def __init__(s, *answers): s.answers = list(answers); s.seen = []
    def chat(s, msgs, **k):
        s.seen.append(msgs); a = s.answers.pop(0) if s.answers else TimeoutError()
        if isinstance(a, Exception): raise a
        return {'text': a, 'total_s': 1, 'usage': {'completion_tokens': 5}}
class T(unittest.TestCase):
    def setUp(s): s.t = tempfile.TemporaryDirectory(); s.h = H(Path(s.t.name))
    def tearDown(s): s.t.cleanup()
    def go(s, w, ideas=()):
        x = NS(h=s.h, app={'ideas': list(ideas), 'name': 'toy', 'kind': 'program', 'sources': ['a.c'], 'dims': {}}, worker=w, refs=[], profile=None, f={'cores': 4, 'threads': 8}, base={'dims': {}}, files={}, why={}, left=lambda: 1000, tick=lambda: None, on=lambda e: None); engineer.patches(x); return x
    def test_same_machine_code_is_no_patch(s):
        w = Worker(block('return b+a;'), block('return a|b;')); x = s.go(w)
        s.assertEqual(list(x.files), ['pretend-1']); s.assertEqual(x.patch_log[0]['tries'], 2); s.assertIn('exactly the same program', w.seen[1][-1]['content'])
    def test_shared_text_stands_in_the_system_turn(s):
        w = Worker(block('return a|b;'), block('return a^b;')); s.go(w)
        s.assertEqual(len({m[0]['content'] for m in w.seen}), 1); s.assertIn(SRC, w.seen[0][0]['content']); s.assertNotIn(SRC, w.seen[0][1]['content'])
    def test_late_worker(s): s.assertEqual(s.go(Worker()).patch_log[0]['state'], 'out of time')
    def test_other_files_are_refused(s): x = s.go(Worker(block('return 1;').replace('a.c', '../b.c'))); s.assertEqual(x.files, {})
    def test_wrong_results_and_crashes_are_told(s):
        w = Worker(block('return 0;'), block('return crash();'), block('return a|b;')); x = s.go(w); s.assertEqual(x.patch_log[0]['tries'], 3); s.assertEqual(list(x.files), ['pretend-1'])
        s.assertIn('result of the program is wrong', w.seen[1][-1]['content']); s.assertIn('double free', w.seen[2][-1]['content'])
    def test_named_changes_come_first(s):
        w = Worker(block('return a|b;'), block('return a^b;')); x = s.go(w, [{'id': 'or', 'file': 'a.c', 'change': 'Use | here.'}])
        s.assertIn('Use | here.', w.seen[0][1]['content']); s.assertEqual([l['task'] for l in x.patch_log[:2]], ['or', 'own idea'])
    def test_one_file_name_for_several_blocks(s):
        """The shape of Dory's right answer that was thrown away: FILE once, then all blocks."""
        two = block('return a|b;')+'\n\n<<<<<<< OLD\nint add(int a, int b) {\n=======\nint add(int b, int a) {\n>>>>>>> NEW'
        for t in (two, two.split('\n', 1)[1]): s.assertEqual(engineer.apply(t, {'a.c': SRC}, ['a.c'])['a.c'], 'int add(int b, int a) {\n\treturn a|b;\n}\n')
        x = s.go(Worker(two)); s.assertEqual(len(x.files['pretend-1']), 2); s.assertEqual({b[0] for b in x.files['pretend-1']}, {'a.c'})
        with s.assertRaisesRegex(engineer.Bad, 'no FILE line'): engineer.apply(two.split('\n', 1)[1], {'a.c': SRC, 'b.c': SRC}, ['a.c', 'b.c'])
        with s.assertRaisesRegex(engineer.Bad, '2 edit blocks, but only 1'): engineer.apply(two.replace('\n>>>>>>> NEW', '', 1) if two.count('>>>>>>> NEW') == 1 else two.rsplit('\n>>>>>>> NEW', 1)[0], {'a.c': SRC}, ['a.c'])
    def test_the_end_marker_in_the_middle(s):
        """Dory's third CUDA block, three times in a row. A block without any new part stays unreadable."""
        odd = block('return a|b;').replace('=======', '>>>>>>> NEW'); s.assertEqual(engineer.apply(odd, {'a.c': SRC}, ['a.c'])['a.c'], SRC.replace('a+b', 'a|b'))
        first = '<<<<<<< OLD\nint add(int a, int b) {\n=======\nint add(int b, int a) {\n>>>>>>> NEW\n'
        for t in ('FILE: a.c\n'+first+odd, odd+'\n'+first): s.assertEqual(engineer.apply(t, {'a.c': SRC}, ['a.c'])['a.c'], 'int add(int b, int a) {\n\treturn a|b;\n}\n')
        cut = 'FILE: a.c\n<<<<<<< OLD\n\treturn a+b;\n>>>>>>> NEW\n'
        for t in (cut, cut+first, first+cut):
            with s.assertRaisesRegex(engineer.Bad, 'can be read'): engineer.apply(t, {'a.c': SRC}, ['a.c'])
    def test_shader_hints(s):
        s.assertIn('no pointers', hints.explain("ERROR: matmul.comp:18: '' :  syntax error, unexpected STAR, expecting COMMA or SEMICOLON")); s.assertIn('InA is the name of a buffer block', hints.explain("ERROR: matmul.comp:18: 'InA' : cannot be used (maybe an instance name is needed) "))
    def test_not_found_shows_the_real_lines(s):
        w = Worker(block('return a|b;').replace('return a+b;', 'return a + b;'), block('return a|b;')); s.go(w); s.assertIn('copy them exactly:\n\treturn a+b;', w.seen[1][-1]['content'])
    def test_hint_writes_the_line(s):
        for q in ('‘’', "''"): s.assertIn('x[ i ] = *( p + i );', hints.cpp(f"a.c:1:2: error: incompatible types when assigning to type {q[0]}double{q[1]} from type {q[0]}double *{q[1]}\n    1 |   x[ i ] = p + i;\n")[0])
        s.assertEqual(hints.cpp("error: assigning to 'int' from 'double *'\n 1 | x = p;"), [])
    def test_hint_for_a_forgotten_call(s):
        e = 'blur.cu(43): error: identifier "blur" is undefined\n          blur<<<grid, block>>>(a, b);\n          ^\n'; s.assertIn('Line 43 of blur.cu still uses `blur`', hints.cpp(e)[0]); s.assertEqual(hints.cpp('all is well'), [])
unittest.main()
