// GPU experiments. Every result carries a checksum that is compared with the CPU's own result: a fast wrong answer is a failure.
#pragma once
#include <cmath>
#include <thread>
#include "json.hpp"
#include "rng.h"
#include "vk.hpp"
#include "workload.h"
#include "classify.h"
namespace viour {
using json = nlohmann::json;
inline uint64_t sum_of(const uint32_t* p, size_t n) { uint64_t h = 1469598103934665603ull; for (size_t i = 0; i < n; i++) h = (h ^ p[i]) * 1099511628211ull; return h; }
inline uint32_t groups(uint64_t n, uint32_t l) { return uint32_t((n + l - 1) / l); }
inline Dev& device(const json& q, const char* key = "device") {
    vk_devices(); if (g_dev.empty()) throw Unsupported("no Vulkan 1.3 device"); Dev* r = nullptr;
    if (q.contains(key) && q[key].is_string()) { for (auto& d : g_dev) if (d->uuid == q[key].get<std::string>()) r = d.get(); if (!r) throw Unsupported("device " + q[key].get<std::string>() + " is not there"); }
    else { size_t i = q.value(key, 0); if (i >= g_dev.size()) throw Unsupported("device " + std::to_string(i) + " is not there"); r = g_dev[i].get(); }
    r->open(); return *r;
}
inline uint32_t local(const Dev& d, const json& q) { return std::min(q.value("local", 64u), d.lim.maxComputeWorkGroupInvocations); }
// Puts data into device memory through a staging buffer.
inline void fill(Dev& d, const Buf& b, const void* p, size_t n) { Buf s = d.buf(n, Mem::Upload); memcpy(s.p, p, n); Cmd c(d, d.main); c.begin(); c.copy(s, b, n); c.end(); c.submit(); c.wait(); d.free(s); }
inline void fetch(Dev& d, const Buf& b, void* p, size_t n) { Buf s = d.buf(n, Mem::Readback); Cmd c(d, d.main); c.begin(); c.barrier(); c.copy(b, s, n); c.to_host(); c.end(); c.submit(); c.wait(); memcpy(p, s.p, n); d.free(s); }
struct IfPush { uint32_t n, cheap, costly, indexed, mem_mask, bound, batch, odd; };
// One set of tasks on one device, kept between requests so that paired runs see the same memory.
struct IfTask {
    std::string key; Dev* d = nullptr; uint32_t n = 0; Workload w; std::vector<uint32_t> table, host_index; uint64_t want = 0; Buf x0, x, it, pred, out, idx, ctl, queue, tab, done, up, down;
    void clear() { if (d) for (Buf* b : {&x0, &x, &it, &pred, &out, &idx, &ctl, &queue, &tab, &done, &up, &down}) d->free(*b); d = nullptr; key.clear(); }
    std::vector<const Buf*> set() const { return {&x, &it, &pred, &out, &idx, &ctl, &queue, &tab}; }
    std::vector<const Buf*> set9() const { auto s = set(); s.push_back(&done); return s; }
};
inline IfTask& if_task(Dev& d, const json& q) {
    static std::map<std::string, IfTask> all; json k; for (auto f : {"n", "p", "cheap", "costly", "cluster", "accuracy", "seed", "mem_kb", "duration", "chain"}) if (q.contains(f)) k[f] = q[f]; std::string key = d.uuid + k.dump(); auto i = all.find(key); if (i != all.end()) return i->second;
    if (all.size() >= 6) { for (auto& [_, t] : all) { t.d->vkDeviceWaitIdle(t.d->d); t.clear(); } all.clear(); }
    IfTask& t = all[key]; t.key = key; t.d = &d; t.n = q.value("n", 1u << 18); uint32_t cheap = q.value("cheap", 16u), costly = q.value("costly", 1024u); uint64_t seed = q.value("seed", 1ull);
    t.w = make_workload(t.n, q.value("p", 0.1), cheap, costly, q.value("cluster", 1), q.value("accuracy", 1.0), seed);
    if (q.value("duration", "") == "tail") { uint64_t s = seed ^ 77; for (size_t i = 0; i < t.n; i++) { double u = unit(s); t.w.iters[i] = std::min<uint32_t>(costly, uint32_t(cheap / std::pow(1 - u, 0.9))); t.w.pred[i] = t.w.iters[i] > 4 * cheap; } }   // a long tail of durations
    uint32_t words = q.value("mem_kb", 0u) * 256; if (words) { uint32_t m = 1; while (m * 2 <= words) m *= 2; words = m; } uint64_t s = seed ^ 99; t.table.resize(std::max(words, 4u)); for (auto& v : t.table) v = uint32_t(mix64(s));
    std::vector<uint32_t> r(t.n); uint32_t mask = words ? words - 1 : 0, L = q.value("chain", 0u), W = L ? t.n / L : 0; auto task = [&](size_t i, uint32_t x) { for (uint32_t k = 0; k < t.w.iters[i]; k++) { x = x * 1664525u + 1013904223u; x ^= x >> 13; if (mask) x ^= t.table[x & mask]; } return x; };
    unsigned nt = std::max(1u, std::thread::hardware_concurrency()); std::vector<std::thread> th; for (unsigned a = 0; a < nt; a++) th.emplace_back([&, a] { if (L) for (size_t c = a; c < W; c += nt) for (uint32_t l = 0; l < L; l++) { size_t i = l * size_t(W) + c; r[i] = task(i, t.w.x[i] ^ (l ? r[i - W] : 0)); } else for (size_t i = a; i < t.n; i += nt) r[i] = task(i, t.w.x[i]); }); for (auto& h : th) h.join(); t.want = sum_of(r.data(), L ? size_t(W) * L : t.n);
    size_t b = size_t(t.n) * 4; for (Buf* p : {&t.x0, &t.x, &t.it, &t.pred, &t.out, &t.idx, &t.queue, &t.done}) *p = d.buf(b); t.ctl = d.buf(64); t.tab = d.buf(t.table.size() * 4); t.up = d.buf(b, Mem::Upload); t.down = d.buf(b, Mem::Readback);
    fill(d, t.x0, t.w.x.data(), b); fill(d, t.it, t.w.iters.data(), b); fill(d, t.pred, t.w.pred.data(), b); fill(d, t.tab, t.table.data(), t.table.size() * 4); return t;
}
// strategy: branch select mask sorted cpu_classify gpu_classify compact persistent wave both ideal chain_level chain_follow
inline json run_if(const json& q) {
    Dev& d = device(q); IfTask& t = if_task(d, q); const std::string s = q.value("strategy", "branch"); const uint32_t L = local(d, q), n = t.n; IfPush p{n, q.value("cheap", 16u), q.value("costly", 1024u), 0, uint32_t(t.table.size() > 4 ? t.table.size() - 1 : 0), q.value("bound", 128u), q.value("batch", 1u), 0};
    const uint32_t lanes = q.value("lanes", std::min(n, 1u << 14)); std::vector<uint32_t> spec{L}; Queue& queue = q.value("queue", "main") == std::string("async") && d.async ? d.async : d.main;
    // preparation that the strategy does not pay for
    if (s == "sorted" || s == "ideal") { std::vector<uint32_t> ix; if (s == "sorted") classify(t.w.pred, ix); else { ix.resize(n); for (uint32_t i = 0; i < n; i++) ix[i] = i; std::stable_sort(ix.begin(), ix.end(), [&](uint32_t a, uint32_t b) { return t.w.iters[a] > t.w.iters[b]; }); } fill(d, t.idx, ix.data(), n * 4ull); }
    Cmd c(d, queue); auto u = t.set(); double cpu = 0, t0 = now_ms(); size_t split = 0;
    if (s == "cpu_classify") { t.host_index.resize(n); split = classify_mt(t.w.pred, t.host_index, q.value("threads", std::max(1u, std::thread::hardware_concurrency() / 2))); memcpy(t.up.p, t.host_index.data(), n * 4ull); cpu = now_ms() - t0; }
    c.begin(); if (s == "wave" || s[0] == 'c') { c.copy(t.x0, t.x, n * 4ull); if (s == "wave") d.vkCmdFillBuffer(c.c, t.done.b, 0, VK_WHOLE_SIZE, 0); c.barrier(); } else { c.copy(t.x0, t.x, n * 4ull); c.barrier(); }
    c.stamp(); auto full = [&](const char* name) { c.run(d.compute(name, 8, spec), u, groups(n, L), &p, sizeof p); }; auto reset = [&] { c.run(d.compute("reset", 8, spec), u, 1, &p, sizeof p); c.barrier(); };
    if (s == "branch") full("if_branch"); else if (s == "select") full("if_select"); else if (s == "mask") full("if_mask");
    else if (s == "sorted" || s == "ideal") { p.indexed = 1; full("if_branch"); }
    else if (s == "cpu_classify") { c.copy(t.up, t.idx, n * 4ull); c.barrier(); p.indexed = 1; full("if_branch"); }
    else if (s == "gpu_classify") { reset(); full("if_classify"); c.barrier(); p.indexed = 1; full("if_branch"); }
    else if (s == "compact") { reset(); full("if_compact"); c.barrier(); c.run_indirect(d.compute("if_rest", 8, spec), u, t.ctl, 0, &p, sizeof p); }
    else if (s == "persistent") { reset(); c.run(d.compute("if_persistent", 8, spec), u, groups(lanes, L), &p, sizeof p); }
    else if (s == "both") { reset(); full("if_classify"); c.barrier(); p.indexed = 1; c.run(d.compute("if_persistent", 8, spec), u, groups(lanes, L), &p, sizeof p); }
    else if (s == "wave") {
        // pass 0 takes the tasks in their old order: INDEX = 0..n-1 is written by the classification with nothing predicted, reversed, which is only another order
        reset(); auto u9 = t.set9(); auto& W = d.compute("if_wave", 9, spec); std::vector<uint32_t>& ix = t.host_index; ix.resize(n); for (uint32_t i = 0; i < n; i++) ix[i] = i; memcpy(t.up.p, ix.data(), n * 4ull); c.copy(t.up, t.idx, n * 4ull); d.vkCmdFillBuffer(c.c, t.ctl.b, 12, 4, n); d.vkCmdFillBuffer(c.c, t.ctl.b, 0, 4, groups(n, L)); c.barrier();
        uint32_t passes = (p.costly + p.bound - 1) / p.bound; for (uint32_t k = 0; k < passes; k++) { p.odd = k & 1; c.run_indirect(W, u9, t.ctl, k & 1 ? 32 : 0, &p, sizeof p); c.barrier(); d.vkCmdFillBuffer(c.c, t.ctl.b, k & 1 ? 32 : 0, 4, 0); d.vkCmdFillBuffer(c.c, t.ctl.b, k & 1 ? 44 : 12, 4, 0); c.barrier(); }
    }
    else if (s == "chain_level" || s == "chain_follow") { uint32_t len = q.value("chain", 64u), wide = n / len; p.n = wide; p.bound = len; if (s == "chain_level") for (uint32_t l = 0; l < len; l++) { p.odd = l; c.run(d.compute("chain_level", 8, spec), u, groups(wide, L), &p, sizeof p); c.barrier(); } else { reset(); c.run(d.compute("chain_follow", 8, spec), u, groups(std::min(lanes, wide), L), &p, sizeof p); } }
    else throw std::runtime_error("unknown strategy " + s);
    c.barrier(); c.stamp(); const bool chain = s[0] == 'c' && s[1] == 'h'; const size_t m = chain ? size_t(p.n) * p.bound : n; c.copy(chain ? t.idx : t.out, t.down, m * 4); c.to_host(); c.end(); double t1 = now_ms(); c.submit(); c.wait(); auto st = c.stamps(); double gpu = c.ms(st[0], st[1]);
    (void)split; uint64_t got = sum_of(t.down.as<uint32_t>(), m); d.recycle(); return {{"ms", gpu + cpu}, {"gpu_ms", gpu}, {"cpu_ms", cpu}, {"wall_ms", now_ms() - t1}, {"correct", got == t.want}};
}
// arithmetic, memory and transfer rates
inline json run_rate(const json& q) {
    Dev& d = device(q); std::string k = q.value("kind", "f32"); uint32_t n = q.value("n", 1u << 20), it = q.value("iters", 256u), L = local(d, q);
    if (k == "upload" || k == "download" || k == "devcopy") {
        VkDeviceSize b = q.value("bytes", 64ull << 20); Queue& Q = q.value("queue", "main") == std::string("xfer") && d.xfer ? d.xfer : d.main; Buf a = d.buf(b, k == "upload" ? Mem::Upload : Mem::Device), z = d.buf(b, k == "download" ? Mem::Readback : Mem::Device); if (a.p) memset(a.p, 7, b); else { Cmd f(d, d.main); f.begin(); d.vkCmdFillBuffer(f.c, a.b, 0, VK_WHOLE_SIZE, 0x07070707u); f.barrier(); f.end(); f.submit(); f.wait(); } int reps = q.value("reps", 4); double best = 1e18, sum = 0; Cmd c(d, Q); for (int r = 0; r <= reps; r++) { c.begin(); c.copy(a, z, b); c.end(); double t = now_ms(); c.submit(); c.wait(); t = now_ms() - t; if (r) { best = std::min(best, t); sum += t; } } bool good = true; { Buf w; const Buf* src = &z; if (k != "download") { w = d.buf(b, Mem::Readback); Cmd f(d, d.main); f.begin(); f.copy(z, w, b); f.to_host(); f.end(); f.submit(); f.wait(); src = &w; } const uint8_t* v = (const uint8_t*)src->p; for (size_t i = 0; i < b; i += i + 4096 < b ? 61 : 1) good = good && v[i] == 7; if (w.b) d.free(w); } d.free(a); d.free(z); return {{"ms", sum / reps}, {"best_ms", best}, {"gb_s", b / 1e6 / (sum / reps)}, {"correct", good}};
    }
    if (k == "f16" && !d.f16) throw Unsupported(d.name + ": no 16-bit floating point in shaders");
    std::vector<uint32_t> data; Buf in = d.buf(n * 16ull), out = d.buf(n * 4ull); struct { uint32_t n, iters, mask, stride; } p{n, it, n - 1, q.value("stride", 1u)}; { std::vector<uint32_t> v(n * 4ull); uint64_t s = 5; for (auto& x : v) x = uint32_t(mix64(s)); fill(d, in, v.data(), v.size() * 4); data = std::move(v); }
    auto& pi = d.compute("rate_" + k, 2, {L}); Cmd c(d, d.main); c.begin(); c.run(pi, {&in, &out}, groups(n, L), &p, sizeof p); c.barrier(); c.stamp(); c.run(pi, {&in, &out}, groups(n, L), &p, sizeof p); c.barrier(); c.stamp(); c.end(); c.submit(); c.wait(); auto s = c.stamps(); double ms = c.ms(s[0], s[1]); std::vector<uint32_t> r(n); fetch(d, out, r.data(), n * 4ull); d.free(in); d.free(out); d.recycle();
    // integer and memory kernels are computed again on the processor for a sample of the items; floating point may differ between chips, so there only a result that is all the same or not finite counts as wrong
    bool good = true; std::string how = "compared with the processor"; const size_t step = std::max<size_t>(1, n / 4096);
    if (k == "i32") for (size_t i = 0; i < n; i += step) good = good && r[i] == task_work(data[i * 4], it);
    else if (k == "seq" || k == "rand") for (size_t i = 0; i < n; i += step) { uint32_t v[4]; for (auto& x : v) x = k == "rand" ? uint32_t(i) : 0u; for (uint32_t j = 0; j < it; j++) { const uint32_t at = (k == "rand" ? v[0] * 1664525u + v[1] + j * 1013904223u : uint32_t(i) * it + j * p.stride) & p.mask; for (int c4 = 0; c4 < 4; c4++) v[c4] ^= data[at * 4ull + c4] + (k == "seq" ? j : 0u); } good = good && r[i] == (v[0] ^ v[1] ^ v[2] ^ v[3]); }
    else { how = "plausible"; size_t same = 0; for (size_t i = 1; i < n; i++) same += r[i] == r[0]; good = n < 2 || same < n - 1; }
    uint64_t h = sum_of(r.data(), n); double ops = double(n) * it * (k == "f32" || k == "f16" ? 8 : k == "i32" ? 3 : 0), bytes = k == "seq" || k == "rand" ? double(n) * it * 16 : 0; return {{"ms", ms}, {"gops", ops / ms / 1e6}, {"gb_s", bytes / ms / 1e6}, {"checksum", h}, {"correct", good}, {"checked", how}};
}
// The speed of a device right now: a small fixed job. Drivers lower the clock of a chip that rests between two samples and raise it again some time later;
// samples taken at different clocks cannot be compared.
struct Probe {
    Dev& d; Buf in, out; uint32_t n = 1u << 16, it = 64; Cmd c; double last = 0;
    explicit Probe(Dev& dev) : d(dev), in(dev.buf((1u << 16) * 16ull)), out(dev.buf((1u << 16) * 4ull)), c(dev, dev.main) { if (d.type != "discrete") n = 1u << 14; std::vector<uint32_t> v(n * 4ull, 7u); fill(d, in, v.data(), v.size() * 4); while (once() < 0.4 && it < 1u << 15) it *= 2; }
    double once() { struct { uint32_t n, iters, mask, stride; } p{n, it, n - 1, 1u}; uint32_t L = std::min(64u, d.lim.maxComputeWorkGroupInvocations); auto& pi = d.compute("rate_i32", 2, {L}); c.begin(); c.stamp(); c.run(pi, {&in, &out}, groups(n, L), &p, sizeof p); c.barrier(); c.stamp(); c.end(); c.submit(); c.wait(); auto s = c.stamps(); return c.ms(s[0], s[1]); }
    double speed() { double a = once(), b = once(); last = now_ms(); return 3.0 * n * it / std::min(a, b) / 1e6; }
    // works until the speed stands still; longer when the device has rested
    double steady() { double t = now_ms(), least = t - last > 250 ? 120 : 8, a = speed(), top = a; for (int same = 0; now_ms() - t < 600;) { double b = speed(); same = std::abs(b / a - 1) < 0.02 ? same + 1 : 0; a = b; top = std::max(top, b); if (same >= 3 && now_ms() - t > least) break; } return a; }
};
inline Probe& probe(Dev& d) { static std::map<std::string, std::unique_ptr<Probe>> m; auto& p = m[d.uuid]; if (!p) p = std::make_unique<Probe>(d); return *p; }
}  // namespace viour
