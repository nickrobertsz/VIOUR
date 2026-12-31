# Applications

VIOUR optimises a program when it has an *adapter* for it: a JSON file in `viour/adapters/` or, for your own ones, in `config/adapters/`. For any other folder it reports what it finds there (languages, interfaces, build systems, programs without source) and changes nothing.

Included: `c-ray` (processor, C), `vk-mandelbrot` (Vulkan compute, C++), `blislab-1core` and `blislab` (matrix multiplication, C). Their source is not part of this repository; `source_url` in the adapter says where it is. `cuda-blur` and `vulkan-blur` are our own examples, in `examples`. `blender-cycles` is different: Blender is used as a finished program, and the scenes are ours (`examples/blender`).

## An adapter

| Field | Meaning |
|---|---|
| `match` | files, and texts in them, by which the program is recognised |
| `sources` | files that a worker may change |
| `build`, `run` | commands as lists; `{NAME}` is replaced by a setting or by a value of the case |
| `dims` | the settings: allowed values, whether they need a new build, and a sentence about each. `$cores` and `$threads` are those of the machine |
| `default` | the settings of the original program |
| `output`, `output_type`, `accept` | the result to compare and how different it may be; `{"exact": true}` means byte for byte |
| `add` | files of the adapter that are put into the build, for example a `main()` for a library; no candidate can change them |
| `ideas` | concrete source changes for a worker, one task each |
| `ordered`, `fit` (in a setting) | the values have an order; how many bytes a step needs and which cache they should fit |
| `numbers` | numbers that follow from a setting, for example the tile of a kernel |
| `programs` | finished programs that are started and not built, for example `blender`; their folder can be read inside the sandbox, not written |
| `cases` | `tune` is used by the search; `hidden` only by the judge |
| `random` | a case with numbers that are drawn at the moment of the verdict |

Commands of an adapter are run as they are. Read an adapter from somebody else before you use it, like any build script. Build and run happen in the sandbox: no network, no access to your files, limits for time and memory.

## The judge

`viour/harness.py` decides alone; neither a worker nor the search can change its verdict.

1. The reference comes from the untouched program and is protected by a checksum.
2. Each run gets a fresh folder, so nothing can be prepared for the next one.
3. The time comes from the parent process with a one-time signature. What the program prints about its time does not count.
4. All known cases, the hidden ones and two drawn at random must be right.
5. Then pairs of original and candidate run in random order. The gain must be larger than the uncertainty in the known case and in the cases drawn at random, and no case may become more than 10 % slower. A program that stores the right answer of the known case therefore gets INCONCLUSIVE.

Verdicts: ACCEPTED, REJECTED, INCONCLUSIVE, FAILED TO BUILD, FAILED TO EXECUTE, UNSUPPORTED. `tests/test_harness.py` tries 18 cheating, broken or useless candidates, one honest improvement, a changed reference, and folders with links or pipes in them.

## Blender

`./viour.sh optimize examples/blender` searches the settings that must not change the picture: device (processor, CUDA, OptiX, HIP, oneAPI, as the machine has them), threads, acceleration structure, tiles. Samples and denoising are not settings here, because they do change it.

A path tracer makes noise, so the limit was measured (480×270, 32 samples, three scenes): the same scene and seed on processor, CUDA and OptiX differ by 59 dB or more; 29 instead of 32 samples already give 31 dB or less. The limit is 50 dB. Two runs on the processor can differ in two pixels by one step; the judge accepts that when both pass for each other under the same limits.

First verdict, 2026-12-30, on an i7-11800H with an RTX 3050 Ti Laptop: OptiX instead of the processor ACCEPTED, time ×0.53 (95 % 0.52 to 0.54) in the known scene, ×0.83 and ×0.81 in the two hidden ones, ×0.67 in the random ones. The time contains the start of Blender and the building of the scene, about the same for all, so longer renders should gain more; that was not measured. No other setting brought a clear gain on top.

## CUDA

`./viour.sh optimize examples/cuda --patches` lets a worker change CUDA code. The example is a box blur of 16-bit pictures, written the plain way on purpose; it computes with whole numbers, so the judge asks for the same bytes. It needs `nvcc`: from `PATH`, `CUDA_HOME`, the usual folders, or `nvcc` in `config/local.json`. The compiler is readable in the build sandbox, not writable.

Results of 2026-12-31 on an RTX 3050 Ti Laptop, whole program including its start:

| Version | Time | Verdict |
|---|---|---|
| best setting alone (blocks of 64x8 threads) | about ×0.98 | INCONCLUSIVE |
| no clamping inside the picture (code by Dory 4B on a PS4, first try), blocks 32 wide | ×0.63 (0.62 to 0.63) | ACCEPTED |
| rows and columns separately, blocks 32 wide (code by Claude) | ×0.31 (0.31 to 0.32) | ACCEPTED |

- The ideas and their wording are Claude's. Dory wrote two of three correctly at the first try. The largest one, with changes in three places, failed twice with three tries each: first she forgot to change the call, then, after the task was split into three blocks, her last answer had no valid edit block.
- Her own fourth idea was built after three tries and was not part of the winner.
- The code change alone gave about 5 % in the search; with wider blocks it gave 37 %, while wider blocks alone gave about 2 %. The search has to try settings again after a source change, and it does.

## Vulkan

`examples/vulkan` is the same blur as a Vulkan compute shader; it writes the same bytes as the CUDA version. Workers may change the shader only. `vk-mandelbrot` is a poor test for shader code: the graphics chip works for about 29 of its 460 ms, most of the rest is writing the PNG file.

Results of 2026-12-31 on the same chip, whole program:

| Version | Time | Verdict |
|---|---|---|
| no clamping inside the picture (code by Dory, first try) on its own | no gain | INCONCLUSIVE |
| workgroups 64 wide on their own | ×0.83, but no clear gain in the random cases | INCONCLUSIVE |
| both, workgroups of 128x1 | ×0.71 (0.70 to 0.73) | ACCEPTED |

**The first run missed this.** The search tried the shader change once on small workgroups, saw nothing and dropped it. It only looked at dropped changes again after a gain of more than 20 %, and wider workgroups gave 17 %. Now source changes are tried again on every better base. The second run, from the beginning, found the pair without help. `tests/test_search.py` has the case.

Earlier runs with source changes may have missed pairs in the same way. They were not repeated.

## Changes written by a language model

With `--patches` a worker proposes edits of the files in `sources`. An edit that compiles to exactly the same program is sent back. Everything else is built in the sandbox, measured like any other candidate and judged in the same way.

The original folder is never changed. An accepted version is a copy with its own launcher in `state/results/`.
