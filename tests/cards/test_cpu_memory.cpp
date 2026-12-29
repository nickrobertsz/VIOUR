#include "cpu_memory.h"
#include "check.h"
#include "threads.h"
using namespace viour;
int main() {
    for (unsigned t : {0u, 1u, 3u, 8u}) for (size_t n : {0u, 5u, 10007u}) { auto v = make_arrays(n); CHECK(v.a.size() == n && v.b.size() == n && v.c.size() == n, "sizes"); double e = 0; for (size_t i = 0; i < n; i++) { CHECK(v.a[i] == 0 && v.b[i] == 1 + double(i % 10) && v.c[i] == 2, "start values"); e += v.b[i]; } triad(v, t); for (size_t i = 0; i < n; i++) CHECK(v.a[i] == v.b[i] + 6, "triad %zu", i); CHECK(near(read_sum(v, t), e), "sum"); copy_block(v, t); CHECK(v.a == v.b, "copy"); }
    CHECK(near(bandwidth_gb(3000000, 1), 3) && bandwidth_gb(5, 0) == 0 && triad_bytes(10) == 240, "numbers");
    auto w = make_arrays(4000); double sum = 0;
    CHECK_THREADS("triad", triad(w, 4)); CHECK_THREADS("read_sum", sum = read_sum(w, 4)); CHECK_THREADS("copy_block", copy_block(w, 4)); CHECK(near(sum, 4000 * 5.5), "sum with 4 threads");
}
