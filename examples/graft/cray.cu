// SPDX-License-Identifier: GPL-2.0-or-later
// c-ray is free software under the GPL, and what is learned from its machine code stays under it.
// The ray tracer c-ray 1.1 draws with the processor. This moves its whole rendering to the graphics chip, in the finished program and without its source:
// everything below was read out of the stripped binary with Ghidra through REA (functions 0x401a60, 0x4018d0, 0x4017c0, 0x4011f0, 0x400cb0), addresses of the scene included.
// The program starts its threads as always. The first one to ask for a line gets the whole picture made; the others come to work and find it done.
#include <cuda_runtime.h>
#include <mutex>
#include <vector>
#include "graft.h"
typedef double real;        // the original computes in double precision, and in single precision its many small mirror balls show another picture (28 dB)
#define F __device__ __forceinline__
#define CHECK(x) do { cudaError_t e = (x); if (e != cudaSuccess) { fprintf(stderr, "graft: %s\n", cudaGetErrorString(e)); exit(1); } } while (0)
struct V { real x, y, z; };
F V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
F V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
F V operator*(V a, real s) { return {a.x * s, a.y * s, a.z * s}; }
F real dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
struct Ball { V p; real r; V c; real spow, refl; };
struct Rough { float x, y, z, r; };
struct Scene { int w, h, rays, balls, lights; double aspect, cam[3], to[3]; double light[16][3]; };
__constant__ Scene S;
// Can the ray hit this ball before `best`? In single precision, which this chip computes 64 times as fast. It may say yes too often, never no by mistake: the allowances are larger than the rounding errors.
F bool maybe(const Rough& b, float ox, float oy, float oz, float oo, float dx, float dy, float dz, float inv, float best) {
    float x = ox - b.x, y = oy - b.y, z = oz - b.z, qq = x * x + y * y + z * z, t = -(x * dx + y * dy + z * dz) * inv, nx = x + dx * t, ny = y + dy * t, nz = z + dz * t, k = b.r * b.r * 1.002f + (qq + oo) * 1e-7f - (nx * nx + ny * ny + nz * nz);
    if (k < 0) return false;
    if (t < 0 && qq > b.r * b.r * 1.002f + (qq + oo) * 1e-6f) return false;
    return t - sqrtf(k * inv) <= best * 1.001f + 1e-4f;
}
// Distance along a ray from o to o + d, as a share of d; negative: no hit. Not the formula of the original: that one subtracts large squares and loses digits.
F real hit(const Ball& b, V o, V d, real dd) {
    V q = o - b.p; real t0 = -dot(q, d) / dd; V n = q + d * t0; real k = b.r * b.r - dot(n, n); if (k < 0) return -1;
    real s = sqrt(k / dd), c = dot(q, q) - b.r * b.r, far_ = t0 >= 0 ? t0 + s : t0 - s, other = c / (dd * far_), t1 = fmin(far_, other), t2 = fmax(far_, other);
    const real eps = 1e-6;
    if (t2 < eps || t1 > 1) return -1;
    return t1 >= eps ? t1 : t2;
}
F V camera(int x, int y, int s, const double* u, const int* ir, V& o) {
    double vx = S.to[0] - S.cam[0], vy = S.to[1] - S.cam[1], vz = S.to[2] - S.cam[2], l = sqrt(vx * vx + vy * vy + vz * vz); vx /= l; vy /= l; vz /= l;
    double sx = double(x) / S.w - .5, sy = .65 - double(y) / S.h; const double sf = 1.5 / S.w;
    if (s) { sx += u[((x + y * 4 + ir[(x + s) & 1023]) & 1023) * 3] * sf; sy += u[((y + x * 4 + ir[(s + y) & 1023]) & 1023) * 3 + 1] * sf; }
    sx *= 1000; sy *= 1000 / S.aspect; const double f = 2546.479100485797; o = {real(S.cam[0]), real(S.cam[1]), real(S.cam[2])};
    return {real(float(vx) * f + sx * float(vz) + S.cam[0] + float(-vx * vy) * sy), real(float(vy) * f + S.cam[1] + float(vz * vz + vx * vx) * sy), real(float(-(vz * vy)) * sy - float(vx) * sx + float(vz) * f + S.cam[2])};
}
__global__ void draw(uint32_t* out, const Ball* B, const Rough* R, const double* u, const int* ir) {
    int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y; if (x >= S.w || y >= S.h) return;
    V sum{0, 0, 0};
    for (int s = 0; s < S.rays; s++) {
        V o, d = camera(x, y, s, u, ir, o); real w = 1;
        for (int depth = 0; depth < 5; depth++) {
            real dd = dot(d, d), best = 0; int k = -1; float ox = o.x, oy = o.y, oz = o.z, oo = ox * ox + oy * oy + oz * oz, dx = d.x, dy = d.y, dz = d.z, inv = 1 / float(dd), bf = 1;
            for (int i = 0; i < S.balls; i++) if (maybe(R[i], ox, oy, oz, oo, dx, dy, dz, inv, bf)) { real t = hit(B[i], o, d, dd); if (t >= 0 && (k < 0 || t < best)) { best = t; bf = t; k = i; } }
            if (k < 0) break;
            const Ball b = B[k]; V p = o + d * best, n = (p - b.p) * (1 / b.r);
            V r = d - n * (2 * dot(n, d)); r = r * (1 / sqrt(dot(r, r))); V c{0, 0, 0};
            for (int j = 0; j < S.lights; j++) {
                V l = V{real(S.light[j][0]), real(S.light[j][1]), real(S.light[j][2])} - p; real ll = dot(l, l); bool dark = false; float px = p.x, py = p.y, pz = p.z, pp = px * px + py * py + pz * pz, lx = l.x, ly = l.y, lz = l.z, li = 1 / float(ll);
                for (int i = 0; i < S.balls && !dark; i++) dark = maybe(R[i], px, py, pz, pp, lx, ly, lz, li, 1) && hit(B[i], p, l, ll) >= 0;
                if (dark) continue;
                l = l * (1 / sqrt(ll)); real di = fmax(dot(n, l), real(0)), sp = b.spow > 0 ? pow(fmax(dot(r, l), real(0)), b.spow) : real(0); c = c + b.c * di + V{sp, sp, sp};
            }
            sum = sum + c * w; if (!(b.refl > 0)) break;
            w *= b.refl; o = p; d = r * real(1000);
        }
    }
    auto q = [](real v) { v /= S.rays; return uint32_t(int((v >= 1 ? real(1) : v) * 255)) & 255; }; out[size_t(y) * S.w + x] = q(sum.x) << 16 | q(sum.y) << 8 | q(sum.z);
}
template <class T> static const T& at(uintptr_t a) { return *reinterpret_cast<const T*>(a); }
typedef void (*Lines)(int, int, int, uint32_t*, int);
static Lines original;
// The first 15 bytes of the old function lie under our jump. Its first question (is the width positive?) is answered here, its third instruction (sub $n, %rsp) is copied, then it goes on in the old code.
static void keep(uintptr_t f) {
    auto* t = static_cast<uint8_t*>(mmap(nullptr, 4096, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0)); if (t == MAP_FAILED) return;
    if (memcmp(reinterpret_cast<void*>(f + 8), "\x48\x81\xec", 3)) return;
    uintptr_t on = f + 15; memcpy(t, reinterpret_cast<void*>(f + 8), 7); t[7] = 0x48; t[8] = 0xb8; memcpy(t + 9, &on, 8); t[17] = 0xff; t[18] = 0xe0;
    if (!mprotect(t, 4096, PROT_READ | PROT_EXEC)) original = reinterpret_cast<Lines>(t);
}
static void lines(int w, int h, int line, uint32_t* fb, int rays) {
    if (w < 1) return;
    // Starting CUDA costs a quarter of a second. A small picture is finished by then: this chip needs 15 times as long for the smallest one tried.
    static const long balls = [] { long n = 0; for (const char* p = at<const char*>(at<uintptr_t>(0x40d380) + 0x48); p; p = *reinterpret_cast<const char* const*>(p + 0x48)) n++; return n; }();
    if (original && double(w) * h * rays * balls < 1e8) return original(w, h, line, fb, rays);
    static std::once_flag once; std::call_once(once, [&] {
        Scene s{}; s.w = w; s.h = h; s.rays = rays; s.aspect = at<double>(0x4060e8); s.lights = at<int>(0x40d1f8); if (s.lights > 16) { fprintf(stderr, "graft: too many lights\n"); exit(1); }
        memcpy(s.cam, &at<double>(0x40d1c0), 24); memcpy(s.to, &at<double>(0x40d1d8), 24); memcpy(s.light, &at<double>(0x40d200), 24 * s.lights);
        std::vector<Ball> b; for (const char* p = at<const char*>(at<uintptr_t>(0x40d380) + 0x48); p; p = *reinterpret_cast<const char* const*>(p + 0x48)) { auto* v = reinterpret_cast<const double*>(p); b.push_back({{real(v[0]), real(v[1]), real(v[2])}, real(v[3]), {real(v[4]), real(v[5]), real(v[6])}, real(v[7]), real(v[8])}); }
        s.balls = int(b.size()); std::vector<Rough> f; for (auto& x : b) f.push_back({float(x.p.x), float(x.p.y), float(x.p.z), float(x.r)});
        size_t n = size_t(w) * h; Ball* B; Rough* R; double* u; int* ir; uint32_t* o;
        CHECK(cudaMalloc(&B, b.size() * sizeof(Ball) + 1)); CHECK(cudaMalloc(&R, f.size() * sizeof(Rough) + 1)); CHECK(cudaMemcpy(R, f.data(), f.size() * sizeof(Rough), cudaMemcpyHostToDevice)); CHECK(cudaMalloc(&u, 24576)); CHECK(cudaMalloc(&ir, 4096)); CHECK(cudaMalloc(&o, n * 4));
        CHECK(cudaMemcpy(B, b.data(), b.size() * sizeof(Ball), cudaMemcpyHostToDevice)); CHECK(cudaMemcpy(u, &at<double>(0x407140), 24576, cudaMemcpyHostToDevice)); CHECK(cudaMemcpy(ir, &at<int>(0x406140), 4096, cudaMemcpyHostToDevice)); CHECK(cudaMemcpyToSymbol(S, &s, sizeof s));
        draw<<<dim3((w + 7) / 8, (h + 7) / 8), dim3(8, 8)>>>(o, B, R, u, ir); CHECK(cudaGetLastError()); CHECK(cudaMemcpy(fb, o, n * 4, cudaMemcpyDeviceToHost));
    });
}
__attribute__((constructor)) static void start() {
    const uint8_t old[12] = {0x85, 0xff, 0x0f, 0x8e, 0x00, 0x07, 0x00, 0x00, 0x48, 0x81, 0xec, 0xb8}; if (graft::is("20e23d8bd1967a3766c36cad9a56300adc1af045")) keep(0x401a60);
    graft::put("20e23d8bd1967a3766c36cad9a56300adc1af045", 0x401a60, old, reinterpret_cast<void*>(lines));
}
