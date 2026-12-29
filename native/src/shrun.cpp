// viour-shrun SHADER.spv IN OUT OUT_BYTES [numbers for the push constants]: runs one compute shader with two buffers. Used by the tests of shaders.
#include "gpu.hpp"
int main(int c, char** v) try {
    using namespace viour; if (c < 5) return 2; std::string f = v[1]; f = f.substr(0, f.size() - 4); auto k = f.rfind('/'); g_sh.dir = k == std::string::npos ? "." : f.substr(0, k); vk_devices(); int want = getenv("VIOUR_DEVICE") ? atoi(getenv("VIOUR_DEVICE")) : -1; Dev* d = nullptr; for (auto& x : g_dev) if (want < 0 ? !d || (d->type == "cpu") : &x == &g_dev[want]) d = x.get(); if (!d) throw Unsupported("no device"); d->open();
    std::vector<char> in; FILE* h = fopen(v[2], "rb"); char t[4096]; size_t r; while ((r = fread(t, 1, 4096, h))) in.insert(in.end(), t, t + r); fclose(h); size_t n = atoll(v[4]); std::vector<uint32_t> p; for (int i = 5; i < c; i++) p.push_back(strtoul(v[i], nullptr, 0));
    Buf a = d->buf(in.size()), o = d->buf(n); fill(*d, a, in.data(), in.size()); Cmd m(*d, d->main); m.begin(); m.run(d->compute(k == std::string::npos ? f : f.substr(k + 1), 2, {64}), {&a, &o}, groups(n / 4, 64), p.data(), p.size() * 4); m.end(); m.submit(); m.wait(); std::vector<char> q(n); fetch(*d, o, q.data(), n); h = fopen(v[3], "wb"); fwrite(q.data(), 1, n, h); fclose(h); return 0;
} catch (const std::exception& e) { fprintf(stderr, "%s\n", e.what()); return 1; }
