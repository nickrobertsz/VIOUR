---
priority: 1
target: native/src/workload.h
lang: cpp
test: tests/cards/test_workload.cpp
extra: tests/cards/check.h
context: native/src/rng.h
---
Makes the synthetic tasks of the IF experiments. Uses "rng.h" (mix64, unit).
```
struct Workload { std::vector<uint32_t> x, iters, pred; };
inline Workload make_workload(size_t n, double p, uint32_t cheap, uint32_t costly, size_t cluster, double accuracy, uint64_t seed);
```
- Exactly `k = (size_t)std::llround(p * n)` tasks are expensive. Build a vector of n class flags: the first k are 1, the rest 0.
- `cluster` is the length of the runs of equal tasks. cluster == 0: leave the flags as they are (perfectly sorted). Otherwise cut the flags into blocks of `cluster` neighbours (the last block may be shorter) and shuffle the order of the blocks: Fisher-Yates over the block numbers, for i from the last down to 1: j = mix64(s) % (i + 1), swap; then write the blocks one after the other in the new order.
- `s` starts as `seed` and is used for everything: first the shuffle, then for each task in order: x[i] = (uint32_t)mix64(s); then one u = unit(s) for the prediction.
- iters[i] = costly for flag 1, cheap for flag 0. pred[i] = the flag when u < accuracy, otherwise the opposite (1 - flag).
