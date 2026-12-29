#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>

namespace viour {

inline double lockstep(const std::vector<double>& cost, size_t width, size_t groups) {
    if (cost.empty()) return 0.0;
    if (groups == 0) return 0.0;
    size_t total = cost.size();
    size_t batches = (total + width - 1) / width;
    if (batches == 0) return 0.0;
    std::vector<double> batch_costs(batches, 0.0);
    for (size_t i = 0; i < total; ++i) {
        size_t b = i / width;
        if (cost[i] > batch_costs[b]) batch_costs[b] = cost[i];
    }
    std::vector<double> free(groups, 0.0);
    for (size_t b = 0; b < batches; ++b) {
        size_t best = 0;
        for (size_t l = 1; l < groups; ++l) {
            if (free[l] < free[best]) best = l;
        }
        free[best] = std::max(free[best], free[best] + batch_costs[b]);
    }
    double result = 0.0;
    for (double f : free) {
        if (f > result) result = f;
    }
    return result;
}

inline double replenish(const std::vector<double>& cost, size_t lanes) {
    if (cost.empty()) return 0.0;
    if (lanes == 0) return 0.0;
    std::vector<double> free(lanes, 0.0);
    double time = 0.0;
    for (double c : cost) {
        size_t best = 0;
        for (size_t l = 1; l < lanes; ++l) {
            if (free[l] < free[best]) best = l;
        }
        free[best] = free[best] + c;
        if (free[best] > time) time = free[best];
    }
    return time;
}

inline double replenish_sorted(std::vector<double> cost, size_t lanes) {
    if (cost.empty()) return 0.0;
    if (lanes == 0) return 0.0;
    std::sort(cost.begin(), cost.end(), std::greater<double>());
    std::vector<double> free(lanes, 0.0);
    double time = 0.0;
    for (double c : cost) {
        size_t best = 0;
        for (size_t l = 1; l < lanes; ++l) {
            if (free[l] < free[best]) best = l;
        }
        free[best] = free[best] + c;
        if (free[best] > time) time = free[best];
    }
    return time;
}

inline double longest_chain(const std::vector<double>& cost, const std::vector<int>& parent) {
    if (cost.empty()) return 0.0;
    size_t n = cost.size();
    std::vector<double> dp(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        double best = cost[i];
        int p = parent[i];
        if (p != -1) {
            best = cost[i] + dp[p];
        }
        dp[i] = best;
    }
    double maxv = 0.0;
    for (size_t i = 0; i < n; ++i) {
        if (dp[i] > maxv) maxv = dp[i];
    }
    return maxv;
}

inline double bound(const std::vector<double>& cost, const std::vector<int>& parent, size_t lanes) {
    if (cost.empty()) return 0.0;
    if (lanes == 0) return 0.0;
    double total = 0.0;
    for (double c : cost) total += c;
    double chain = longest_chain(cost, parent);
    double result = std::max(total / static_cast<double>(lanes), chain);
    return result;
}

} // namespace viour


