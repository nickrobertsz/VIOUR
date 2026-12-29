---
target: native/shaders/rate_rand.comp
lang: glsl
extra: tests/cards/shader_check.py
test: tests/cards/test_rate_rand.py
---
Measures reading memory in random order. The bindings and the numbers are given exactly:
```
#extension GL_EXT_scalar_block_layout : require
layout(local_size_x_id = 0) in;
layout(binding = 0, scalar) readonly buffer A { uvec4 a[]; };
layout(binding = 1, scalar) writeonly buffer O { uint o[]; };
layout(push_constant, scalar) uniform P { uint n, iters, mask, stride; } p;
```
`uint i = gl_GlobalInvocationID.x;` and return at once when i >= p.n.
Then `uvec4 s = uvec4(i);` and for k from 0 to p.iters - 1: `s ^= a[(s.x * 1664525u + s.y + k * 1013904223u) & p.mask];`. At the end `o[i] = s.x ^ s.y ^ s.z ^ s.w;`
