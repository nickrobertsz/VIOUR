---
target: native/src/camera.h
lang: cpp
test: tests/cards/test_camera.cpp
extra: tests/cards/check.h
context: native/src/rng.h
---
The recorded path of the camera through the synthetic scene. The world is a square of `cells` x `cells` ground cells, each 1 unit wide; positions wrap around. Uses "rng.h".
```
struct Camera { double x, y, angle; };
struct Path { std::vector<Camera> frames; std::vector<size_t> turns; };
inline Path make_path(size_t frames, double cells, double speed, double turn_every, uint64_t seed);
inline std::vector<uint32_t> visible(const Camera& c, uint32_t cells, double reach);
```
- make_path: start at x = y = cells / 2, angle 0, s = seed. For each frame number f from 0: when f > 0 and turn_every > 0 and unit(s) < 1 / turn_every: a sudden turn: angle += (unit(s) - 0.5) * 2 * pi, and f is added to `turns`. Then (for f > 0) x += cos(angle) * speed, y += sin(angle) * speed, both wrapped into [0, cells) with std::fmod (add cells when negative). Then store the camera. (unit(s) for the test is only called when the conditions before it hold.)
- visible: the numbers (row * cells + column, row from y) of all ground cells whose centre is at most `reach` away from the camera, with wrap-around distance (the shorter way in each direction), and that are in front: the dot product of (centre - camera, with the shorter way) and the direction (cos angle, sin angle) is >= -1. Sorted by number.
