#include "wake.h"
#include "check.h"
using namespace viour;
int main() {
    auto t = std::chrono::steady_clock::now(); auto s = sleeper(50, 2000); double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now()-t).count();
    CHECK(s.us.size() == 50, "%zu results", s.us.size()); CHECK(ms >= 99.9 && ms < 1000, "50 periods of 2 ms took %f ms", ms); for (double x : s.us) CHECK(x >= 0 && x < 500000, "late by %f", x);
    CHECK(sleeper(0, 100).us.empty(), "no rounds"); auto p = ping(2000); CHECK(p.us.size() == 2000, "%zu results", p.us.size()); double all = 0; for (double x : p.us) { CHECK(x >= 0 && x < 500000, "ping %f", x); all += x; } CHECK(all > 0, "all results are 0"); CHECK(ping(0).us.empty(), "no rounds");
    CHECK(near(quantile({4, 1, 3, 2}, .5), 2.5), "median"); CHECK(near(quantile({4, 1, 3, 2}, 1), 4) && near(quantile({4, 1, 3, 2}, 0), 1), "ends"); CHECK(near(quantile({10, 20}, .25), 12.5), "between"); CHECK(quantile({}, .5) == 0, "empty"); CHECK(near(quantile({1, 2}, 7), 2) && near(quantile({1, 2}, -1), 1), "limits"); CHECK(near(quantile({5}, .99), 5), "one");
    CHECK(above({1, 2, 3}, 2) == 1 && above({}, 0) == 0, "above");
}
