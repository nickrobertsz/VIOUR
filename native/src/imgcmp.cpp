// viour-imgcmp A B: compares two pictures (PPM P3/P6, PNG 8 bit without interlace) and prints one JSON line. Belongs to the independent harness.
#include <dlfcn.h>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>
struct Pic { size_t w = 0, h = 0; std::vector<uint8_t> px; bool clear = false; };   // always RGB; clear: some pixel is not fully opaque
static std::vector<uint8_t> file(const char* n) { FILE* f = fopen(n, "rb"); if (!f) throw std::runtime_error("missing picture"); std::vector<uint8_t> v; uint8_t b[65536]; size_t k; while ((k = fread(b, 1, sizeof b, f))) v.insert(v.end(), b, b + k); fclose(f); return v; }
static Pic ppm(const std::vector<uint8_t>& d) {
    size_t i = 2; auto num = [&] { for (;;) { while (i < d.size() && isspace(d[i])) i++; if (i < d.size() && d[i] == '#') { while (i < d.size() && d[i] != '\n') i++; } else break; } if (i >= d.size() || !isdigit(d[i])) throw std::runtime_error("bad number"); size_t v = 0; while (i < d.size() && isdigit(d[i])) { v = v * 10 + d[i++] - '0'; if (v > 1u << 30) throw std::runtime_error("bad number"); } return v; };
    Pic p; p.w = num(); p.h = num(); if (num() != 255 || !p.w || !p.h || p.w * p.h > (1u << 28)) throw std::runtime_error("unsupported picture"); size_t n = p.w * p.h * 3; if (d[1] == '6') { i++; if (d.size() < i + n) throw std::runtime_error("picture is cut off"); p.px.assign(d.begin() + i, d.begin() + i + n); } else { p.px.resize(n); for (auto& x : p.px) { size_t v = num(); if (v > 255) throw std::runtime_error("bad number"); x = uint8_t(v); } } return p;
}
static Pic png(const std::vector<uint8_t>& d) {
    auto u32 = [&](size_t i) { if (i + 4 > d.size()) throw std::runtime_error("picture is cut off"); return uint32_t(d[i]) << 24 | d[i + 1] << 16 | d[i + 2] << 8 | d[i + 3]; }; Pic p; std::vector<uint8_t> z; int ch = 0; size_t i = 8;
    while (i + 12 <= d.size()) { size_t n = u32(i); if (i + 12 + n > d.size()) throw std::runtime_error("picture is cut off"); std::string t((const char*)&d[i + 4], 4); if (t == "IHDR") { p.w = u32(i + 8); p.h = u32(i + 12); int bit = d[i + 16], col = d[i + 17]; ch = col == 2 ? 3 : col == 6 ? 4 : col == 0 ? 1 : 0; if (bit != 8 || !ch || d[i + 20] || !p.w || !p.h || p.w * p.h > (1u << 28)) throw std::runtime_error("unsupported PNG"); } else if (t == "IDAT") z.insert(z.end(), d.begin() + i + 8, d.begin() + i + 8 + n); else if (t == "IEND") break; i += 12 + n; }
    if (!ch) throw std::runtime_error("no PNG header"); void* l = dlopen("libz.so.1", RTLD_NOW); auto un = l ? (int (*)(uint8_t*, unsigned long*, const uint8_t*, unsigned long))dlsym(l, "uncompress") : nullptr; if (!un) throw std::runtime_error("libz is missing"); size_t row = p.w * ch; std::vector<uint8_t> r((row + 1) * p.h); unsigned long n = r.size(); if (un(r.data(), &n, z.data(), z.size()) || n != r.size()) throw std::runtime_error("PNG data are damaged");
    p.px.resize(p.w * p.h * 3); std::vector<uint8_t> a(row, 0), b(row); for (size_t y = 0; y < p.h; y++) { const uint8_t* s = &r[y * (row + 1)]; int f = *s++; for (size_t x = 0; x < row; x++) { int L = x >= size_t(ch) ? b[x - ch] : 0, U = a[x], C = x >= size_t(ch) ? a[x - ch] : 0, q = 0; if (f == 1) q = L; else if (f == 2) q = U; else if (f == 3) q = (L + U) / 2; else if (f == 4) { int e = L + U - C, pa = abs(e - L), pb = abs(e - U), pc = abs(e - C); q = pa <= pb && pa <= pc ? L : pb <= pc ? U : C; } else if (f) throw std::runtime_error("bad PNG filter"); b[x] = uint8_t(s[x] + q); } for (size_t x = 0; x < p.w; x++) for (int k = 0; k < 3; k++) p.px[(y * p.w + x) * 3 + k] = b[x * ch + (ch == 1 ? 0 : k)]; if (ch == 4) for (size_t x = 0; x < p.w; x++) if (b[x * 4 + 3] != 255) p.clear = true; std::swap(a, b); } return p;
}
static Pic read(const char* n) { auto d = file(n); if (d.size() > 2 && d[0] == 'P' && (d[1] == '3' || d[1] == '6')) return ppm(d); if (d.size() > 8 && !memcmp(d.data(), "\x89PNG", 4)) return png(d); throw std::runtime_error("unknown picture format"); }
int main(int c, char** v) try {
    if (c != 3) return 2; Pic a = read(v[1]), b = read(v[2]); if (a.w != b.w || a.h != b.h) { puts("{\"same_size\": false}"); return 0; } if (a.clear != b.clear) throw std::runtime_error("transparency differs"); double s = 0; int m = 0; size_t any = 0, big = 0, n = a.w * a.h; double sa = 0, sb = 0; for (size_t i = 0; i < n; i++) { int o = 0; for (int k = 0; k < 3; k++) { int d = abs(int(a.px[i * 3 + k]) - int(b.px[i * 3 + k])); s += double(d) * d; o = o > d ? o : d; sa += a.px[i * 3 + k]; sb += b.px[i * 3 + k]; } m = m > o ? m : o; any += o > 0; big += o > 8; }
    double e = s / (n * 3); printf("{\"same_size\": true, \"identical\": %s, \"max_diff\": %d, \"mse\": %.9g, \"psnr\": %.4f, \"different_pixels\": %zu, \"large_differences\": %.8f, \"mean_shift\": %.6f}\n", any ? "false" : "true", m, e, any ? 10 * std::log10(65025 / e) : 999.0, any, double(big) / n, (sb - sa) / (n * 3)); return 0;
} catch (const std::exception& e) { printf("{\"error\": \"%s\"}\n", e.what()); return 1; }
