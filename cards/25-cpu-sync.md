---
target: native/src/cpu_sync.h
lang: cpp
test: tests/cards/test_cpu_sync.cpp
extra: tests/cards/check.h, native/src/rng.h
---
Costs of synchronisation between threads. Every function starts `threads` std::thread (0 counts as 1), joins them and returns the total count, which must be threads * each.
- `inline uint64_t count_atomic(unsigned threads, uint64_t each)`: all threads add 1 to the same std::atomic<uint64_t> with fetch_add and memory_order_relaxed.
- `inline uint64_t count_mutex(unsigned threads, uint64_t each)`: one ordinary uint64_t protected by a std::mutex, locked for every single addition.
- `inline uint64_t count_neighbours(unsigned threads, uint64_t each)`: every thread has its own std::atomic<uint64_t> in one std::vector, next to each other (they share cache lines); the sum is taken at the end.
- `inline uint64_t count_padded(unsigned threads, uint64_t each)`: the same, but every counter is in its own struct with alignas(64).
- `inline uint64_t ping_pong(uint64_t rounds)`: two threads take turns through one std::atomic<uint32_t> turn: thread 0 waits until turn == 0, counts, sets turn = 1; thread 1 waits until turn == 1, counts, sets turn = 0; each does this `rounds` times. Waiting: spin, and call std::this_thread::yield() after each 1000 unsuccessful looks. Use memory_order_acquire for reading and memory_order_release for writing. Returns the sum of both counts.
