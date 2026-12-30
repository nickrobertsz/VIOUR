import tempfile
from pathlib import Path
from viour.kernelstat import vmstat, pressure, meminfo, disks, context, change

def test_all():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d)/'proc'; (p/'pressure').mkdir(parents=True)
        (p/'vmstat').write_text('pgfault 12\npswpin 3\nbroken\nodd x\n'); assert vmstat(d) == {'pgfault': 12, 'pswpin': 3}
        (p/'pressure/cpu').write_text('some avg10=0.10 avg60=0.00 avg300=0.00 total=55\nfull avg10=0.00 avg60=0.00 avg300=0.00 total=0\n'); (p/'pressure/io').write_text('some avg10=0.00 avg60=0.00 avg300=0.00 total=7\nnonsense\n'); assert pressure(d) == {'cpu.some': 55, 'cpu.full': 0, 'io.some': 7}
        (p/'meminfo').write_text('MemFree:   123 kB\nHugePages_Total:       0\nActive(anon):  9 kB\n'); assert meminfo(d) == {'MemFree': 123, 'Active(anon)': 9}
        (p/'diskstats').write_text(' 259 0 nvme0n1 10 1 20 3 4 5 6 7 0 1 2\n 7 0 loop0 1 1 1 1 1 1 1 1\n 252 0 zram0 1 1 1 1 1 1 1 1 1\n 8 0 sda 1 2\n'); assert disks(d) == {'nvme0n1': {'reads': 10, 'read_bytes': 10240, 'writes': 4, 'write_bytes': 3072}}, disks(d)
        (p/'stat').write_text('cpu 1 2 3\nctxt 99\nbtime 5\nprocesses 7\n'); assert context(d) == {'switches': 99, 'forks': 7}

def test_missing():
    with tempfile.TemporaryDirectory() as d: assert vmstat(d) == pressure(d) == meminfo(d) == disks(d) == context(d) == {}

def test_change():
    a = {'x': 1, 'd': {'r': 5, 'w': 1}, 'gone': 3, 'e': {'q': 1}}; b = {'x': 4, 'd': {'r': 9, 'n': 2}, 'new': 1, 'e': {'z': 1}}
    assert change(a, b) == {'x': 3, 'd': {'r': 4}} and a['d'] == {'r': 5, 'w': 1} and b['d'] == {'r': 9, 'n': 2} and change({}, b) == {}
