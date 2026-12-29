#pragma once
#include <cstdint>
#include <vector>
#include "rng.h"

namespace viour {
inline std::vector<uint32_t> make_ring(size_t n, uint64_t seed) {
    std::vector<uint32_t> v(n);
    for (size_t i = 0; i < n; ++i) v[i] = static_cast<uint32_t>(i);
    if (n == 0) return v;
    uint64_t s = seed;
    for (size_t i = n - 1; i > 0; --i) {
        size_t j = static_cast<size_t>(mix64(s) % static_cast<uint64_t>(i));
        std::swap(v[i], v[j]);
    }
    return v;
}

inline uint32_t chase(const std::vector<uint32_t>& ring, size_t steps, uint32_t at = 0) {
    uint32_t a = at;
    for (size_t i = 0; i < steps; ++i) {
        a = ring[a];
    }
    return a;
}

inline std::vector<uint8_t> conditions(size_t n, double p, uint64_t seed) {
    std::vector<uint8_t> c(n);
    uint64_t s = seed;
    for (size_t i = 0; i < n; ++i) {
        c[i] = static_cast<uint8_t>((unit(s) < p) ? 1 : 0);
    }
    return c;
}

inline uint64_t branchy(const std::vector<uint8_t>& c, const std::vector<uint32_t>& v) {
    uint64_t sum = 0;
    for (size_t i = 0; i < c.size(); ++i) {
        if (c[i] != 0) {
            sum += v[i] * 3u;
            asm volatile("" : "+r"(sum));
        } else {
            sum ^= v[i];
            asm volatile("" : "+r"(sum));
        }
    }
    return sum;
}

inline uint64_t branchless(const std::vector<uint8_t>& c, const std::vector<uint32_t>& v) {
    uint64_t sum = 0;
    for (size_t i = 0; i < c.size(); ++i) {
        uint64_t mask = 0 - (uint64_t)(c[i] != 0);
        uint64_t add = sum + (v[i] * 3u);
        uint64_t x = sum ^ v[i];
        sum = (add & mask) | (x & ~mask);
    }
    return sum;
}
}
