---
target: native/src/residency.h
lang: cpp
test: tests/cards/test_residency.cpp
extra: tests/cards/check.h, native/src/rng.h
---
Decides which blocks of data stay in fast memory (for example video memory). Least recently used blocks leave first.
```
struct Residency {
    explicit Residency(size_t slots);
    struct Answer { size_t slot; bool loaded; int64_t evicted; };
    Answer use(uint64_t block);
    bool has(uint64_t block) const;
    uint64_t hits = 0, misses = 0, evictions = 0;
};
```
- `use(block)`: the block is needed now. When it is resident: hits + 1, answer {its slot, false, -1}. Otherwise misses + 1 and the block gets a slot: the free slot with the lowest number while there are free slots, else the slot of the block whose last use is the longest ago (evictions + 1, `evicted` is the number of that block, otherwise evicted is -1); loaded is true. In both cases the block is now the most recently used one.
- `has(block)`: is it resident? Changes nothing.
- With 0 slots `use` counts a miss and answers {0, true, -1} without keeping the block.
Must be fast for thousands of slots: use std::list and std::unordered_map (no search through all slots). Private members come after the public ones.
