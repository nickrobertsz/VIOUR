#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <utility>
#include <vector>

#include "rng.h"

namespace viour {

struct Workload {
    std::vector<uint32_t> x, iters, pred;
};

inline Workload make_workload(size_t n, double p, uint32_t cheap, uint32_t costly, size_t cluster, double accuracy, uint64_t seed) {
    Workload w;
    w.x.resize(n);
    w.iters.resize(n);
    w.pred.resize(n);

    if (n == 0) return w;

    size_t k = static_cast<size_t>(std::llround(p * static_cast<double>(n)));
    std::vector<uint8_t> flags(n, 0);
    for (size_t i = 0; i < k; ++i) {
        flags[i] = 1;
    }

    if (cluster != 0) {
        std::vector<std::vector<uint8_t>> blocks;
        for (size_t i = 0; i < n; i += cluster) {
            std::vector<uint8_t> block(flags.begin() + i, flags.begin() + std::min(i + cluster, n));
            blocks.push_back(std::move(block));
        }
        std::vector<size_t> order(blocks.size());
        for (size_t i = 0; i < order.size(); ++i) {
            order[i] = i;
        }
        uint64_t s = seed;
        for (size_t i = order.size(); i-- > 0;) {
            size_t j = static_cast<size_t>(mix64(s) % (i + 1));
            std::swap(order[i], order[j]);
        }
        std::vector<uint8_t> new_flags;
        for (size_t i = 0; i < order.size(); ++i) {
            new_flags.insert(new_flags.end(), blocks[order[i]].begin(), blocks[order[i]].end());
        }
        flags = std::move(new_flags);
    }

    uint64_t s = seed;
    for (size_t i = 0; i < n; ++i) {
        w.x[i] = static_cast<uint32_t>(mix64(s));
        double u = unit(s);
        w.pred[i] = (u < accuracy) ? flags[i] : (1 - flags[i]);
        w.iters[i] = flags[i] ? costly : cheap;
    }

    return w;
}

} // namespace viour

