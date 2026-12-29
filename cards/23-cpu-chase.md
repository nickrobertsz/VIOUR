---
target: native/src/cpu_chase.h
lang: cpp
test: tests/cards/test_cpu_chase.cpp
extra: tests/cards/check.h
context: native/src/rng.h
---
Memory latency and branch prediction kernels. Uses "rng.h".
- `inline std::vector<uint32_t> make_ring(size_t n, uint64_t seed)`: a random permutation with one single cycle through all n places (Sattolo): start with v[i] = i; for i from n - 1 down to 1: j = mix64(s) % i, swap v[i] and v[j]. `s` starts as seed.
- `inline uint32_t chase(const std::vector<uint32_t>& ring, size_t steps, uint32_t at = 0)`: repeats at = ring[at], `steps` times; returns at.
- `inline std::vector<uint8_t> conditions(size_t n, double p, uint64_t seed)`: each element is 1 when unit(s) < p, else 0.
- `inline uint64_t branchy(const std::vector<uint8_t>& c, const std::vector<uint32_t>& v)`: a sum starts at 0; for every i: if c[i] is not 0: sum += v[i] * 3u (as 32 bit), else sum ^= v[i]. Use a real `if`, so that the processor has to predict it, and put `asm volatile("" : "+r"(sum));` as the last statement inside both branches, so that the compiler keeps the branch.
- `inline uint64_t branchless(const std::vector<uint8_t>& c, const std::vector<uint32_t>& v)`: the same result without a branch: compute both possible new sums and choose with a mask: `mask = 0 - (uint64_t)(c[i] != 0)`.
