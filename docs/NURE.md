# NURE²: changing finished programs

NURE² is the part of VIOUR that looks into programs without their source, with Ghidra and [REA](https://github.com/morluto/rea) (MIT, version 6.7.0), which gives agents access to Ghidra over MCP. It was in the first plan of VIOUR (section 12). Only the evidence ledger was built then; the first report said that no tool named REA was found, and nobody looked for it again until the owner asked on 2026-12-31.

**The question of the proof of concept:** can the slow part of a finished program be found, understood and replaced from outside, so that the program becomes faster and its results stay the same?

## How

1. `perf` finds the function that takes the time.
2. REA lets Ghidra decompile it and its callers: arguments, layout of the data, constants, addresses.
3. A new function is written for the hardware at hand.
4. A graft (`examples/graft/graft.h`) is loaded with `LD_PRELOAD` and puts a jump at the start of the old function, in memory only. It checks the build ID and the first bytes; on any difference it changes nothing.
5. Old and new run in mixed pairs, and every output is compared byte for byte.

## Results, 2026-12-31

i7-11800H, RTX 3050 Ti Laptop, nothing else running, 6 to 10 mixed pairs, whole program including its start. Range: smallest and largest ratio.

| Program | Replaced | Old | New | Ratio |
|---|---|---|---|---|
| `b2sum` (coreutils 9.10, Fedora 44, stripped), 1 GB | BLAKE2b compression, now with AVX-512VL | 1.05 s | 0.85 s | ×0.81 (0.81 to 0.82) |
| c-ray 1.1, 1920x1080, 8 rays, 189 balls | the whole rendering, now CUDA | 11.8 s | 1.5 s | ×0.13 (0.12 to 0.13) |
| the same with 512 threads, the better setting of Campaign 01 | " | 11.7 s | 1.5 s | ×0.13 (0.12 to 0.13) |
| c-ray, 800x600, 2 rays | " | 0.65 s | 0.39 s | ×0.61 (0.43 to 0.62) |
| c-ray, 640x360, 1 ray, 4 balls | " | 0.017 s | 0.27 s | **×15 slower** |

All outputs were equal, byte for byte.

- **Starting CUDA costs about 0.25 s.** The last line is why the graft now leaves small pictures to the original function, through a copy of the instructions that lie under the jump. The table was measured before that change.
- **Precision decides.** All in single precision took 0.75 s while the laptop was busy, and the picture was wrong (27.8 dB; the limit for this program is 45). All in double precision was right but took 9 s, because this chip has little of it. Now single precision excludes the balls that a ray surely misses, with an allowance larger than its rounding errors, and double precision computes the rest.

## What this does not show

- Both programs spend nearly all of their time in one place. Large programs and games do not.
- c-ray was built here, without symbols, from public source, and is well known. The rewrite follows Ghidra's output, but an unknown program is harder.
- The new functions were written by Claude. No smaller model has tried.
- A graft fits one exact version of a program. After an update it does nothing until somebody looks again.

## Rules

- Only programs that may be studied and changed. Read the licence first; what is learned from GPL code stays under the GPL (`cray.cu`).
- Never online games or anything with a guard against cheating.
- The file of the program is not changed. Every replacement can be switched off by starting the program without it.
- No result counts without a comparison of the outputs.
