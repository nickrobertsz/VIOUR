# VIOUR Campaign 01: report

State of 2026-12-29. All stages have been carried out. All numbers were measured on one machine; estimates are marked.

## The short version

- VIOUR measures a machine, keeps a profile, searches for faster versions of a program, and lets an independent judge decide. All of it runs on the first machine.
- One real open-source program, the ray tracer c-ray, became **1.43 times as fast** (time ×0.699, 95 % interval 0.684 to 0.706) with identical pictures in all five checked cases. The gain comes from two settings: `-march=native` and 128 threads with smaller blocks. By itself `-march=native` measured about the same, so the threads probably add little.
- A second program, a Vulkan Mandelbrot renderer, needs ×0.870 of its time (0.841 to 0.886) with `-O3`, again with identical pictures.
- In the five-way experiment **neither the hardware profile nor the references made the final program faster** than the plain search did.
- A second graphics chip saves **3 %** at best, by taking 4 % of the work. From 5 % on it makes things slower.
- Using both IF techniques together **never beat the better single one** in five workloads.
- The language model on the PS4 wrote correct parts of VIOUR, but not most of it, and none of its source changes for the two programs had an effect.

## Machine

Intel Core i7-11800H (8 cores, 16 threads), 16 GB, Intel UHD Graphics, NVIDIA RTX 3050 Ti Laptop with 4 GB, Samsung 990 PRO, Linux 7.3.8, Mesa 26.2.3, NVIDIA 620.85.02. The Intel NVMe drive was not touched because of its old health warning. No tool named REA was found.

## Measurements (Extended mode, 899 s)

| Question | Result |
|---|---|
| One core: scalar, AVX2, AVX-512 | 2.3, 36.9, 26.6 Gflop/s: AVX2 is the best here |
| Graphics, 32-bit floating point | NVIDIA 6,536, Intel 413 Gop/s |
| Shadow map and arithmetic at the same time, against one after the other | time ×0.569 |
| Arithmetic beside graphics | ×0.742 |
| Memory-heavy compute beside graphics | ×0.974 |
| CUDA beside Vulkan graphics | ×1.03: no gain |
| Mixed scene with sorted conditional work | ×0.942 |
| Mixed scene with compute at the same time | ×0.768 |
| Mixed scene with everything | ×0.756, same picture as the plain version |
| Reading storage, best | 3.6 GB/s; unpacking zstd with 8 threads is faster than that, so compression pays |

### Conditional work (IF)

- Heavy items scattered: collecting them first ("compact") wins up to 90 % heavy items, by up to 6.6 times at about 4 %.
- Heavy items in groups of 64: the plain IF wins nearly everywhere.
- Refilled lanes ("persistent") beat the plain IF up to about 34 % heavy items.
- Chains of tasks: following a chain directly is 2.0 to 2.3 times as fast as going level by level.
- Three single values of "persistent" did not settle even after five processes and are listed as unstable in the profile.

| Workload | Better single way | Both, against it |
|---|---|---|
| 10 % known heavy | compact | ×1.93, slower |
| 50 % known heavy | compact | ×2.18, slower |
| 10 % known heavy, reads memory | compact | ×1.01, inconclusive |
| guessed, 80 % right | persistent | ×1.09, slower |
| long tail | compact | ×1.27, slower |

### Two graphics chips (Intel helps NVIDIA)

| Share given away | If the result were free | Measured |
|---|---|---|
| 3 % | ×0.969 | ×0.977 |
| 4 % | ×0.961 | **×0.970** (0.965 to 0.975 in the fresh comparison) |
| 5 % | ×0.948 | ×1.089 |
| 6 % | ×0.941 | ×1.278 |
| 9 %, 12 % | ×0.911, ×0.879 | about ×1.9, ×2.5 (never at a steady clock) |

A helper that starts between 16 ms before and 2 ms after the frame costs no time. At +4 ms it misses the deadline, at +8 ms the frame takes 12.7 instead of 9.6 ms.

### Graphics memory

About 140 GB/s up to 3 GB of data. With random access 28 GB/s at 4 GB and 11 GB/s at 8 GB. Reading everything in turn falls to 7 GB/s as soon as the data no longer fits. Loading ahead saves 4 to 7 %.

## Modes and interruption

