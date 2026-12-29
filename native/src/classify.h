#pragma once

#include <cstddef>
#include <vector>
#include <thread>
#include <numeric>

namespace viour {

inline size_t classify(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index) {
    size_t n = pred.size();
    size_t count = 0;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] != 0) ++count;
    }
    index.resize(n);
    size_t pos = 0;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] != 0) {
            index[pos++] = i;
        }
    }
    size_t other_pos = count;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] == 0) {
            index[other_pos++] = i;
        }
    }
    return count;
}

inline size_t classify_mt(const std::vector<uint32_t>& pred, std::vector<uint32_t>& index, unsigned threads) {
    size_t n = pred.size();
    if (n == 0) {
        index.clear();
        return 0;
    }
    unsigned t = (threads == 0) ? 1 : static_cast<unsigned>(threads);
    if (t > n) t = n;
    std::vector<size_t> part_count(t, 0);
    std::vector<std::thread> threads_vec;
    for (unsigned tt = 0; tt < t; ++tt) {
        size_t start = (n * tt) / t;
        size_t end = (n * (tt + 1)) / t;
        threads_vec.emplace_back([pred, &part_count, start, end, tt] {
            size_t c = 0;
            for (size_t i = start; i < end; ++i) {
                if (pred[i] != 0) ++c;
            }
            part_count[tt] = c;
        });
    }
    for (auto& th : threads_vec) {
        th.join();
    }
    size_t count = 0;
    for (size_t i = 0; i < t; ++i) {
        count += part_count[i];
    }
    index.resize(n);
    size_t pos = 0;
    size_t start = 0;
    for (unsigned tt = 0; tt < t; ++tt) {
        size_t end = (n * (tt + 1)) / t;
        for (size_t i = start; i < end; ++i) {
            if (pred[i] != 0) {
                index[pos++] = i;
            }
        }
        start = end;
    }
    size_t other_pos = count;
    for (size_t i = 0; i < n; ++i) {
        if (pred[i] == 0) {
            index[other_pos++] = i;
        }
    }
    return count;
}

} // namespace viour

