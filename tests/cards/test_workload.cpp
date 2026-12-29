#include "workload.h"
#include "check.h"
#include <numeric>
using namespace viour;
int main() {
    auto a = make_workload(1000, 0.25, 8, 100, 1, 1.0, 5), b = make_workload(1000, 0.25, 8, 100, 1, 1.0, 5), c = make_workload(1000, 0.25, 8, 100, 1, 1.0, 6);
    CHECK(a.x == b.x && a.iters == b.iters && a.pred == b.pred, "same seed must give the same tasks"); CHECK(a.x != c.x && a.iters != c.iters, "another seed must give other tasks");
    CHECK(a.x.size() == 1000 && a.iters.size() == 1000 && a.pred.size() == 1000, "sizes"); size_t k = 0, runs = 1; for (size_t i = 0; i < 1000; i++) { CHECK(a.iters[i] == 8 || a.iters[i] == 100, "iters %u", a.iters[i]); k += a.iters[i] == 100; CHECK(a.pred[i] == (a.iters[i] == 100), "accuracy 1: prediction must be exact"); if (i) runs += a.iters[i] != a.iters[i - 1]; }
    CHECK(k == 250, "expected 250 expensive tasks, got %zu", k); CHECK(runs > 300, "cluster 1 must be well mixed, only %zu runs", runs);
    auto s = make_workload(1000, 0.25, 8, 100, 0, 1.0, 5); CHECK(s.iters[249] == 100 && s.iters[250] == 8 && s.iters[0] == 100, "cluster 0 is sorted, expensive first");
    auto d = make_workload(1024, 0.5, 1, 2, 64, 1.0, 9); runs = 1; k = 0; for (size_t i = 0; i < 1024; i++) { k += d.iters[i] == 2; if (i) runs += d.iters[i] != d.iters[i - 1]; } CHECK(runs <= 16 && runs > 3 && k == 512, "runs of 64: %zu runs, %zu expensive", runs, k);
    auto e = make_workload(20000, 0.5, 1, 2, 1, 0.8, 9); size_t hit = 0; for (size_t i = 0; i < 20000; i++) hit += e.pred[i] == (e.iters[i] == 2); CHECK(hit > 15600 && hit < 16400, "accuracy 0.8 gave %zu of 20000", hit);
    CHECK(make_workload(0, 0.5, 1, 2, 1, 1, 1).x.empty(), "empty"); CHECK(make_workload(10, 1.0, 1, 2, 3, 1, 1).iters[9] == 2, "p = 1"); auto t = make_workload(10, 0.3, 1, 2, 4, 1, 1); CHECK(std::accumulate(t.iters.begin(), t.iters.end(), 0u) == 13, "short last block");
    // one generator for everything: after shuffling 1000 blocks (999 draws, i from the last down to 1) the next draw is x[0]
    { uint64_t g = 5; for (int i = 0; i < 999; i++) mix64(g); uint32_t want = uint32_t(mix64(g)); CHECK(a.x[0] == want, "the generator must go on after the shuffle with the same s (no second start with seed), and the shuffle runs from the last block down to 1, not to 0"); }
}
