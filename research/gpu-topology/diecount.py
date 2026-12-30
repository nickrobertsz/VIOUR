"""Counts how often one unit of a die photo appears, also mirrored. Usage: diecount.py PHOTO X0 Y0 X1 Y1 (box of one unit, in a copy with 1500 pixels on the long side)
Normalised cross-correlation of the box and its mirror images with the whole photo; a hit is a local maximum. The best 30 are printed (searched: up to 40 for each orientation, from 0.25), so that the gap between "same unit" and "something else" can be seen."""
import sys
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = 400_000_000
i = Image.open(sys.argv[1]).convert('L'); i.thumbnail((1500, 1500)); I = np.asarray(i, float); x0, y0, x1, y1 = map(int, sys.argv[2:6]); T = I[y0:y1, x0:x1]; h, w = T.shape; H, W = I.shape
def box(a): c = np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0))); return c[h:, w:]-c[:-h, w:]-c[h:, :-w]+c[:-h, :-w]
hits = []
for name, t in (('as it is', T), ('left-right', T[:, ::-1]), ('upside down', T[::-1]), ('turned', T[::-1, ::-1]), *((f'quarter turn {n}', q) for n, q in enumerate((T.T, T.T[::-1], T.T[:, ::-1], T.T[::-1, ::-1]), 1))):
    h, w = t.shape; s, q = box(I), box(I*I); sd = np.sqrt(np.maximum(q-s*s/(h*w), 1e-9)); F = np.fft.rfft2(I, (H+h, W+w)); t = t-t.mean(); t /= np.sqrt((t*t).sum()); c = np.fft.irfft2(F*np.conj(np.fft.rfft2(t, (H+h, W+w))), (H+h, W+w))[:H-h+1, :W-w+1]/sd
    for _ in range(40):
        y, x = np.unravel_index(c.argmax(), c.shape); v = c[y, x]
        if v < .25: break
        hits.append((float(v), int(x+w//2), int(y+h//2), name, w, h)); c[max(0, y-h//3):y+h//3, max(0, x-w//3):x+w//3] = -1
hits.sort(reverse=True); keep = []
for v in hits:
    if not any(abs(v[1]-k[1]) < min(v[4], k[4])//2 and abs(v[2]-k[2]) < min(v[5], k[5])//2 for k in keep): keep.append(v)
h, w = T.shape; print(f'photo {W} x {H}, unit {w} x {h}')
for n, (v, x, y, m, *_) in enumerate(keep[:30], 1): print(f'{n:3} {v:.3f} at {x:5} {y:5} {m}')
