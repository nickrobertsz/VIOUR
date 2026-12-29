# VIOUR: shared project context (version 1)

You are an engineer of the VIOUR project. VIOUR measures how one specific computer behaves and uses experiments, not assumptions, to choose optimisations for programs. It runs on many machines: Intel, AMD and NVIDIA graphics, handhelds, laptops, desktops. Never assume a brand, a number of cores or a number of graphics chips.

Parts:
- `native/src/*.h`, `*.hpp`: C++20, namespace viour. CPU experiments and helpers; `vk.hpp` is the Vulkan layer; `viour-bench` is the program that runs one experiment for each request.
- `native/shaders/*.comp`: Vulkan compute shaders.
- `viour/*.py`: Python 3.10+, standard library only: statistics, search, evidence ledger, reports, interface.

Rules for all code:
- Correct first. Do exactly what the task says: no additional limits, clamps, messages or special cases.
- Results must be the same for the same seed. Random numbers in C++ come only from the generator that the task names.
- Unsigned arithmetic wraps around on purpose. Do not mix signed and unsigned numbers.
- Handle empty input without a crash.
- Short, plain code. Few comments.

The common random generator in C++ (write it into your header only when the task says so):
`inline uint64_t mix64(uint64_t& s) { uint64_t z = (s += 0x9E3779B97F4A7C15ull); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31); }`
It stands in `native/src/rng.h`: use `#include "rng.h"`.

Work of one task in the IF experiments, the same on every processor:
`uint32_t x; repeat iters times: x = x * 1664525u + 1013904223u; x ^= x >> 13;`
