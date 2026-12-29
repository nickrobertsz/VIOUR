#include "cpu_simd.h"
#include "check.h"
using namespace viour;
int main() {
    auto l = simd_levels(); CHECK(!l.empty() && l[0] == "scalar", "scalar is always first");
    for (auto& s : l) for (size_t n : {0u, 1u, 7u, 31u, 64u, 100u, 1037u}) { std::vector<float> a(n + 1), b(n + 1); double e = 0; for (size_t i = 0; i < n; i++) { a[i] = float(i % 13) - 5; b[i] = float(i % 7) + 0.5f; e += double(a[i]) * b[i]; } a[n] = b[n] = 1e9f; float g = dot(s, a.data(), b.data(), n); CHECK(std::fabs(g - e) <= 1e-3 * (1 + std::fabs(e)), "%s, n = %zu: got %f expected %f", s.c_str(), n, g, e); }
    float a[3] = {1, 2, 3}; CHECK(near(dot("neon", a, a, 3), 14, 1e-6), "unknown level uses the scalar code");
#if defined(__x86_64__)
    if (__builtin_cpu_supports("avx2")) CHECK(l.size() > 1 && l[1] == "avx2", "avx2 must be listed");
#endif
}
