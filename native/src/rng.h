#pragma once
#include <cstdint>
namespace viour {
inline uint64_t mix64(uint64_t& s) { uint64_t z = (s += 0x9E3779B97F4A7C15ull); z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; return z ^ (z >> 31); }
inline double unit(uint64_t& s) { return double(mix64(s) >> 11) * 0x1.0p-53; }   // [0, 1)
inline uint32_t task_work(uint32_t x, uint32_t iters) { for (uint32_t i = 0; i < iters; i++) { x = x * 1664525u + 1013904223u; x ^= x >> 13; } return x; }
}
