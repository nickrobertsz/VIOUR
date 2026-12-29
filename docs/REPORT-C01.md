# VIOUR Campaign 01: report

State of 2026-12-29. **Not finished:** the five-way experiment (stage 13) and the run of the second application have not been done. All numbers were measured on one machine; estimates are marked.

## The short version

- VIOUR measures a machine, keeps a profile, searches for faster versions of a program, and lets an independent judge decide. All of it runs on the first machine.
- One real open-source program, the ray tracer c-ray, became **1.43 times as fast** (time ×0.699, 95 % interval 0.684 to 0.706) with identical pictures in all five checked cases. The gain comes from two settings: `-march=native` and 128 threads with smaller blocks. By itself `-march=native` measured about the same, so the threads probably add little.
- A second graphics chip saves **3 %** at best, by taking 4 % of the work. From 5 % on it makes things slower.
- Using both IF techniques together **never beat the better single one** in five workloads.
- The language model on the PS4 wrote correct parts of VIOUR, but not most of it, and its one source change for c-ray had no effect.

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
| Standard | 600 s | 451 s (two of five scene variants were not measured; the time shares have been changed since) |
| Extended | 900 s | 899 s |

## The judge

19 candidates, all with the right verdict: fewer rays, stored answers, a false clock, a prepared next run, a picture that is a link or a pipe, and others. A changed reference, a program folder with a link that leads outside, and a build that plants a link were stopped too. For a program folder that contains a pipe the test itself was wrong; it has been corrected but **not run again** yet. The honest improvement was accepted, the unchanged program was inconclusive.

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

- The warning about other programs using the processor is probably wrong while an application is measured. It does not change verdicts.
- Some shaders were 2.8 times slower for a while at a steady clock. The cause is unknown.
- One machine only. AMD chips, Steam Deck and Windows are untested.
- The context refresh was measured on the PS4, not on the laptop.
- The comparison of agents rests on single runs.
- The changed prompt for source changes (shared text first, no edit that compiles to the same program) is tested with a pretend worker, not yet with a real one.

## Open

1. Five-way experiment on c-ray.
2. Second application (`vk-mandelbrot`) from start to finish.
3. Launch, restore, export, drag and drop, pause and emergency stop through the interface in a browser.
4. The processor warning.
