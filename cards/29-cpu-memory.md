---
target: native/src/cpu_memory.h
lang: cpp
test: tests/cards/test_cpu_memory.cpp
extra: tests/cards/check.h, tests/cards/threads.h, native/src/rng.h
---
Memory bandwidth kernels with threads.
- `struct Arrays { std::vector<double> a, b, c; };`
- `inline Arrays make_arrays(size_t n)`: a all 0, b[i] = 1 + i % 10, c[i] = 2.
- `inline void triad(Arrays& v, unsigned threads)`: a[i] = b[i] + 3.0 * c[i], with `threads` std::thread (0 counts as 1), thread t does the block from n * t / threads to n * (t + 1) / threads; join.
- `inline double read_sum(const Arrays& v, unsigned threads)`: the sum of all b, each thread sums its own block in a local variable; the results are added in the order of the threads.
- `inline void copy_block(Arrays& v, unsigned threads)`: copies b to a with std::memcpy, a block for each thread as above.
- `inline double bandwidth_gb(size_t bytes, double ms)`: gigabytes (1e9 bytes) per second; 0 when ms <= 0.
- `inline size_t triad_bytes(size_t n)`: n * 24. 
