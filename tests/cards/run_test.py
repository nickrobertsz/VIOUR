"""Runs a test and says in words which part of an assert failed: got and expected. A small model cannot repair 'AssertionError'."""
import ast, sys, traceback
f = sys.argv[1]; src = open(f).read(); sys.argv = sys.argv[1:]; g = {'__name__': '__main__', '__file__': f}
def show(v): t = repr(v); return t if len(t) < 700 else t[:700]+'...'
def parts(n):
    if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.And):
        for v in n.values: yield from parts(v)
    else: yield n
try:
    exec(compile(src, f, 'exec'), g)
    # Checks inside test_ functions count only when somebody calls them. For one glorious hour nobody did, and everything passed.
    for k, v in list(g.items()):
        if k.startswith('test_') and callable(v): v()
    if not any(isinstance(n, ast.Assert) for n in ast.walk(ast.parse(src))): sys.exit('this test checks nothing')
except AssertionError as e:
    tb = e.__traceback__
    while tb and tb.tb_frame.f_code.co_filename != f: tb = tb.tb_next
    while tb and tb.tb_next and tb.tb_next.tb_frame.f_code.co_filename == f: tb = tb.tb_next
    line, _, col, _ = list(tb.tb_frame.f_code.co_positions())[tb.tb_lasti//2]; env = {**tb.tb_frame.f_globals, **tb.tb_frame.f_locals}; a = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assert) and (n.lineno, n.col_offset) <= (line, col or 0) and (line, col or 0) <= (n.end_lineno, n.end_col_offset)]
    print(f'Line {line} of the test failed.', *(['It says: '+str(e)[:900]] if e.args else []))
    for n in parts(a[-1].test) if a else ():
        try:
            if eval(compile(ast.Expression(n), f, 'eval'), env): continue
            print('Not true: '+ast.unparse(n)[:500])
            if isinstance(n, ast.Compare) and len(n.ops) == 1: print('  left side gives  '+show(eval(compile(ast.Expression(n.left), f, 'eval'), env))); print('  right side gives '+show(eval(compile(ast.Expression(n.comparators[0]), f, 'eval'), env)))
            else:
                for c in [c for c in ast.walk(n) if isinstance(c, ast.Call)][:3]: print(f'  {ast.unparse(c)[:200]} gives '+show(eval(compile(ast.Expression(c), f, 'eval'), env)))
            break
        except Exception as x: print('  '+repr(x)[:200]); break
    sys.exit(1)
except Exception: traceback.print_exc(limit=-3); sys.exit(1)
