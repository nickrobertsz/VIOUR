#pragma once

#include <cstddef>
#include <string>
#include <vector>
#if defined(__x86_64__)
#include <immintrin.h>
#endif

namespace viour {

#if defined(__GNUC__) && !defined(__clang__)
__attribute__((optimize("no-tree-vectorize")))
#endif
inline float dot_scalar(const float* a, const float* b, size_t n) {
    float r = 0.0f;
    for (size_t i = 0; i < n; ++i) {
        r += a[i] * b[i];
    }
    return r;
}

#if defined(__x86_64__)

__attribute__((target("avx2,fma"))) inline float dot_avx2(const float* a, const float* b, size_t n) {
    const size_t step = 32;
    float result = 0.0f;

    __m256 sums[4] = {_mm256_set1_ps(0.0f), _mm256_set1_ps(0.0f), _mm256_set1_ps(0.0f), _mm256_set1_ps(0.0f)};
    __m256 a_vec[4], b_vec[4];

    for (size_t i = 0; i + step <= n; i += step) {
        for (int v = 0; v < 4; ++v) {
            a_vec[v] = _mm256_loadu_ps(&a[i + v * 8]);
            b_vec[v] = _mm256_loadu_ps(&b[i + v * 8]);
            sums[v] = _mm256_fmadd_ps(a_vec[v], b_vec[v], sums[v]);
        }
    }

    __m256 total = _mm256_add_ps(sums[0], sums[1]);
    total = _mm256_add_ps(total, sums[2]);
    total = _mm256_add_ps(total, sums[3]);
    float tmp[8];
    _mm256_storeu_ps(tmp, total);
    for (int j = 0; j < 8; ++j) {
        result += tmp[j];
    }

    for (size_t i = n - (n % step); i < n; ++i) {
        result += a[i] * b[i];
    }
    return result;
}

__attribute__((target("avx512f"))) inline float dot_avx512(const float* a, const float* b, size_t n) {
    const size_t step = 64;
    float result = 0.0f;

    __m512 sums[4] = {_mm512_set1_ps(0.0f), _mm512_set1_ps(0.0f), _mm512_set1_ps(0.0f), _mm512_set1_ps(0.0f)};
    __m512 a_vec[4], b_vec[4];

    for (size_t i = 0; i + step <= n; i += step) {
        for (int v = 0; v < 4; ++v) {
            a_vec[v] = _mm512_loadu_ps(&a[i + v * 16]);
            b_vec[v] = _mm512_loadu_ps(&b[i + v * 16]);
            sums[v] = _mm512_fmadd_ps(a_vec[v], b_vec[v], sums[v]);
        }
    }

    __m512 total = _mm512_add_ps(sums[0], sums[1]);
    total = _mm512_add_ps(total, sums[2]);
    total = _mm512_add_ps(total, sums[3]);
    float tmp[16];
    _mm512_storeu_ps(tmp, total);
    for (int j = 0; j < 16; ++j) {
        result += tmp[j];
    }

    for (size_t i = n - (n % step); i < n; ++i) {
        result += a[i] * b[i];
    }
    return result;
}

#endif

inline std::vector<std::string> simd_levels() {
    std::vector<std::string> levels = {"scalar"};
#if defined(__x86_64__)
    __builtin_cpu_init();
    if (__builtin_cpu_supports("avx2") && __builtin_cpu_supports("fma")) {
        levels.push_back("avx2");
    }
    if (__builtin_cpu_supports("avx512f")) {
        levels.push_back("avx512");
    }
#endif
    return levels;
}

inline float dot(const std::string& level, const float* a, const float* b, size_t n) {
#if defined(__x86_64__)
    if (level == "avx2") {
        return dot_avx2(a, b, n);
    }
    if (level == "avx512") {
        return dot_avx512(a, b, n);
    }
#endif
    return dot_scalar(a, b, n);
}
} // namespace viour