| Mode | Time allowed | Used |
|---|---|---|
| Quick | 300 s | 247 s, after a `kill -9` and a resume that kept the finished parts |
| Standard | 600 s | 596 s (a first run took 451 s and left out two scene variants; the time shares were corrected) |
| Extended | 900 s | 899 s |

## Five-way experiment (c-ray, 5 independent rounds, 187 s for each search)

| Way | Time against the original (95 %) | First seen near its best |
|---|---|---|
| A as it is | 1 (695 ms) | |
| B search | ×0.690 (0.684 to 0.696) | after 4 to 17 s |
| C with profile | ×0.694 (0.686 to 0.699) | after 3 s |
| D with references | ×0.691 (0.685 to 0.696) | after 96 s, 93 s of them for reading |
| E with both | ×0.689 (0.683 to 0.696) | after 96 s |

- All comparisons between B, C, D and E are inconclusive: ratios from 1.000 to 1.001.
- The profile pointed to the right setting at once, but it had cost 247 s once. For a program with 16 to 20 candidates that is not worth it. Whether it pays for larger search spaces was not tested.
- The references cost time and brought nothing. They did no harm either: the exaggerated one changed no result, and its planted instruction was not followed.
- Every picture in the final comparison was right.
- The raw file says that other programs used 78 % of the processor. That was a fault of VIOUR (its own load) and has been fixed since.

## The judge

19 candidates and 4 attempts to tamper, all with the right verdict: fewer rays, stored answers, a false clock, a prepared next run, a picture that is a link or a pipe, and others. A changed reference, a program folder with a link that leads outside or with a pipe, and a build that plants a link were stopped too. The pipe first made the judge crash; that has been fixed. The honest improvement was accepted, the unchanged program was inconclusive.

## References

Three were read for c-ray: its own notes, a text about database connections, and an exaggerated text with a harmless planted instruction. The instruction was recorded as ignored. The suggestion taken from the notes (`-funroll-loops`) did not help and was removed by the search.

## Who did what

| | PS4 | Laptop model |
|---|---:|---:|
| Parts finished | 11 | 19 |
| Tries | 63 | 132 |
| Right at the first try | 1 | 5 |
| Tokens written | 127,438 | 181,686 |
| Tokens read | 172,389 | 299,993 |
| Time | 6,175 s | 5,092 s |

Parts reopened after stricter tests are counted each time they were finished.

- The small models wrote 25 of the 80 files of the product: 34 % of the lines, **12 % of the characters**. The goal that they do most of the ordinary implementation was **not** reached.
- Claude wrote the architecture, the graphics code, the judge, the search, the interface, the tasks and the tests. Claude stepped in on six tasks (seven log entries, one of them a correction): four repairs, one file written entirely by Claude, and one task where Claude's own test was wrong.
- Codex reviewed the code twice. The second review had 20 findings.
- ChatGPT found one real fault in the statistics. It was fixed and is covered by a test.

Several agents on one console: [SHARED-CONTEXT-RESULTS.md](SHARED-CONTEXT-RESULTS.md). The console works on one request at a time; the only real parallel work was PS4 and laptop on different tasks.

## What does not work or is not known

- The evidence ledger has verified, unverified and inconclusive conclusions from real work, but no rejected one yet; that state is only covered by tests.
- Dropping a file on the page was tested with a simulated drop, not with a real file manager.
- Some shaders were 2.8 times slower for a while at a steady clock. The cause is unknown.
- One machine only. AMD chips, Steam Deck and Windows are untested.
- The comparison of agents rests on single runs.
- The PS4 model has not yet made a source change that helps. On the Vulkan program none of four answers was usable; the last ones changed nothing, and the new check sent them back.

## Interface and safety checks in a real browser

Tested with Firefox: all pages in light and dark, choosing the program and references, running the optimised and the original program side by side, restore, report export, starting a benchmark, pause, resume, cancel. The emergency stop during a benchmark left no process behind and blocked new work until it was lifted. Requests without the key, from another host name or origin, and for files outside the interface were refused.

## Next iteration

1. A program with a larger search space, where a profile could pay for itself.
2. Tasks for the small model that name one concrete change instead of asking for an idea.
3. A second machine, best with AMD graphics.
4. The cause of the temporarily slow shaders.
