import tempfile
from pathlib import Path
from viour.knobs import chosen, choices, read, differ, back
def test_text():
    assert chosen('none [mq-deadline] kyber\n') == 'mq-deadline' and chosen(' 60\n') == '60' and chosen('') == '' and choices('none [mq-deadline] kyber\n') == ['none', 'mq-deadline', 'kyber'] and choices('60') == [] and choices('[none]') == ['none']
def test_read():
    with tempfile.TemporaryDirectory() as d:
        for n, t in (('sys/block/sdb/queue/scheduler', '[none] bfq\n'), ('sys/block/sda/queue/scheduler', 'none [bfq]\n'), ('proc/sys/vm/swappiness', '100\n')): f = Path(d)/n; f.parent.mkdir(parents=True); f.write_text(t)
        (Path(d)/'sys/block/sdc/queue/scheduler').mkdir(parents=True); (Path(d)/'proc/sys/vm/odd').write_bytes(b'\xff\xfe\xff')
        r = read(['sys/block/*/queue/scheduler', 'proc/sys/vm/swappiness', 'proc/sys/vm/odd', 'proc/none/*'], d); assert r == {'proc/sys/vm/swappiness': '100', 'sys/block/sda/queue/scheduler': 'bfq', 'sys/block/sdb/queue/scheduler': 'none'} and list(r) == sorted(r), r
def test_compare():
    a = {'z': '1', 'b': '2', 'old': 'x', 'c': '3'}; b = {'z': '9', 'b': '2', 'new': 'y', 'c': '4'}
    assert differ(a, b) == {'c': ('3', '4'), 'new': (None, 'y'), 'old': ('x', None), 'z': ('1', '9')} and list(differ(a, b)) == ['c', 'new', 'old', 'z'] and back(a, b) == [('c', '3'), ('z', '1')] and back(a, a) == [] and differ(a, a) == {}
