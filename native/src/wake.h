#pragma once
#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <vector>
namespace viour {
struct Late { std::vector<double> us; };
using Clk = std::chrono::steady_clock;
inline Late sleeper(unsigned rounds, unsigned period_us) { Late l; l.us.reserve(rounds); auto next = Clk::now(); for (unsigned i = 0; i < rounds; i++) { next += std::chrono::microseconds(period_us); std::this_thread::sleep_until(next); l.us.push_back(std::max(0.0, std::chrono::duration<double, std::micro>(Clk::now()-next).count())); } return l; }
inline Late ping(unsigned rounds) { Late l; if (!rounds) return l; l.us.reserve(rounds); std::mutex m; std::condition_variable c; int turn = 0; Clk::time_point t;
 std::thread o([&] { for (unsigned i = 0; i < rounds; i++) { std::unique_lock k(m); c.wait(k, [&] { return turn == 1; }); auto n = Clk::now(); l.us.push_back(std::chrono::duration<double, std::micro>(n-t).count()); turn = 0; k.unlock(); c.notify_all(); } });
 for (unsigned i = 0; i < rounds; i++) { { std::lock_guard k(m); t = Clk::now(); turn = 1; } c.notify_all(); std::unique_lock k(m); c.wait(k, [&] { return turn == 0; }); } o.join(); return l; }
inline double quantile(std::vector<double> v, double q) { if (v.empty()) return 0; std::sort(v.begin(), v.end()); q = std::clamp(q, 0.0, 1.0)*double(v.size()-1); size_t i = size_t(q), j = std::min(i+1, v.size()-1); return v[i]+(v[j]-v[i])*(q-double(i)); }
inline size_t above(const std::vector<double>& v, double limit) { return size_t(std::count_if(v.begin(), v.end(), [&](double x) { return x > limit; })); }
}
