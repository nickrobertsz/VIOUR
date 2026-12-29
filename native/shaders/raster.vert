#version 460
// Many small quads without vertex buffers; the camera moves with p.t. The same shader feeds the picture and the shadow map.
layout(push_constant) uniform P { float t; uint grid; uint load; uint seed; float camx, camy, zoom, bias; } p;
layout(location = 0) out vec3 v;
uint h(uint x) { x = (x ^ 61u) ^ (x >> 16); x *= 9u; x ^= x >> 4; x *= 0x27d4eb2du; return x ^ (x >> 15); }
const vec2 Q[6] = vec2[6](vec2(0, 0), vec2(1, 0), vec2(1, 1), vec2(0, 0), vec2(1, 1), vec2(0, 1));
void main() {
    uint i = gl_VertexIndex / 6u, gx = i % p.grid, gy = i / p.grid; vec2 q = Q[gl_VertexIndex % 6]; uint r = h(i ^ p.seed);
    vec2 c = (vec2(gx, gy) + q * (0.6 + 0.8 * float(r & 255u) / 255.0)) / float(p.grid); c = (c - vec2(p.camx, p.camy)) * 2.0 * p.zoom;
    gl_Position = vec4(c, float((r >> 8) & 0xffffu) / 65536.0 * 0.9 + 0.05, 1.0); v = vec3(q, float(r >> 24) / 255.0);
}
