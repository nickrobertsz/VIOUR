// Short measurements of the running system for baseline.py. Opens files only for reading; changes no setting.
//   probe wake ROUNDS PERIOD_US       lateness of a sleeping thread, and of two threads that wake each other
//   probe load THREADS SECONDS        arithmetic on every thread: the background for "wake" and the work for the energy measurement
//   probe read FILE COUNT BLOCK DEPTH random reads past the page cache, DEPTH threads
//   probe touch MB ROUNDS             random writes to memory, one word in each page (run it in a cgroup with less memory than MB)
#include "wake.h"
#include "rng.h"
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <random>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
using namespace viour; using C = std::chrono::steady_clock;
static double since(C::time_point t) { return std::chrono::duration<double>(C::now()-t).count(); }
static void show(const char* n, const std::vector<double>& v, bool last = false) { std::printf("\"%s\": {\"n\": %zu, \"p50\": %.2f, \"p99\": %.2f, \"p999\": %.2f, \"max\": %.2f}%s", n, v.size(), quantile(v, .5), quantile(v, .99), quantile(v, .999), quantile(v, 1), last ? "" : ", "); }
int main(int c, char** a) {
    std::string m = c > 1 ? a[1] : ""; auto num = [&](int i) { return i < c ? std::strtoull(a[i], nullptr, 10) : 0; };
    if (m == "wake" && c == 4) { auto s = sleeper(unsigned(num(2)), unsigned(num(3))); auto p = ping(unsigned(num(2))); std::printf("{"); show("sleep_us", s.us); show("ping_us", p.us, true); std::puts("}"); return 0; }
    if (m == "load" && c == 4) { std::atomic<uint64_t> all{0}; std::vector<std::thread> t; auto t0 = C::now(); double s = double(num(3)); for (unsigned i = 0; i < num(2); i++) t.emplace_back([&, i] { uint64_t x = i+1, n = 0; while (since(t0) < s) { for (int k = 0; k < 100000; k++) x = mix64(x); n += 100000; } all += n+(x == 0); }); for (auto& x : t) x.join(); std::printf("{\"steps\": %llu, \"seconds\": %.4f}\n", (unsigned long long)all.load(), since(t0)); return 0; }
    // O_DIRECT, because otherwise this measures how fast RAM pretends to be an SSD.
    if (m == "read" && c == 6) {
        size_t n = num(3), b = num(4), d = num(5); int f = open(a[2], O_RDONLY|O_DIRECT|O_CLOEXEC); struct stat st; if (f < 0 || fstat(f, &st) || !n || !d || b < 4096 || b%4096 || size_t(st.st_size) < b*2) { std::perror("read"); return 2; }
        std::vector<std::vector<double>> v(d); std::vector<std::thread> t; std::atomic<bool> bad{false}; auto t0 = C::now();
        for (size_t i = 0; i < d; i++) t.emplace_back([&, i] { void* p = std::aligned_alloc(4096, b); uint64_t s = i*1000003+std::random_device{}(); for (size_t k = 0; p && k < n/d; k++) { auto q = C::now(); off_t at = off_t(mix64(s)%(size_t(st.st_size)/b)*b); if (pread(f, p, b, at) != ssize_t(b)) { bad = true; break; } v[i].push_back(since(q)*1e6); } if (!p) bad = true; std::free(p); });
        for (auto& x : t) x.join(); double s = since(t0); if (bad) { std::fprintf(stderr, "a read failed\n"); return 2; } std::vector<double> all; for (auto& x : v) all.insert(all.end(), x.begin(), x.end()); std::printf("{\"mb_s\": %.1f, ", double(all.size()*b)/1e6/s); show("read_us", all, true); std::puts("}"); return 0; }
    // Memory that is not there, politely requested. If you want to see what happens without a limit, ask Blender. We lost a terminal to that bastard.
    if (m == "touch" && c == 4) { size_t n = num(2) << 18, pages = n/1024; std::vector<uint32_t> v(n); for (size_t i = 0; i < n; i++) v[i] = uint32_t(i*2654435761u >> 8); uint64_t s = 1; std::vector<double> us; auto t0 = C::now(); for (size_t i = 0; i < pages*num(3); i++) { auto q = C::now(); v[mix64(s)%pages*1024]++; us.push_back(since(q)*1e6); } std::printf("{\"seconds\": %.3f, ", since(t0)); show("access_us", us, true); std::puts("}"); return 0; }
    std::fprintf(stderr, "wake ROUNDS PERIOD_US | load THREADS SECONDS | read FILE COUNT BLOCK DEPTH | touch MB ROUNDS\n"); return 2;
}
