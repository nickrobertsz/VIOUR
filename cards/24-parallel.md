---
target: native/src/parallel.h
lang: cpp
test: tests/cards/test_parallel.cpp
extra: tests/cards/check.h, native/src/rng.h
---
Distributes tasks over threads in four ways. `f` is any callable `f(size_t i)`; every i from 0 to n - 1 is called exactly once. `threads` 0 counts as 1. The calling thread works too: start threads - 1 std::thread and join them.
- `template <class F> void par_static(size_t n, unsigned threads, F f)`: thread t does the block from n * t / threads to n * (t + 1) / threads.
- `template <class F> void par_interleaved(size_t n, unsigned threads, F f)`: thread t does t, t + threads, t + 2 * threads, ...
- `template <class F> void par_dynamic(size_t n, unsigned threads, size_t chunk, F f)`: a shared std::atomic<size_t> gives out chunks of `chunk` neighbours (0 counts as 1) until all are given out.
- `template <class F> void par_guided(size_t n, unsigned threads, size_t min_chunk, F f)`: like dynamic, but the size of the next chunk is max(min_chunk, remaining / (2 * threads)) with remaining = n - position, and never more than remaining (min_chunk 0 counts as 1). Take it with a compare_exchange_weak loop on the shared position.
Also `inline double spread(const std::vector<double>& busy)`: largest / mean of the busy times; 0 for an empty list or a mean of 0.
