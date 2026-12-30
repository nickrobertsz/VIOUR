# Architecture

```
interface (ui/, viour/server.py)     command line (viour/__main__.py)
                 \                    /
                  jobs (viour/jobs.py): one measuring job at a time, a process of its own
                 /          |            \
  characterize.py     optimize.py      refs.py
  (plan, pairs)       (search)         (claims from papers and code)
        |                 |
   bench.py          harness.py  ------ the judge
        |                 |
   viour-bench       sandbox.py ------- bubblewrap + systemd slice
   (C++, Vulkan,          |
    CUDA)            the program
                  \       |
                   ledger.py: claims, experiments, evidence, states
```

## The parts

- **viour-bench** (`native/`) runs one experiment for each request and says whether its result was correct. It makes no decisions. Vulkan, CUDA and zstd are loaded when the program runs, so a machine without them still works.
- **characterize.py** decides what to measure, in random order and in pairs, within a fixed time. Results go into a profile together with a fingerprint of the machine. When the driver, the kernel, the memory or the power source changes, the parts that depend on it are marked as out of date.
- **harness.py** is the judge. It compares outputs with those of the untouched program, uses hidden cases with other sizes and scenes, measures time from outside the program with a signed clock, and checks its own files before each verdict. Workers and references have no way to influence it.
- **optimize.py** is ordinary search: single changes on top of the best so far, successive halving, joining, steps around the best settings, taking changes away again. Cache sizes, profiles, references and workers only say where to look first or add candidates.
- **ledger.py** keeps every conclusion, also the rejected ones. Rows cannot be changed or deleted. Only the harness and the benchmark can make a claim "verified", never a worker or a reference.
- **supervisor.py, cards.py** let small language models write parts of VIOUR itself: one file per task, with a test they did not write.

## Correctness

Each GPU experiment compares its result with one computed on the processor. A wrong result is an error, however fast it was. Applications are compared by the criteria of their adapter.

## Times

"faster" and "slower" are only used when the 95 % interval of the paired comparison lies on one side. Everything else is "inconclusive".
