---
target: native/shaders/rate_i32.comp
lang: glsl
extra: tests/cards/shader_check.py
test: tests/cards/test_rate_i32.py
---
Measures 32-bit integer arithmetic. The bindings and the numbers are given exactly:
```
#extension GL_EXT_scalar_block_layout : require
layout(local_size_x_id = 0) in;
layout(binding = 0, scalar) readonly buffer A { uvec4 a[]; };
layout(binding = 1, scalar) writeonly buffer O { uint o[]; };
layout(push_constant, scalar) uniform P { uint n, iters, mask, stride; } p;
```
`uint i = gl_GlobalInvocationID.x;` and return at once when i >= p.n.
Then `uint x = a[i].x;` and p.iters times: `x = x * 1664525u + 1013904223u; x ^= x >> 13;`. At the end `o[i] = x;`
