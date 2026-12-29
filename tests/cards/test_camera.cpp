#include "camera.h"
#include "check.h"
#include <algorithm>
using namespace viour;
int main() {
    auto p = make_path(500, 32, 0.25, 0, 1); CHECK(p.frames.size() == 500 && p.turns.empty(), "no turns"); CHECK(near(p.frames[0].x, 16) && near(p.frames[4].x, 17) && near(p.frames[4].y, 16), "straight on: x of frame 4 is %f", p.frames[4].x); CHECK(near(p.frames[64].x, 0, 1e-6) || near(p.frames[64].x, 32, 1e-6), "wraps around: %f", p.frames[64].x);
    auto a = make_path(3000, 32, 0.25, 100, 7), b = make_path(3000, 32, 0.25, 100, 7); CHECK(a.turns == b.turns && a.frames[2999].x == b.frames[2999].x, "repeatable"); CHECK(a.turns.size() > 12 && a.turns.size() < 60, "%zu turns in 3000 frames", a.turns.size()); for (auto& c : a.frames) CHECK(c.x >= 0 && c.x < 32 && c.y >= 0 && c.y < 32, "outside: %f %f", c.x, c.y);
    for (size_t f = 1; f < 3000; f++) CHECK((a.frames[f].angle != a.frames[f - 1].angle) == (std::find(a.turns.begin(), a.turns.end(), f) != a.turns.end()), "turns must list the frames where the angle changes");
    Camera c{0.5, 0.5, 0}; auto v = visible(c, 8, 2.1); CHECK(std::is_sorted(v.begin(), v.end()), "sorted"); auto in = [&](uint32_t row, uint32_t col) { return std::find(v.begin(), v.end(), row * 8 + col) != v.end(); }; CHECK(in(0, 0) && in(0, 1) && in(0, 2) && in(1, 0) && in(2, 0) && in(7, 0) && in(6, 0) && in(0, 7), "neighbours"); CHECK(!in(0, 6) && !in(0, 3) && !in(2, 2), "too far or behind"); CHECK(v.size() == 11, "%zu cells, expected 11", v.size());
    CHECK(make_path(0, 32, 1, 1, 1).frames.empty(), "empty");
}
