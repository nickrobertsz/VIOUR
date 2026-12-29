#pragma once

#include <algorithm>
#include <atomic>
#include <cstddef>
#include <thread>
#include <vector>

namespace viour {

template <class F>
inline void par_static(size_t n, unsigned threads, F f) {
    if (threads == 0) threads = 1;
    std::vector<std::thread> threads_vec;
    for (unsigned t = 1; t < threads; ++t) {
        threads_vec.emplace_back([n, t, threads, f]() {
            size_t start = (n * t) / threads;
            size_t end = (n * (t + 1)) / threads;
            for (size_t i = start; i < end; ++i) {
                f(i);
            }
        });
    }
    size_t start = (n * 0) / threads;
    size_t end = (n * 1) / threads;
    for (size_t i = start; i < end; ++i) {
        f(i);
    }
    for (auto& th : threads_vec) {
        if (th.joinable()) {
            th.join();
        }
    }
}

template <class F>
inline void par_interleaved(size_t n, unsigned threads, F f) {
    if (threads == 0) threads = 1;
    std::vector<std::thread> threads_vec;
    for (unsigned t = 1; t < threads; ++t) {
        threads_vec.emplace_back([n, t, threads, f]() {
            for (size_t i = t; i < n; i += threads) {
                f(i);
            }
        });
    }
    for (size_t i = 0; i < n; i += threads) {
        f(i);
    }
    for (auto& th : threads_vec) {
        if (th.joinable()) {
            th.join();
        }
    }
}

template <class F>
inline void par_dynamic(size_t n, unsigned threads, size_t chunk, F f) {
    if (threads == 0) threads = 1;
    if (chunk == 0) chunk = 1;
    std::atomic<size_t> pos{0};
    std::vector<std::thread> threads_vec;
    for (unsigned t = 1; t < threads; ++t) {
        threads_vec.emplace_back([&, n, chunk, f]() {
            while (true) {
                size_t p = pos.fetch_add(chunk, std::memory_order_relaxed);
                if (p >= n) return;
                for (size_t i = p; i < p + chunk && i < n; ++i) {
                    f(i);
                }
            }
        });
    }
    while (true) {
        size_t p = pos.fetch_add(chunk, std::memory_order_relaxed);
        if (p >= n) break;
        for (size_t i = p; i < p + chunk && i < n; ++i) {
            f(i);
        }
    }
    for (auto& th : threads_vec) {
        if (th.joinable()) {
            th.join();
        }
    }
}

template <class F>
inline void par_guided(size_t n, unsigned threads, size_t min_chunk, F f) {
    if (threads == 0) threads = 1;
    if (min_chunk == 0) min_chunk = 1;
    std::atomic<size_t> pos{0};
    std::vector<std::thread> threads_vec;
    auto work = [&, n, min_chunk, f]() {
        while (true) {
            size_t p = pos.load(std::memory_order_relaxed), chunk;
            do {        // the size belongs to the position: both are computed again after a failed exchange
                size_t remaining = n - p;
                if (remaining == 0) return;
                chunk = std::min(remaining, std::max(min_chunk, remaining / (2 * static_cast<size_t>(threads))));
            } while (!pos.compare_exchange_weak(p, p + chunk, std::memory_order_relaxed));
            for (size_t i = p; i < p + chunk && i < n; ++i) {
                f(i);
            }
        }
    };
    for (unsigned t = 1; t < threads; ++t) {
        threads_vec.emplace_back(work);
    }
    work();
    for (auto& th : threads_vec) {
        if (th.joinable()) {
            th.join();
        }
    }
}

inline double spread(const std::vector<double>& busy) {
    if (busy.empty()) return 0.0;
    double sum = 0.0;
    for (double v : busy) {
        sum += v;
    }
    double mean = sum / static_cast<double>(busy.size());
    if (mean == 0.0) return 0.0;
    double max_val = busy[0];
    for (double v : busy) {
        if (v > max_val) max_val = v;
    }
    return max_val / mean;
}

} // namespace viour
