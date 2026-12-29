#include "residency.h"
#include "check.h"
#include "rng.h"
#include <map>
using namespace viour;
int main() {
    Residency r(2); auto a = r.use(10); CHECK(a.slot == 0 && a.loaded && a.evicted == -1, "first"); a = r.use(11); CHECK(a.slot == 1 && a.loaded, "second"); a = r.use(10); CHECK(a.slot == 0 && !a.loaded && a.evicted == -1, "hit"); a = r.use(12); CHECK(a.slot == 1 && a.loaded && a.evicted == 11, "11 must leave, evicted %ld", long(a.evicted));
    CHECK(r.has(10) && !r.has(11) && r.has(12), "has"); CHECK(r.hits == 1 && r.misses == 3 && r.evictions == 1, "counters %lu %lu %lu", (unsigned long)r.hits, (unsigned long)r.misses, (unsigned long)r.evictions); (void)r.has(10); a = r.use(13); CHECK(a.evicted == 10, "has() must not count as a use");
    Residency z(0); a = z.use(1); CHECK(a.loaded && a.slot == 0 && a.evicted == -1 && !z.has(1) && z.misses == 1, "no slots");
    Residency q(500); std::map<uint64_t, uint64_t> last; std::map<size_t, uint64_t> at; uint64_t s = 1; for (uint64_t t = 1; t <= 60000; t++) { uint64_t b = mix64(s) % 700; bool in = last.count(b); auto x = q.use(b); CHECK(x.loaded == !in, "step %lu", (unsigned long)t); if (x.evicted >= 0) { uint64_t o = 0, w = ~0ull; for (auto& [k, v] : last) if (v < w) { w = v; o = k; } CHECK(uint64_t(x.evicted) == o, "wrong block left"); last.erase(o); } if (!in) at[x.slot] = b; CHECK(at[x.slot] == b, "slot"); last[b] = t; CHECK(last.size() <= 500, "too many"); }
}
