---
priority: 1
target: native/src/classify.h
lang: cpp
test: tests/cards/test_classify.cpp
extra: tests/cards/check.h, native/src/rng.h
---
Classification of tasks on the CPU.
- `inline size_t classify(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index)`: `index` gets the numbers 0 .. n-1: first all tasks with pred != 0 in their old order, then all others in their old order. Returns how many have pred != 0. One thread, two passes: count, then write with two positions.
- `inline size_t classify_mt(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index, unsigned threads)`: exactly the same result with `threads` std::thread (treat 0 as 1): cut the input into `threads` parts of almost equal size (part t is from n * t / threads to n * (t + 1) / threads), count each part in parallel, compute the start positions of each part one after the other, then write each part in parallel. Join all threads.
