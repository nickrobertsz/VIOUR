#version 460
// Integer work for each pixel, so that a picture is the same, bit for bit, in every order of execution.
layout(push_constant) uniform P { float t; uint grid; uint load; uint seed; float camx, camy, zoom, bias; } p;
layout(location = 0) in vec3 v; layout(location = 0) out uvec4 o;
void main() { uint x = uint(v.x * 255.0) ^ (uint(v.y * 255.0) << 8) ^ (uint(v.z * 255.0) << 16); for (uint k = 0u; k < p.load; k++) { x = x * 1664525u + 1013904223u; x ^= x >> 13; } o = uvec4(x & 255u, (x >> 8) & 255u, (x >> 16) & 255u, 255u); }
