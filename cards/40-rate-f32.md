---
target: native/shaders/rate_f32.comp
lang: glsl
extra: tests/cards/shader_check.py
test: tests/cards/test_rate_f32.py
---
Measures 32-bit floating-point arithmetic. The bindings and the numbers are given exactly:
```
#extension GL_EXT_scalar_block_layout : require
layout(local_size_x_id = 0) in;
layout(binding = 0, scalar) readonly buffer A { uvec4 a[]; };
layout(binding = 1, scalar) writeonly buffer O { uint o[]; };
layout(push_constant, scalar) uniform P { uint n, iters, mask, stride; } p;
```
`uint i = gl_GlobalInvocationID.x;` and return at once when i >= p.n.
Then `vec4 x = vec4(a[i] & 1023u) / 1024.0;` and p.iters times: `x = x * 0.75 + 0.125;` (8 operations for each step). At the end `o[i] = uint(dot(x, vec4(1.0)) * 1024.0);`
