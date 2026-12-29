#pragma once

#include <cstddef>
#include <cstring>
#include <thread>
#include <vector>

namespace viour {

struct Arrays {
    std::vector<double> a;
    std::vector<double> b;
    std::vector<double> c;
};

inline Arrays make_arrays(size_t n) {
    Arrays v;
    v.a.assign(n, 0.0);
    v.b.assign(n, 0.0);
    v.c.assign(n, 2.0);
    for (size_t i = 0; i < n; ++i) {
        v.b[i] = 1.0 + static_cast<double>(i % 10);
    }
    return v;
}

inline void triad(Arrays& v, unsigned threads) {
    unsigned t = (threads == 0) ? 1u : threads;
    size_t n = v.a.size();
    if (n == 0) return;
    std::vector<std::thread> ths;
    for (unsigned i = 0; i < t; ++i) {
        ths.emplace_back([&, i] {
            size_t start = (n * static_cast<size_t>(i)) / static_cast<size_t>(t);
            size_t end = (n * static_cast<size_t>(i + 1)) / static_cast<size_t>(t);
            for (size_t j = start; j < end; ++j) {
                v.a[j] = v.b[j] + 3.0 * v.c[j];
            }
        });
    }
    for (auto& th : ths) {
        th.join();
    }
}

inline double read_sum(const Arrays& v, unsigned threads) {
    unsigned t = (threads == 0) ? 1u : threads;
    size_t n = v.b.size();
    if (n == 0) return 0.0;
    std::vector<std::thread> ths;
    std::vector<double> results(t);
    for (unsigned i = 0; i < t; ++i) {
        ths.emplace_back([&, i] {
            size_t start = (n * static_cast<size_t>(i)) / static_cast<size_t>(t);
            size_t end = (n * static_cast<size_t>(i + 1)) / static_cast<size_t>(t);
            double local = 0.0;
            for (size_t j = start; j < end; ++j) {
                local += v.b[j];
            }
            results[i] = local;
        });
    }
    for (auto& th : ths) {
        th.join();
    }
    double total = 0.0;
    for (unsigned i = 0; i < t; ++i) {
        total += results[i];
    }
    return total;
}

inline void copy_block(Arrays& v, unsigned threads) {
    unsigned t = (threads == 0) ? 1u : threads;
    size_t n = v.b.size();
    if (n == 0) return;
    std::vector<std::thread> ths;
    for (unsigned i = 0; i < t; ++i) {
        size_t start = (n * static_cast<size_t>(i)) / static_cast<size_t>(t);
        size_t end = (n * static_cast<size_t>(i + 1)) / static_cast<size_t>(t);
        ths.emplace_back([&, start, end] {
            std::memcpy(&v.a[start], &v.b[start], (end - start) * sizeof(double));
        });
    }
    for (auto& th : ths) {
        th.join();
    }
}

inline double bandwidth_gb(size_t bytes, double ms) {
    if (ms <= 0.0) return 0.0;
    return static_cast<double>(bytes) * 1000.0 / (1e9 * ms);
}

inline size_t triad_bytes(size_t n) {
    return n * 24;
}

} // namespace viour

