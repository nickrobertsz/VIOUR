---
target: viour/surface.py
lang: python
test: tests/cards/test_surface.py
priority: 1
worker: ps4-fat
---
Plans and summarises a reading test of a drive. Nothing is read here: the functions work on numbers only.
- `plan(size, block, share)`: list of offsets (int) for a sample. n = size // block is the number of whole blocks; k = max(1, min(n, int(n * share))) of them are read, spread evenly: offsets (i * n // k) * block for i = 0 .. k - 1. An empty list when n is 0.
- `quantile(v, q)`: sort a copy; place = q * (len - 1), linear between the two neighbours; None when v is empty.
- `regions(samples, block, gap)`: samples is a list of (offset, ms, ok). Joins the bad ones into regions. A sample is bad when ok is False, or when ms > limit with limit = max(50.0, 10 * median of the ms of all samples with ok True); without any ok sample the limit is 50.0. Go through the samples sorted by offset. A bad sample belongs to the last region when its offset - (end of that region) <= gap; else it opens a new one. Result: list of dicts {'start', 'end', 'errors', 'slow'}: start = first offset, end = last offset + block, errors = number of samples with ok False, slow = number of the other bad ones.
- `summary(samples, block, gap)`: dict with 'blocks' (count of samples), 'errors' (ok False), 'p50', 'p99', 'max' (of the ms of the ok samples; quantiles .5, .99, 1; None without any), 'mb_s' (number of ok samples * block / 1e6 / (sum of their ms / 1000); None when that sum is 0), 'regions' (as above).
The inputs are never changed.
