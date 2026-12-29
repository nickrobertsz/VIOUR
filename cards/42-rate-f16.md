---
target: native/shaders/rate_f16.comp
lang: glsl
extra: tests/cards/shader_check.py
test: tests/cards/test_rate_f16.py
---
Measures 16-bit floating-point arithmetic. The bindings and the numbers are given exactly:
```
#extension GL_EXT_scalar_block_layout : require
layout(local_size_x_id = 0) in;
layout(binding = 0, scalar) readonly buffer A { uvec4 a[]; };
layout(binding = 1, scalar) writeonly buffer O { uint o[]; };
layout(push_constant, scalar) uniform P { uint n, iters, mask, stride; } p;
```
`uint i = gl_GlobalInvocationID.x;` and return at once when i >= p.n.
Also `#extension GL_EXT_shader_explicit_arithmetic_types_float16 : require`. Then `f16vec4 x = f16vec4(vec4(a[i] & 63u) / 64.0);` and p.iters times: `x = x * float16_t(0.75) + float16_t(0.125);` (8 operations for each step). At the end `o[i] = uint(dot(vec4(x), vec4(1.0)) * 1024.0);`
