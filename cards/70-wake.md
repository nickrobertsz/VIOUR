---
target: native/src/wake.h
lang: cpp
test: tests/cards/test_wake.cpp
extra: tests/cards/check.h
sanitize: no
priority: 1
worker: ps4-fat
---
How late does the system wake a sleeping thread? Times are std::chrono::steady_clock, results in microseconds.
- `struct Late { std::vector<double> us; };`
- `inline Late sleeper(unsigned rounds, unsigned period_us)`: takes the time now as `next`; repeats `rounds` times: next += period_us; std::this_thread::sleep_until(next); late = time now - next in microseconds as double, never below 0; store it. A round that is already late when it starts is measured in the same way. Reserve the vector before the first round.
- `inline Late ping(unsigned rounds)`: two threads wake each other with a std::mutex and a std::condition_variable. The caller stores the time in a shared variable, sets `turn = 1` under the mutex, unlocks and notifies. The other thread waits until turn == 1, takes the time now at once, stores now - stored time in microseconds, sets `turn = 0` and notifies. The caller waits until turn == 0 before the next round. Exactly `rounds` results, join before the return. With 0 rounds no thread is needed.
- `inline double quantile(std::vector<double> v, double q)`: sorts; index = q * (n - 1), linear between the two neighbours; 0 when v is empty; q is limited to 0..1.
- `inline size_t above(const std::vector<double>& v, double limit)`: how many values are > limit.
