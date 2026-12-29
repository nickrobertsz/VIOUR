#include "makespan.h"
#include "check.h"
using namespace viour;
int main() {
    std::vector<double> c{1, 9, 1, 1, 9, 1, 1, 1};
    CHECK(near(lockstep(c, 4, 1), 18), "got %f, expected 18", lockstep(c, 4, 1)); CHECK(near(lockstep(c, 4, 2), 9), "got %f", lockstep(c, 4, 2)); CHECK(near(lockstep(c, 2, 2), 10), "batches 9 1 9 1 on 2 machines: got %f, expected 10", lockstep(c, 2, 2)); CHECK(near(lockstep(c, 3, 1), 9 + 9 + 1), "short last batch: got %f", lockstep(c, 3, 1));
    CHECK(near(replenish(c, 1), 24), "got %f", replenish(c, 1)); CHECK(near(replenish(c, 2), 12), "got %f, expected 12", replenish(c, 2)); CHECK(near(replenish(c, 100), 9), "got %f", replenish(c, 100));
    CHECK(near(replenish({1, 1, 1, 1, 4}, 2), 6), "got %f", replenish({1, 1, 1, 1, 4}, 2)); CHECK(near(replenish_sorted({1, 1, 1, 1, 4}, 2), 4), "got %f", replenish_sorted({1, 1, 1, 1, 4}, 2));
    CHECK(near(longest_chain({1, 2, 3, 4, 5}, {-1, 0, -1, 1, 2}), 8), "got %f, expected 8", longest_chain({1, 2, 3, 4, 5}, {-1, 0, -1, 1, 2})); CHECK(near(bound({1, 2, 3, 4, 5}, {-1, 0, -1, 1, 2}, 1), 15), "bound"); CHECK(near(bound({1, 2, 3, 4, 5}, {-1, 0, -1, 1, 2}, 8), 8), "bound");
    CHECK(lockstep({}, 4, 1) == 0 && replenish({}, 2) == 0 && longest_chain({}, {}) == 0 && bound({}, {}, 2) == 0, "empty");
}
