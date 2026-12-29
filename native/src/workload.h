#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

#include "rng.h"

namespace viour {

struct Workload {
    std::vector<uint32_t> x;
    std::vector<uint32_t> iters;
    std::vector<uint32_t> pred;
};

inline Workload make_workload(size_t n, double p, uint32_t cheap, uint32_t costly, size_t cluster, double accuracy, uint64_t seed) {
    uint64_t s = seed;
    size_t k = static_cast<size_t>(std::llround(p * static_cast<double>(n)));
    std::vector<uint32_t> flags(n, 0);
    for (size_t i = 0; i < k; i++) flags[i] = 1;

    std::vector<std::vector<uint32_t>> blocks;
    if (cluster == 0) {
        blocks.emplace_back(flags);
    } else {
        size_t i = 0;
        while (i < n) {
            size_t len = std::min(cluster, n - i);
            blocks.emplace_back(flags.begin() + i, flags.begin() + i + len);
            i += len;
        }
    }

    if (cluster != 0) {
        size_t m = blocks.size();
        for (size_t i = m; i-- > 1; ) {
            size_t j = static_cast<size_t>(mix64(s) % (i + 1));
            std::swap(blocks[i], blocks[j]);
        }
        std::vector<uint32_t> shuffled;
        shuffled.reserve(n);
        for (size_t i = 0; i < m; i++) {
            shuffled.insert(shuffled.end(), blocks[i].begin(), blocks[i].end());
        }
        flags = shuffled;
    }

    std::vector<uint32_t> x(n), iters(n), pred(n);
    for (size_t i = 0; i < n; i++) {
        x[i] = static_cast<uint32_t>(mix64(s));
        double u = unit(s);
        bool is_exp = (u < accuracy);
        iters[i] = (flags[i] == 1) ? costly : cheap;
        pred[i] = is_exp ? (flags[i] == 1) : (flags[i] == 0);
    }

    return {x, iters, pred};
}

} // namespace viour