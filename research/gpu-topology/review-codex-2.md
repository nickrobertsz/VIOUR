**Verdict — Accept the main conclusion with minor corrections.** All numerical measurement claims agree with `results/`. The remaining issues are:

- **`diecount.py:10–18`** — Duplicate suppression uses the dimensions of the last rotated template for every match. Preserve the appropriate dimensions per match and regenerate the correlation results.
- **`diecount.py:2,12,20`** — “All hits” is inaccurate. The search caps candidates at 40 per orientation and prints only 30 overall.
- **`rminfo.c:78,81,84`** — Set `swizzId` explicitly to `NV2080_CTRL_GPU_PARTITION_ID_INVALID` for an unpartitioned query (`ctrl2080fb.h:1995–2002`). Select the corresponding union member for input too. Check the final free status.
- **`rminfo.c:45`, `smtest.c:43`** — `atoi()` silently selects GPU 0 for malformed input. Use checked `strtol()`.
- **`smtest.c:34,67`, `README.md:24`** — Thread-zero agreement verifies numerical output, not the executed instruction count. Label aggregate throughput an estimate. Reject invalid SM IDs instead of masking them into valid bins.
- **`README.md:39`** — Full advertised throughput supplies no evidence against additional disabled SMs. Remove it from “Against.”
- **`README.md:47`** — The saved results do not establish that `gpu_unlock` changed the selectors. Cite the boot log or qualify the statement.
- **`README.md:57`** — The reproduction commands omit redirecting each execution into its JSON file before running `summary.py`.

No files changed or GPU programs run.