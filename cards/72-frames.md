---
target: viour/frames.py
lang: python
test: tests/cards/test_frames.py
priority: 1
worker: ps4-fat
---
How smooth is a series of pictures? The input is a list of frame times in milliseconds; the list is never changed.
- `quantile(v, q)`: sort a copy; place = q * (n - 1), linear between the two neighbours; None when v is empty.
- `low_fps(ms, share)`: the frame rate of the slowest frames: take the k largest times with k = max(1, int(len(ms) * share)); result 1000 / their mean. None when ms is empty.
- `stutters(ms, factor=2.0, window=30)`: list of the indices i with i >= 1 where ms[i] > factor * median of ms[max(0, i - window):i] (the frames before i, not i itself). The median is quantile(..., 0.5).
- `summary(ms)`: dict with 'frames' (count), 'fps' (1000 * n / sum), 'p50', 'p99', 'p999' (quantiles .5, .99, .999), 'low1' (low_fps with .01), 'low01' (low_fps with .001), 'stutters' (number of stutters), 'jitter' (mean of the absolute differences between neighbours, 0.0 with fewer than 2 frames). For an empty list the result is {'frames': 0}.
