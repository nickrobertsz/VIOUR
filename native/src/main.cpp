// viour-bench: one JSON request per line on stdin, one JSON answer per line on stdout. It decides nothing: the plan, the order and the statistics belong to the caller.
#include <cstdio>
#include <iostream>
#include "cpu.hpp"
#include "cuda.hpp"
using namespace viour;
static json info() {
    json o{{"version", VIOUR_VERSION}, {"threads", std::thread::hardware_concurrency()}, {"simd", simd_levels()}, {"devices", json::array()}}; try { vk_devices(); } catch (const Unsupported& e) { o["vulkan"] = e.what(); return o; }
    for (size_t i = 0; i < g_dev.size(); i++) { Dev& d = *g_dev[i]; json x{{"index", i}, {"name", d.name}, {"uuid", d.uuid}, {"type", d.type}, {"driver", d.driver}, {"vendor", d.vendor}, {"device", d.device}, {"api", std::to_string(VK_API_VERSION_MAJOR(d.api)) + "." + std::to_string(VK_API_VERSION_MINOR(d.api)) + "." + std::to_string(VK_API_VERSION_PATCH(d.api))}, {"subgroup", {d.sg_min, d.sg, d.sg_max}}, {"max_local", d.lim.maxComputeWorkGroupInvocations}, {"max_groups", d.lim.maxComputeWorkGroupCount[0]}, {"timestamp_ns", d.ts_ns}};
        try { d.open(); auto [b, u] = d.budget_used(); uint64_t h = d.mem.memoryHeaps[d.local_heap()].size; bool rebar = false; for (uint32_t t = 0; t < d.mem.memoryTypeCount; t++) rebar = rebar || (!d.uma && (d.mem.memoryTypes[t].propertyFlags & 3) == 3 && d.mem.memoryHeaps[d.mem.memoryTypes[t].heapIndex].size > (1ull << 30)); x.update({{"usable", true}, {"memory_mb", h >> 20}, {"budget_mb", b >> 20}, {"used_mb", u >> 20}, {"shared_memory", d.uma}, {"rebar", rebar}, {"async_compute", bool(d.async)}, {"copy_queue", bool(d.xfer)}, {"timestamps", d.main.bits}, {"calibrated_clocks", d.calib}, {"host_import", d.hostmem}, {"f16", d.f16}, {"int64", d.i64}, {"ray_query", d.ray}, {"cooperative_matrix", d.coop}, {"memory_budget", d.budget}}); } catch (const std::exception& e) { x["usable"] = false; x["why"] = e.what(); } o["devices"].push_back(x); }
    try { o["cuda"] = cuda().dev; } catch (const Unsupported& e) { o["cuda_missing"] = e.what(); } return o;
}
int main(int, char** v) {
    std::string self = v[0]; char b[4096]; ssize_t n = readlink("/proc/self/exe", b, sizeof b); if (n > 0) self.assign(b, n); g_sh.dir = getenv("VIOUR_SHADERS") ? getenv("VIOUR_SHADERS") : self.substr(0, self.rfind('/')) + "/shaders"; std::ios::sync_with_stdio(false); std::string l;
    const std::map<std::string, json (*)(const json&)> ops{{"cpu", run_cpu}, {"model", run_model}, {"storage", run_storage}, {"decompress", run_decompress}, {"if", run_if}, {"rate", run_rate}, {"concurrency", run_concurrency}, {"dual", run_dual}, {"timing", run_timing}, {"rays", run_rays}, {"tensor", run_coop}, {"vram", run_vram}, {"cuda", run_cuda}, {"scene", run_scene}};
    while (std::getline(std::cin, l)) { if (l.empty()) continue; json o; try { json q = json::parse(l); std::string op = q.at("op"); if (op == "quit") break; if (op == "info") o = info(); else { auto f = ops.find(op); if (f == ops.end()) throw std::runtime_error("unknown op " + op); std::vector<Dev*> ds; json clock = json::object(); if (q.value("steady", false)) if (q.contains("device")) ds.push_back(&device(q));   // the helper of a pair is not held to a steady clock: how it reacts to its load belongs to the result
        for (Dev* d : ds) clock[d->uuid] = {probe(*d).steady()};
        double t = now_ms(); o = f->second(q); o["took_ms"] = now_ms() - t; for (Dev* d : ds) clock[d->uuid].push_back(probe(*d).speed()); if (!ds.empty()) o["clock"] = clock; } o["ok"] = true; } catch (const Unsupported& e) { o = {{"ok", false}, {"unsupported", e.what()}}; } catch (const std::exception& e) { o = {{"ok", false}, {"error", e.what()}}; } std::cout << o.dump() << std::endl; }
    std::cout.flush(); _exit(0);
}
