#include "parallel.h"
#include "check.h"
#include <memory>
#include <mutex>
#include <set>
using namespace viour;
template <class G> void once(const char* w, G g) {
    for (size_t n : {0u, 1u, 7u, 1000u, 4099u}) for (unsigned t : {0u, 1u, 3u, 8u}) { std::unique_ptr<std::atomic<int>[]> c(new std::atomic<int>[n + 1]()); g(n, t, [&](size_t i) { if (i < n) c[i]++; else c[n]++; }); for (size_t i = 0; i < n; i++) CHECK(c[i] == 1, "%s: task %zu of %zu was done %d times with %u threads", w, i, n, int(c[i]), t); CHECK(c[n] == 0, "%s: a task beyond the end", w); }
}
int main() {
    once("static", [](size_t n, unsigned t, auto f) { par_static(n, t, f); }); once("interleaved", [](size_t n, unsigned t, auto f) { par_interleaved(n, t, f); });
    for (size_t k : {0u, 1u, 64u}) { once("dynamic", [k](size_t n, unsigned t, auto f) { par_dynamic(n, t, k, f); }); once("guided", [k](size_t n, unsigned t, auto f) { par_guided(n, t, k, f); }); }
    std::mutex m; std::set<std::thread::id> ids; par_static(8, 4, [&](size_t) { std::lock_guard<std::mutex> l(m); ids.insert(std::this_thread::get_id()); }); CHECK(ids.size() == 4 && ids.count(std::this_thread::get_id()), "4 threads must work, the calling one too; saw %zu", ids.size());
    CHECK(near(spread({1, 1, 4}), 2) && spread({}) == 0 && spread({0, 0}) == 0, "spread");
}
