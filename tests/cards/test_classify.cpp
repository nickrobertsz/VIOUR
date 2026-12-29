#include "classify.h"
#include "rng.h"
#include "check.h"
using namespace viour;
int main() {
    std::vector<uint32_t> i; CHECK(classify({0, 5, 0, 1, 1, 0}, i) == 3, "count"); CHECK((i == std::vector<uint32_t>{1, 3, 4, 0, 2, 5}), "order");
    CHECK(classify({}, i) == 0 && i.empty(), "empty"); CHECK(classify_mt({}, i, 4) == 0 && i.empty(), "empty, threads"); CHECK(classify_mt({1, 0}, i, 7) == 1 && i.size() == 2 && i[0] == 0, "more threads than tasks");
    uint64_t s = 3; std::vector<uint32_t> p(100003), a, b; for (auto& x : p) x = mix64(s) % 3 == 0; size_t k = classify(p, a);
    for (unsigned t : {0u, 1u, 2u, 3u, 8u}) { b.assign(5, 9); CHECK(classify_mt(p, b, t) == k, "count with %u threads", t); CHECK(a == b, "order with %u threads", t); }
}
