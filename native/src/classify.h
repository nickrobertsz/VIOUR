#pragma once

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <new>
#include <thread>
#include <vector>

namespace viour {

inline size_t classify(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index) {
    size_t n = pred.size();
    index.resize(n);
    size_t count = 0;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] != 0) ++count;
    }
    size_t one = 0, other = count;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] != 0) {
            index[one++] = i;
        } else {
            index[other++] = i;
        }
    }
    return count;
}

inline size_t classify_mt(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index, unsigned threads) {
    size_t n = pred.size();
    if (threads == 0) {
        threads = 1;
    }
    index.resize(n);
    if (n == 0) {
        return 0;
    }
    std::vector<size_t> part_count(threads, 0);
    std::vector<std::thread> threads_vec;
    for (unsigned t = 0; t < threads; ++t) {
        size_t start = (n * t) / threads;
        size_t end = (n * (t + 1)) / threads;
        threads_vec.emplace_back([&, t, start, end] {
            size_t local_count = 0;
            for (size_t i = start; i < end; ++i) {
                if (pred[i] != 0) {
                    ++local_count;
                }
            }
            part_count[t] = local_count;
        });
    }
    for (auto& th : threads_vec) {
        th.join();
    }
    threads_vec.clear();
    std::vector<size_t> first_one(threads, 0);
    size_t total = 0;
    for (unsigned t = 0; t < threads; ++t) {
        first_one[t] = total;
        total += part_count[t];
    }
    std::vector<size_t> first_other(threads, 0);
    for (unsigned t = 0; t < threads; ++t) {
        size_t start = (n * t) / threads;
        first_other[t] = total + (start - first_one[t]);
    }
    for (unsigned t = 0; t < threads; ++t) {
        size_t start = (n * t) / threads;
        size_t end = (n * (t + 1)) / threads;
        threads_vec.emplace_back([&, t, start, end] {
            size_t one = first_one[t];
            size_t other = first_other[t];
            for (size_t i = start; i < end; ++i) {
                if (pred[i] != 0) {
                    index[one++] = i;
                } else {
                    index[other++] = i;
                }
            }
        });
    }
    for (auto& th : threads_vec) {
        th.join();
    }
    return total;
}

} // namespace viour

