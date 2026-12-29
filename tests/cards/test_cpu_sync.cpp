#include "cpu_sync.h"
#include "check.h"
using namespace viour;
int main() {
    for (unsigned t : {0u, 1u, 4u}) { uint64_t e = uint64_t(t ? t : 1) * 5000; CHECK(count_atomic(t, 5000) == e, "atomic %u", t); CHECK(count_mutex(t, 5000) == e, "mutex %u", t); CHECK(count_neighbours(t, 5000) == e, "neighbours %u", t); CHECK(count_padded(t, 5000) == e, "padded %u", t); }
    CHECK(ping_pong(2000) == 4000, "ping_pong"); CHECK(ping_pong(0) == 0 && count_atomic(3, 0) == 0, "nothing to do");
}
