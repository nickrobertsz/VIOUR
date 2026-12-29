---
target: native/src/cpu_simd.h
lang: cpp
test: tests/cards/test_cpu_simd.cpp
extra: tests/cards/check.h, native/src/rng.h
sanitize: no
---
The same kernel with different instruction sets, chosen while the program runs. It must also compile on machines that are not x86: put everything that needs x86 between `#if defined(__x86_64__)` and `#endif`, and include <immintrin.h> only there.
Kernel: `float r = 0; for all i: r += a[i] * b[i];` (the order of the additions may differ).
- `inline float dot_scalar(const float* a, const float* b, size_t n)`: plain loop; mark it `__attribute__((optimize("no-tree-vectorize")))` only `#if defined(__GNUC__) && !defined(__clang__)`.
- x86 only: `__attribute__((target("avx2,fma"))) inline float dot_avx2(...)`: 4 sums of 8 floats with _mm256_loadu_ps and _mm256_fmadd_ps, 32 numbers for each step, then the sums are added up through a stored array of 8 floats, and the rest one by one.
- x86 only: `__attribute__((target("avx512f"))) inline float dot_avx512(...)`: the same with 4 sums of 16 floats, 64 numbers for each step, _mm512_loadu_ps, _mm512_fmadd_ps and a stored array of 16 floats.
- `inline std::vector<std::string> simd_levels()`: {"scalar"} and then, on x86, "avx2" when __builtin_cpu_supports("avx2") and __builtin_cpu_supports("fma"), and "avx512" when __builtin_cpu_supports("avx512f"). Call __builtin_cpu_init() first.
- `inline float dot(const std::string& level, const float* a, const float* b, size_t n)`: calls the function for the level; the scalar one for every name that is not known or not available in this build.
