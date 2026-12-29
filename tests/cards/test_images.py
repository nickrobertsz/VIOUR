import math
from viour.images import read_ppm, compare
px = bytes([10, 32, 13, 0, 255, 7, 1, 2, 3, 9, 9, 9])
a = read_ppm(b'P6\n# a comment 9 9\n2 2\n255\n' + px); assert a == (2, 2, px), a
assert read_ppm(b'P6 2 2 255 ' + px) == (2, 2, px)
assert read_ppm(b'P3\n2 2 # size\n255\n' + b' '.join(str(x).encode() for x in px) + b'\n') == (2, 2, px)
for bad in (b'P5\n2 2\n255\n' + px, b'P6\n2 2\n65535\n' + px, b'P6\n2 2\n255\n' + px[:-1], b''):
    try: read_ppm(bad); raise SystemExit(f'{bad[:12]} must raise ValueError')
    except ValueError: pass
r = compare(a, a); assert r['identical'] and r['psnr'] == float('inf') and r['max_diff'] == 0 and r['different_pixels'] == 0 and r['mse'] == 0, r
q = bytearray(px); q[3] = 4; q[5] = 4; r = compare(a, (2, 2, bytes(q))); assert not r['identical'] and r['max_diff'] == 4 and r['different_pixels'] == 1 and abs(r['mse'] - 25 / 12) < 1e-9 and abs(r['psnr'] - 10 * math.log10(65025 / (25 / 12))) < 1e-9, r
try: compare(a, (4, 1, px)); raise SystemExit('other size must raise ValueError')
except ValueError: pass
