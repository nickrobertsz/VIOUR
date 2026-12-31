# VIOUR Campaign 02: working notes

Started 2026-12-30. Questions, from the end of the first report:

1. Does a hardware profile pay for itself when a program has many more settings?
2. Does the small model make useful source changes when it is given one concrete change?
3. Does it work on other machines? (not tested by us: there is no second machine, owner, 2026-12-30; the code is public and whoever wants to can test it)
4. Why were some shaders 2.8 times slower for a while?

All numbers are from the first machine.

## The new program

[BLISlab](https://github.com/flame/blislab) multiplies matrices; it was written for teaching. Its settings are the ones that should depend on the machine: the innermost kernel, block sizes that ought to fit the caches, compiler and instruction set.

- `blislab-1core` (step 3): one core, 842,400 combinations. The untouched program uses the plain C kernel. This is the main program.
- `blislab` (step 4): several cores, 6,570,720 combinations. It already uses an assembler kernel, and its times vary by about 10 %.

It is a library, so the adapter brings a small program that calls it. The matrices hold small whole numbers. Every sum is therefore exact, and a right program writes the same bytes whatever its order of work is. The judge accepts nothing else.

## Results so far

**Search.** The judge accepted ×0.064 of the time (15.7 times as fast), from the kernel `asm-12x4` alone.

**Many combinations are not much to find.** With that kernel, all sensible block sizes lie within about 3 % of the default. Only extreme ones cost 5 to 12 %. The size of the space says little about what a profile could add.

**Named changes work.** The PS4 model got three changes, one sentence or two each. The ideas and their wording are Claude's, the code is the model's.

| Change | Tries | Effect |
|---|---|---|
| add up in a local array | right at the first try | C kernel 8x4: ×0.090, ACCEPTED (0.088 to 0.091), 11 times as fast |
| tell the compiler that arrays do not overlap (`restrict`) | right at the first try | about ×0.17; not judged, the first change is better and they do not combine |
| copy whole columns when packing | four rounds of three tries without a usable version; right at the first try after the task was worded precisely | none measurable |

With the first change and a 12x4 tile the plain C kernel reaches ×0.064 (ACCEPTED). Against the best assembler kernel the comparison is inconclusive after 21 pairs. In Campaign 01 open questions ("make it faster") gave no useful change at all.

**What a small model needs to hear.** "Expected this, got that" and even "write \*( ... ) around the address" brought the same line again. What helped was the finished line, her own last version together with the hint, and a task without two readings.

## Does a profile pay? Not here

Real run on 2026-12-30: `blislab-1core`, four ways, 120 s each, 5 rounds, 60 minutes. Every one of the 20 results was accepted by the judge. A kernel is a "top kernel" when the program needs 140 ms or less (untouched: 1928 ms).

| Way | Time against the original | Rounds that found a top kernel |
|---|---|---|
| S simple search | ×0.069 (0.065 to 0.174) | 3 of 5 |
| B search | ×0.068 (0.066 to 0.174) | 3 of 5 |
| F with cache sizes | ×0.116 (0.066 to 0.173) | 2 of 5 |
| C with profile | ×0.066 (0.064 to 0.069) | 5 of 5 |

C looks best, but all direct comparisons between the ways are inconclusive (C against B: ×0.95, 0.40 to 1.04), and a look inside takes the credit away from the profile:

- **The comparison was not fair.** A suggestion changed the random order of all other candidates. S and B tried the kernels in the same order in every round, C in another one.
- **The profile (595 s) said only one thing that the cache sizes did not: use `-march=native`.** Anybody can try that without measuring. It never pointed to a kernel, and the kernel is nearly the whole gain.

Both were checked in a replay: the real search on a virtual clock, with the times measured in the experiment (1,000 searches for each way; the times of two kernels without `-march=native` are assumed). `N` is new: cache sizes and the plain rule, nothing measured.

| Way | Top kernel found, fair order | Top kernel found, sizes last |
|---|---|---|
| S | 78.3 % | 78.3 % (unchanged) |
| B | 81.2 % | 99.9 % |
| F | 69.6 % | 99.9 % |
| N | 81.4 % | 99.6 % |
| C | 81.4 % | 99.6 % |

- N and C ended with the same result in 1,000 of 1,000 searches: for this program the measured profile adds nothing.
- With a rate of 81 %, five hits in five rounds happen by chance about once in three times.
- Cache sizes first made the search worse: it spent its time on block sizes while the kernel was still slow.
- What helps is the order. Settings without an order (kernel, compiler, flags) come first, sizes last; the steps around the best settings look at the sizes again.

The replay uses the times of the same program that led to the change. A real run followed (S and B, 5 rounds, same day):

| Way | Time against the original | Rounds that found a top kernel |
|---|---|---|
| S simple search | ×0.068 (0.063 to 0.652) | 4 of 5 |
| B with the new order | ×0.065 (0.063 to 0.067) | 5 of 5 |

B against S: ×0.93 (0.11 to 1.01), inconclusive: in four rounds both were good, in one S found next to nothing. The gain is reliability, not a faster best result. Still the same program; others have to confirm it.

## Several cores: nothing found, and a false alarm

Real run on 2026-12-31: `blislab`, 6,570,720 combinations, ways S, B and N, 240 s each, 5 rounds, 54 minutes. **The judge accepted none of the 15 results.** This program already uses an assembler kernel and all cores. What is left is smaller than its noise: the same program takes between about 250 and 310 ms.

The final comparison still called S (×0.94) and N (×0.95) "faster". Where nothing is accepted, the original stands in for the result, so these were the original compared with itself. All rounds shared one set of nine runs of the original, and when those were slow by chance, every round agreed. Now each round has its own runs of the original. Simulated with equal programs, 7 % noise, 1,500 comparisons: wrong verdicts fell from 5.9 % to 0.4 %; a program that is 10 % faster is noticed in 97 % (before: 96 %). A short real run afterwards (2 ways, 3 rounds, nothing accepted) gave ×1.00 and ×0.99, inconclusive.

The results above for `blislab-1core` do not depend on this: there the gain was a factor of about 15, and the comparisons of the ways with each other never used the shared runs.

## Changes to VIOUR

- Search: every clear improvement becomes the basis for the remaining tests. In one run each with 240 s, 6 instead of 25 candidates stayed untested. After joining it takes steps around the best settings, one or two at a time.
- Cache sizes, which can be read for free, suggest block sizes. They are kept apart from the measured profile, so that the value of each can be measured.
- Each candidate has its own place in the random order of a seed, so suggestions no longer reshuffle the others.
- Settings without an order are tried first, sizes last.
- `fiveway --ways`: `S` simple search as in Campaign 01, `B` search, `F` with cache sizes, `N` with cache sizes and plain rules, `C` with cache sizes and profile, `D` with references, `E` with everything.
- Source changes of a worker run once before they count. Crashes and wrong results go back to the worker.
- A blocked task that gets a hint continues from the version the hint speaks about.
- The experiment with several ways crashed in its final comparison when two judges used the same folder number. Found in a small trial, fixed.
- Judge: before it calls a program slower it takes 15 pairs. With six, two equal programs were rejected in 4.4 % of simulated verdicts, now 0.5 %. A program that is 5 % slower is noticed in 86 % (before: 89 %), one that is 12 % slower always.

## Open

- Blender as the next program.
- The slow shaders. Not started.
- Other machines: left to other people, see question 3. The program must be easy to run there, and say clearly what was tested only on ours.
