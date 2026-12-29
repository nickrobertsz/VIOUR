#include "classify.h"
#include "rng.h"
#include "check.h"
#include <atomic>
#include <new>
#include <time.h>
static std::atomic<size_t> g_bytes{0};
void* operator new(size_t n) { g_bytes += n; if (void* p = std::malloc(n ? n : 1)) return p; std::abort(); }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, size_t) noexcept { std::free(p); }
static double cpu() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec + t.tv_nsec / 1e9; }
using namespace viour;
int main() {
    std::vector<uint32_t> i; CHECK(classify({0, 5, 0, 1, 1, 0}, i) == 3, "count"); CHECK((i == std::vector<uint32_t>{1, 3, 4, 0, 2, 5}), "order");
    CHECK(classify({}, i) == 0 && i.empty(), "empty"); CHECK(classify_mt({}, i, 4) == 0 && i.empty(), "empty, threads"); CHECK(classify_mt({1, 0}, i, 7) == 1 && i.size() == 2 && i[0] == 0, "more threads than tasks");
    uint64_t s = 3; std::vector<uint32_t> p(100003), a, b; for (auto& x : p) x = mix64(s) % 3 == 0; size_t k = classify(p, a);
    for (unsigned t : {0u, 1u, 2u, 3u, 8u}) { b.assign(5, 9); CHECK(classify_mt(p, b, t) == k, "count with %u threads", t); CHECK(a == b, "order with %u threads", t); }
    // big input: no copies of it, and the calling thread must not do the counting or the writing itself
    std::vector<uint32_t> big(6000000), x(big.size()), y(big.size()); for (auto& v : big) v = mix64(s) & 1; double t0 = cpu(); classify(big, x); double one = cpu() - t0; g_bytes = 0; t0 = cpu(); classify_mt(big, y, 4); double mt = cpu() - t0;
    CHECK(x == y, "big input"); CHECK(g_bytes < big.size(), "classify_mt allocated %zu bytes: it copies the input (capture pred by reference: [&, t])", g_bytes.load());
    CHECK(mt < 0.5 * one, "the calling thread used %.1f ms of processor time, classify alone %.1f ms: writing must be parallel too, each part from its own two start positions", mt * 1e3, one * 1e3);
}
