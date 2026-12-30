# Applications

VIOUR optimises a program when it has an *adapter* for it: a JSON file in `viour/adapters/` or, for your own ones, in `config/adapters/`. For any other folder it reports what it finds there (languages, interfaces, build systems, programs without source) and changes nothing.

Included: `c-ray` (processor, C), `vk-mandelbrot` (Vulkan compute, C++), `blislab-1core` and `blislab` (matrix multiplication, C). Their source is not part of this repository; `source_url` in the adapter says where it is.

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

## Changes written by a language model

With `--patches` a worker proposes edits of the files in `sources`. An edit that compiles to exactly the same program is sent back. Everything else is built in the sandbox, measured like any other candidate and judged in the same way.

The original folder is never changed. An accepted version is a copy with its own launcher in `state/results/`.
