---
target: viour/kernelstat.py
lang: python
test: tests/cards/test_kernelstat.py
priority: 1
worker: ps4-fat
---
Reads counters of the Linux kernel. `root` is the folder that contains `proc` (default `'/'`). Use pathlib. A missing or unreadable file (OSError) gives an empty dict; a line that does not have the expected form is skipped.
- `vmstat(root='/')`: `proc/vmstat`, lines `name number` -> dict name -> int.
- `pressure(root='/')`: for `cpu`, `memory` and `io` the file `proc/pressure/NAME` with lines like `some avg10=0.00 avg60=0.00 avg300=0.00 total=123`. Result: dict `'cpu.some'` -> 123 (int, microseconds, only `total`). The first word is `some` or `full`.
- `meminfo(root='/')`: `proc/meminfo`, lines like `MemFree:   123 kB` -> dict name (without the colon) -> int in kB. Lines without `kB` are skipped.
- `disks(root='/')`: `proc/diskstats`, fields separated by blanks: 3rd = name, 4th = reads done, 6th = sectors read, 8th = writes done, 10th = sectors written (counted from 1). Result: name -> {'reads', 'read_bytes', 'writes', 'write_bytes'} with bytes = sectors * 512. Names that start with `loop`, `ram` or `zram` are left out, and lines with fewer than 10 fields.
- `context(root='/')`: from `proc/stat`: {'switches': number after `ctxt`, 'forks': number after `processes`}; only those that are there.
- `change(before, after)`: works on dicts of numbers, also nested dicts: for each key in both, after - before (nested: the change of the inner dicts). Keys whose inner result is an empty dict are left out. The inputs are not changed.
