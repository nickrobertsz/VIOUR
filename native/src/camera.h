#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace viour {

inline uint64_t mix64(uint64_t& s) {
    uint64_t z = (s += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

inline double unit(uint64_t& s) {
    return double(mix64(s) >> 11) * 0x1.0p-53;
}

inline uint32_t task_work(uint32_t x, uint32_t iters) {
    for (uint32_t i = 0; i < iters; i++) {
        x = x * 1664525u + 1013904223u;
        x ^= x >> 13;
    }
    return x;
}

struct Camera {
    double x, y, angle;
};

struct Path {
    std::vector<Camera> frames;
    std::vector<size_t> turns;
};

inline Path make_path(size_t frames, double cells, double speed, double turn_every, uint64_t seed) {
    Path p;
    p.frames.reserve(frames);
    p.turns.reserve(frames);

    uint64_t s = seed;
    double x = cells / 2.0;
    double y = cells / 2.0;
    double angle = 0.0;

    for (size_t f = 0; f < frames; f++) {
        if (f > 0 && turn_every > 0 && unit(s) < 1.0 / turn_every) {
            angle += (unit(s) - 0.5) * 2.0 * std::numbers::pi;
            p.turns.push_back(f);
        }

        if (f > 0) {
            x += std::cos(angle) * speed;
            y += std::sin(angle) * speed;
            x = std::fmod(x, cells);
            if (x < 0.0) x += cells;
            y = std::fmod(y, cells);
            if (y < 0.0) y += cells;
        }

        p.frames.push_back(Camera{x, y, angle});
    }

    return p;
}

inline std::vector<uint32_t> visible(const Camera& c, uint32_t cells, double reach) {
    std::vector<uint32_t> out;

    for (uint32_t row = 0; row < cells; row++) {
        for (uint32_t col = 0; col < cells; col++) {
            double dx = std::fmod((col + 0.5) - c.x, cells);
            if (dx < 0.0) dx += cells;
            double dy = std::fmod((row + 0.5) - c.y, cells);
            if (dy < 0.0) dy += cells;

            double ddx = dx < cells / 2.0 ? dx : dx - cells;
            double ddy = dy < cells / 2.0 ? dy : dy - cells;

            double dist2 = ddx * ddx + ddy * ddy;
            if (dist2 > reach * reach) continue;

            double dot = ddx * std::cos(c.angle) + ddy * std::sin(c.angle);
            if (dot < -1.0) continue;

            out.push_back(row * cells + col);
        }
    }

    std::sort(out.begin(), out.end());
    return out;
}

} // namespace viour