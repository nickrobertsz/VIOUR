# VIOUR Campaign 02: working notes

Started 2026-12-30. Questions, from the end of the first report:

1. Does a hardware profile pay for itself when a program has many more settings?
2. Does the small model make useful source changes when it is given one concrete change?
3. Does it work on other machines? (needs a second machine)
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

## Changes to VIOUR

- Search: every clear improvement becomes the basis for the remaining tests. In one run each with 240 s, 6 instead of 25 candidates stayed untested. After joining it takes steps around the best settings, one or two at a time.
- Cache sizes, which can be read for free, suggest block sizes. They are kept apart from the measured profile, so that the value of each can be measured.
- `fiveway --ways`: `S` simple search as in Campaign 01, `B` search, `F` with cache sizes, `C` with cache sizes and profile, `D` with references, `E` with everything.
- Source changes of a worker run once before they count. Crashes and wrong results go back to the worker.
- A blocked task that gets a hint continues from the version the hint speaks about.
- The experiment with several ways crashed in its final comparison when two judges used the same folder number. Found in a small trial, fixed.
- Judge: before it calls a program slower it takes 15 pairs. With six, two equal programs were rejected in 4.4 % of simulated verdicts, now 0.5 %. A program that is 5 % slower is noticed in 86 % (before: 89 %), one that is 12 % slower always.

## Open

- The experiment with S, B, F and C (5 rounds). It keeps one core busy for more than an hour and has not been run.
- The slow shaders. Not started.
- A second machine.
