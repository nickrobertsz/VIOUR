---
target: native/src/makespan.h
lang: cpp
test: tests/cards/test_makespan.cpp
extra: tests/cards/check.h, native/src/rng.h
---
Ideal scheduling models: how long would tasks with known costs take on `lanes` parallel lanes?
- `inline double lockstep(const std::vector<double>& cost, size_t width, size_t groups)`: the tasks are cut in order into batches of `width` neighbours. A batch lasts as long as its most expensive task. `groups` batches run at the same time on independent machines: each next batch (in order) goes to the machine that becomes free first (the lowest number on a tie). Returns the time when all are finished.
- `inline double replenish(const std::vector<double>& cost, size_t lanes)`: every next task (in order) goes to the lane that becomes free first. Returns the time when all are finished.
- `inline double replenish_sorted(std::vector<double> cost, size_t lanes)`: the same after sorting the costs, largest first.
- `inline double longest_chain(const std::vector<double>& cost, const std::vector<int>& parent)`: parent[i] is the task that must be finished before task i, always with a smaller number than i, or -1. Returns the largest sum of costs along a chain.
- `inline double bound(const std::vector<double>& cost, const std::vector<int>& parent, size_t lanes)`: max(sum of the costs / lanes, longest_chain): no schedule can be faster.
All return 0 for no tasks.
