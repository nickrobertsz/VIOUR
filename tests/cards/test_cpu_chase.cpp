#include "cpu_chase.h"
#include "check.h"
using namespace viour;
int main() {
    for (size_t n : {1u, 2u, 1000u}) { auto r = make_ring(n, 4); CHECK(r.size() == n, "size"); size_t k = 0; uint32_t a = 0; do { a = r[a]; k++; } while (a != 0 && k <= n); CHECK(k == n, "the cycle has %zu of %zu places", k, n); CHECK(chase(r, n) == 0, "once around"); if (n > 2) CHECK(chase(r, 5, 7) == r[r[r[r[r[7]]]]], "five steps"); }
    CHECK(make_ring(100, 1) == make_ring(100, 1) && make_ring(100, 1) != make_ring(100, 2), "seed"); CHECK(make_ring(0, 1).empty(), "empty");
    auto c = conditions(100000, 0.1, 3); size_t k = 0; for (auto x : c) { CHECK(x < 2, "0 or 1"); k += x; } CHECK(k > 9500 && k < 10500, "%zu of 100000 with p 0.1", k);
    std::vector<uint32_t> v(100000); uint64_t s = 8; for (auto& x : v) x = uint32_t(mix64(s)); uint64_t e = 0; for (size_t i = 0; i < v.size(); i++) { if (c[i]) e += v[i] * 3u; else e ^= v[i]; }
    CHECK(branchy(c, v) == e, "branchy"); CHECK(branchless(c, v) == e, "branchless"); CHECK(branchy({}, {}) == 0 && branchless({}, {}) == 0, "empty");
}
