// Small Vulkan layer: the driver is loaded at run time, devices are chosen by what they can do, never by name or vendor.
#pragma once
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <time.h>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
#define VK_GLOBAL(X) X(vkCreateInstance) X(vkEnumerateInstanceExtensionProperties) X(vkEnumerateInstanceVersion)
#define VK_INST(X) X(vkEnumeratePhysicalDevices) X(vkGetPhysicalDeviceProperties2) X(vkGetPhysicalDeviceFeatures2) X(vkGetPhysicalDeviceQueueFamilyProperties) X(vkGetPhysicalDeviceMemoryProperties2) X(vkEnumerateDeviceExtensionProperties) X(vkCreateDevice) X(vkGetDeviceProcAddr) X(vkDestroyInstance) X(vkGetPhysicalDeviceFormatProperties)
#define VK_INST_OPT(X) X(vkGetPhysicalDeviceCalibrateableTimeDomainsEXT) X(vkGetPhysicalDeviceCooperativeMatrixPropertiesKHR)
#define VK_DEV(X) X(vkGetDeviceQueue) X(vkCreateBuffer) X(vkDestroyBuffer) X(vkGetBufferMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindBufferMemory) X(vkMapMemory) X(vkCreateShaderModule) X(vkDestroyShaderModule) X(vkCreateDescriptorSetLayout) X(vkCreatePipelineLayout) X(vkCreateComputePipelines) X(vkCreateGraphicsPipelines) X(vkDestroyPipeline) X(vkDestroyPipelineLayout) X(vkDestroyDescriptorSetLayout) X(vkCreateDescriptorPool) X(vkDestroyDescriptorPool) X(vkAllocateDescriptorSets) X(vkUpdateDescriptorSets) X(vkCreateCommandPool) X(vkDestroyCommandPool) X(vkAllocateCommandBuffers) X(vkBeginCommandBuffer) X(vkEndCommandBuffer) X(vkResetCommandBuffer) X(vkCmdBindPipeline) X(vkCmdBindDescriptorSets) X(vkCmdPushConstants) X(vkCmdDispatch) X(vkCmdDispatchIndirect) X(vkCmdPipelineBarrier) X(vkCmdCopyBuffer) X(vkCmdFillBuffer) X(vkCmdCopyImageToBuffer) X(vkCmdCopyBufferToImage) X(vkCmdWriteTimestamp) X(vkCmdResetQueryPool) X(vkCreateQueryPool) X(vkGetQueryPoolResults) X(vkDestroyQueryPool) X(vkQueueSubmit) X(vkQueueWaitIdle) X(vkDeviceWaitIdle) X(vkCreateFence) X(vkDestroyFence) X(vkWaitForFences) X(vkResetFences) X(vkGetFenceStatus) X(vkCreateSemaphore) X(vkDestroySemaphore) X(vkCreateImage) X(vkDestroyImage) X(vkGetImageMemoryRequirements) X(vkBindImageMemory) X(vkCreateImageView) X(vkDestroyImageView) X(vkCreateSampler) X(vkCmdBeginRendering) X(vkCmdEndRendering) X(vkCmdSetViewport) X(vkCmdSetScissor) X(vkCmdDraw) X(vkGetBufferDeviceAddress) X(vkDestroyDevice)
#define VK_DEV_OPT(X) X(vkGetCalibratedTimestampsEXT) X(vkGetMemoryHostPointerPropertiesEXT) X(vkCreateAccelerationStructureKHR) X(vkDestroyAccelerationStructureKHR) X(vkGetAccelerationStructureBuildSizesKHR) X(vkCmdBuildAccelerationStructuresKHR) X(vkGetAccelerationStructureDeviceAddressKHR)
namespace viour {
inline double now_ms() { timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
struct Unsupported : std::runtime_error { using std::runtime_error::runtime_error; };
#define X(f) inline PFN_##f f = nullptr;
VK_GLOBAL(X) VK_INST(X) VK_INST_OPT(X)
#undef X
inline void ok(VkResult r, const char* what) { if (r < 0) throw std::runtime_error(std::string(what) + ": VkResult " + std::to_string(int(r))); }
inline VkInstance g_inst = VK_NULL_HANDLE;
inline void vk_start() {
    if (g_inst) return;
    void* l = nullptr; for (const char* n : {"libvulkan.so.1", "libvulkan.so"}) if ((l = dlopen(n, RTLD_NOW | RTLD_LOCAL))) break;
    if (!l) throw Unsupported("no Vulkan loader (libvulkan.so.1)");
    auto gipa = (PFN_vkGetInstanceProcAddr)dlsym(l, "vkGetInstanceProcAddr");
#define X(f) f = (PFN_##f)gipa(nullptr, #f);
    VK_GLOBAL(X)
#undef X
    uint32_t v = VK_API_VERSION_1_0; if (vkEnumerateInstanceVersion) vkEnumerateInstanceVersion(&v);
    if (v < VK_API_VERSION_1_3) throw Unsupported("Vulkan 1.3 is needed");
    VkApplicationInfo ai{VK_STRUCTURE_TYPE_APPLICATION_INFO}; ai.pApplicationName = "viour-bench"; ai.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO}; ci.pApplicationInfo = &ai;
    ok(vkCreateInstance(&ci, nullptr, &g_inst), "vkCreateInstance");
#define X(f) f = (PFN_##f)gipa(g_inst, #f);
    VK_INST(X) VK_INST_OPT(X)
#undef X
}
struct Buf { VkBuffer b{}; VkDeviceMemory m{}; VkDeviceSize size{}; void* p{}; VkDeviceAddress addr{}; bool coherent = true; template <class T> T* as() { return (T*)p; } };
struct Img { VkImage i{}; VkDeviceMemory m{}; VkImageView v{}; VkFormat f{}; uint32_t w{}, h{}; };
enum class Mem { Device, Upload, Readback };   // Readback: cached by the CPU when the device offers that
struct Pipe { VkPipeline p{}; VkPipelineLayout l{}; VkDescriptorSetLayout dl{}; VkPipelineBindPoint bp = VK_PIPELINE_BIND_POINT_COMPUTE; uint32_t nb{}; bool rt = false; };
struct Shaders { std::string dir; std::vector<uint32_t> load(const std::string& n) const { std::string f = dir + "/" + n + ".spv"; FILE* h = fopen(f.c_str(), "rb"); if (!h) throw std::runtime_error("shader " + f + " is missing"); std::vector<uint32_t> v; uint32_t t[1024]; size_t k; while ((k = fread(t, 4, 1024, h))) v.insert(v.end(), t, t + k); fclose(h); return v; } };
inline Shaders g_sh;
struct Queue { VkQueue q{}; uint32_t fam = ~0u; uint32_t bits = 0; std::unique_ptr<std::mutex> mu = std::make_unique<std::mutex>(); explicit operator bool() const { return q; } };
struct Dev {
    VkPhysicalDevice ph{}; VkDevice d{}; std::string name, uuid, driver, type; uint32_t vendor{}, device{}, api{}; double ts_ns = 1; VkPhysicalDeviceLimits lim{};
    std::set<std::string> ext; std::vector<VkQueueFamilyProperties> fams; VkPhysicalDeviceMemoryProperties mem{};
    uint32_t sg{}, sg_min{}, sg_max{}; VkSubgroupFeatureFlags sg_ops{}; bool f16 = false, i64 = false, ray = false, coop = false, budget = false, calib = false, hostmem = false, uma = false; VkDeviceSize host_align = 4096;
    Queue main, async, xfer; VkDescriptorPool dp{}; std::map<std::string, Pipe> pipes;
#define X(f) PFN_##f f = nullptr;
    VK_DEV(X) VK_DEV_OPT(X)
#undef X
    bool has(const char* e) const { return ext.count(e); }
    void open() {
        if (d) return;
        VkPhysicalDeviceVulkan11Features f11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES}; VkPhysicalDeviceVulkan12Features f12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES}; VkPhysicalDeviceVulkan13Features f13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
        VkPhysicalDeviceRayQueryFeaturesKHR rq{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_RAY_QUERY_FEATURES_KHR}; VkPhysicalDeviceAccelerationStructureFeaturesKHR as{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ACCELERATION_STRUCTURE_FEATURES_KHR}; VkPhysicalDeviceCooperativeMatrixFeaturesKHR cm{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_COOPERATIVE_MATRIX_FEATURES_KHR};
        VkPhysicalDeviceFeatures2 f{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2}; f.pNext = &f11; f11.pNext = &f12; f12.pNext = &f13; void** t = &f13.pNext;
        ray = has("VK_KHR_ray_query") && has("VK_KHR_acceleration_structure") && has("VK_KHR_deferred_host_operations"); coop = has("VK_KHR_cooperative_matrix");
        if (ray) { *t = &rq; t = &rq.pNext; *t = &as; t = &as.pNext; } if (coop) { *t = &cm; t = &cm.pNext; }
        vkGetPhysicalDeviceFeatures2(ph, &f); ray = ray && rq.rayQuery && as.accelerationStructure; coop = coop && cm.cooperativeMatrix; f16 = f12.shaderFloat16; i64 = f.features.shaderInt64;
        if (!f13.dynamicRendering || !f12.bufferDeviceAddress || !f12.scalarBlockLayout) throw Unsupported(name + ": dynamic rendering, buffer addresses and scalar layout are needed");
        f.features.robustBufferAccess = VK_FALSE; as.accelerationStructureCaptureReplay = as.accelerationStructureIndirectBuild = as.accelerationStructureHostCommands = VK_FALSE; f12.bufferDeviceAddressCaptureReplay = f12.bufferDeviceAddressMultiDevice = VK_FALSE;
        std::vector<const char*> en; budget = has("VK_EXT_memory_budget"); calib = has("VK_EXT_calibrated_timestamps"); hostmem = has("VK_EXT_external_memory_host");
        if (budget) en.push_back("VK_EXT_memory_budget"); if (calib) en.push_back("VK_EXT_calibrated_timestamps"); if (hostmem) en.push_back("VK_EXT_external_memory_host"); if (coop) en.push_back("VK_KHR_cooperative_matrix");
        if (ray) for (auto e : {"VK_KHR_ray_query", "VK_KHR_acceleration_structure", "VK_KHR_deferred_host_operations"}) en.push_back(e);
        // main: graphics and compute; async: compute without graphics; xfer: only copies
        int fm = -1, fa = -1, fx = -1; for (int i = 0; i < (int)fams.size(); i++) { auto q = fams[i].queueFlags; if ((q & VK_QUEUE_GRAPHICS_BIT) && (q & VK_QUEUE_COMPUTE_BIT)) { if (fm < 0) fm = i; } else if (q & VK_QUEUE_COMPUTE_BIT) { if (fa < 0) fa = i; } else if ((q & VK_QUEUE_TRANSFER_BIT) && !(q & ~VkQueueFlags(VK_QUEUE_TRANSFER_BIT | VK_QUEUE_SPARSE_BINDING_BIT | VK_QUEUE_PROTECTED_BIT))) { if (fx < 0) fx = i; } }
        if (fm < 0) throw Unsupported(name + ": no queue for graphics and compute");
        float pr[2] = {1, 1}; std::vector<VkDeviceQueueCreateInfo> qi; for (int x : {fm, fa, fx}) if (x >= 0) { VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO}; q.queueFamilyIndex = x; q.queueCount = 1; q.pQueuePriorities = pr; qi.push_back(q); }
        VkDeviceCreateInfo ci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO}; ci.pNext = &f; ci.queueCreateInfoCount = qi.size(); ci.pQueueCreateInfos = qi.data(); ci.enabledExtensionCount = en.size(); ci.ppEnabledExtensionNames = en.data();
        ok(vkCreateDevice(ph, &ci, nullptr, &d), "vkCreateDevice");
#define X(f) f = (PFN_##f)vkGetDeviceProcAddr(d, #f);
        VK_DEV(X) VK_DEV_OPT(X)
#undef X
        auto get = [&](Queue& q, int fi) { if (fi < 0) return; q.fam = fi; q.bits = fams[fi].timestampValidBits; vkGetDeviceQueue(d, fi, 0, &q.q); }; get(main, fm); get(async, fa); get(xfer, fx);
        if (hostmem) { VkPhysicalDeviceExternalMemoryHostPropertiesEXT h{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_MEMORY_HOST_PROPERTIES_EXT}; VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2}; p.pNext = &h; vkGetPhysicalDeviceProperties2(ph, &p); host_align = h.minImportedHostPointerAlignment; }
    }
    int memtype(uint32_t bits, VkMemoryPropertyFlags want, VkMemoryPropertyFlags avoid = 0) const { for (uint32_t i = 0; i < mem.memoryTypeCount; i++) if ((bits >> i & 1) && (mem.memoryTypes[i].propertyFlags & want) == want && !(mem.memoryTypes[i].propertyFlags & avoid)) return i; return -1; }
    static constexpr VkBufferUsageFlags kUse = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT | VK_BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT;
    Buf buf(VkDeviceSize n, Mem k = Mem::Device, VkBufferUsageFlags extra = 0) {
        Buf r; r.size = std::max<VkDeviceSize>(n, 16); std::vector<uint32_t> fm; for (auto q : {&main, &async, &xfer}) if (*q) fm.push_back(q->fam);
        VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; c.size = r.size; c.usage = kUse | extra; if (fm.size() > 1) { c.sharingMode = VK_SHARING_MODE_CONCURRENT; c.queueFamilyIndexCount = fm.size(); c.pQueueFamilyIndices = fm.data(); }
        ok(vkCreateBuffer(d, &c, nullptr, &r.b), "vkCreateBuffer"); VkMemoryRequirements q; vkGetBufferMemoryRequirements(d, r.b, &q); const auto V = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT, C = VK_MEMORY_PROPERTY_HOST_COHERENT_BIT, L = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT, H = VK_MEMORY_PROPERTY_HOST_CACHED_BIT; int t;
        if (k == Mem::Device) { t = memtype(q.memoryTypeBits, L, uma ? 0 : V); if (t < 0) t = memtype(q.memoryTypeBits, L); if (t < 0) t = memtype(q.memoryTypeBits, 0); }
        else if (k == Mem::Upload) { t = memtype(q.memoryTypeBits, V | C, uma ? 0 : L); if (t < 0) t = memtype(q.memoryTypeBits, V | C); }
        else { t = memtype(q.memoryTypeBits, V | C | H); if (t < 0) t = memtype(q.memoryTypeBits, V | C); }
        VkMemoryAllocateFlagsInfo fl{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO}; fl.flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT; VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; a.pNext = &fl; a.allocationSize = q.size; a.memoryTypeIndex = t;
        VkResult rc = vkAllocateMemory(d, &a, nullptr, &r.m); if (rc < 0) { vkDestroyBuffer(d, r.b, nullptr); throw Unsupported("out of memory for a buffer of " + std::to_string(n >> 20) + " MB"); }
        ok(vkBindBufferMemory(d, r.b, r.m, 0), "bind"); if (k != Mem::Device) ok(vkMapMemory(d, r.m, 0, VK_WHOLE_SIZE, 0, &r.p), "map"); address(r); return r;
    }
    void address(Buf& r) { VkBufferDeviceAddressInfo i{VK_STRUCTURE_TYPE_BUFFER_DEVICE_ADDRESS_INFO}; i.buffer = r.b; r.addr = vkGetBufferDeviceAddress(d, &i); }
    // the same ordinary memory on several devices, without copies
    Buf import_host(void* p, VkDeviceSize n) {
        if (!hostmem) throw Unsupported(name + ": no host memory import"); Buf r; r.size = n; r.p = p; const auto T = VK_EXTERNAL_MEMORY_HANDLE_TYPE_HOST_ALLOCATION_BIT_EXT;
        VkExternalMemoryBufferCreateInfo e{VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO}; e.handleTypes = T; VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; c.pNext = &e; c.size = n; c.usage = kUse; ok(vkCreateBuffer(d, &c, nullptr, &r.b), "vkCreateBuffer");
        VkMemoryRequirements q; vkGetBufferMemoryRequirements(d, r.b, &q); VkMemoryHostPointerPropertiesEXT hp{VK_STRUCTURE_TYPE_MEMORY_HOST_POINTER_PROPERTIES_EXT}; ok(vkGetMemoryHostPointerPropertiesEXT(d, T, p, &hp), "host pointer");
        int t = memtype(q.memoryTypeBits & hp.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT); if (t < 0) t = memtype(q.memoryTypeBits & hp.memoryTypeBits, 0); if (t < 0) { vkDestroyBuffer(d, r.b, nullptr); throw Unsupported(name + ": host memory import refused"); }
        VkMemoryAllocateFlagsInfo fl{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_FLAGS_INFO}; fl.flags = VK_MEMORY_ALLOCATE_DEVICE_ADDRESS_BIT; VkImportMemoryHostPointerInfoEXT im{VK_STRUCTURE_TYPE_IMPORT_MEMORY_HOST_POINTER_INFO_EXT}; im.pNext = &fl; im.handleType = T; im.pHostPointer = p; VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; a.pNext = &im; a.allocationSize = n; a.memoryTypeIndex = t;
        if (vkAllocateMemory(d, &a, nullptr, &r.m) < 0) { vkDestroyBuffer(d, r.b, nullptr); throw Unsupported(name + ": host memory import refused"); } ok(vkBindBufferMemory(d, r.b, r.m, 0), "bind"); address(r); return r;
    }
    void free(Buf& b) { if (b.b) vkDestroyBuffer(d, b.b, nullptr); if (b.m) vkFreeMemory(d, b.m, nullptr); b = {}; }
    Img image(uint32_t w, uint32_t h, VkFormat f, VkImageUsageFlags u, bool depth = false) {
        Img r; r.w = w; r.h = h; r.f = f; VkImageCreateInfo c{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO}; c.imageType = VK_IMAGE_TYPE_2D; c.format = f; c.extent = {w, h, 1}; c.mipLevels = c.arrayLayers = 1; c.samples = VK_SAMPLE_COUNT_1_BIT; c.usage = u; ok(vkCreateImage(d, &c, nullptr, &r.i), "vkCreateImage");
        VkMemoryRequirements q; vkGetImageMemoryRequirements(d, r.i, &q); VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; a.allocationSize = q.size; int t = memtype(q.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT); a.memoryTypeIndex = t < 0 ? memtype(q.memoryTypeBits, 0) : t; if (vkAllocateMemory(d, &a, nullptr, &r.m) < 0) { vkDestroyImage(d, r.i, nullptr); throw Unsupported("out of memory for an image"); }
        ok(vkBindImageMemory(d, r.i, r.m, 0), "bind image"); VkImageViewCreateInfo v{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO}; v.image = r.i; v.viewType = VK_IMAGE_VIEW_TYPE_2D; v.format = f; v.subresourceRange = {VkImageAspectFlags(depth ? VK_IMAGE_ASPECT_DEPTH_BIT : VK_IMAGE_ASPECT_COLOR_BIT), 0, 1, 0, 1}; ok(vkCreateImageView(d, &v, nullptr, &r.v), "view"); return r;
    }
    void free(Img& i) { if (i.v) vkDestroyImageView(d, i.v, nullptr); if (i.i) vkDestroyImage(d, i.i, nullptr); if (i.m) vkFreeMemory(d, i.m, nullptr); i = {}; }
    void layout(Pipe& r, uint32_t nb, bool rt, VkShaderStageFlags st) {
        r.nb = nb; r.rt = rt; std::vector<VkDescriptorSetLayoutBinding> b; for (uint32_t i = 0; i < nb; i++) b.push_back({i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, st, nullptr}); if (rt) b.push_back({nb, VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR, 1, st, nullptr});
        VkDescriptorSetLayoutCreateInfo l{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO}; l.bindingCount = b.size(); l.pBindings = b.data(); ok(vkCreateDescriptorSetLayout(d, &l, nullptr, &r.dl), "set layout");
        VkPushConstantRange pc{st, 0, 64}; VkPipelineLayoutCreateInfo p{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO}; p.setLayoutCount = 1; p.pSetLayouts = &r.dl; p.pushConstantRangeCount = 1; p.pPushConstantRanges = &pc; ok(vkCreatePipelineLayout(d, &p, nullptr, &r.l), "pipeline layout");
    }
    VkShaderModule module(const std::string& n) { auto c = g_sh.load(n); VkShaderModuleCreateInfo m{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO}; m.codeSize = c.size() * 4; m.pCode = c.data(); VkShaderModule r; ok(vkCreateShaderModule(d, &m, nullptr, &r), "shader"); return r; }
    Pipe& compute(const std::string& n, uint32_t nb, std::vector<uint32_t> spec = {}, bool rt = false) {
        std::string key = n + "/" + std::to_string(nb); for (auto s : spec) key += "," + std::to_string(s); auto it = pipes.find(key); if (it != pipes.end()) return it->second;
        Pipe r; layout(r, nb, rt, VK_SHADER_STAGE_COMPUTE_BIT); auto m = module(n); std::vector<VkSpecializationMapEntry> e; for (uint32_t i = 0; i < spec.size(); i++) e.push_back({i, i * 4, 4}); VkSpecializationInfo si{(uint32_t)e.size(), e.data(), spec.size() * 4, spec.data()};
        VkComputePipelineCreateInfo c{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO}; c.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0, VK_SHADER_STAGE_COMPUTE_BIT, m, "main", &si}; c.layout = r.l; ok(vkCreateComputePipelines(d, VK_NULL_HANDLE, 1, &c, nullptr, &r.p), "compute pipeline"); vkDestroyShaderModule(d, m, nullptr); return pipes[key] = r;
    }
    VkDescriptorSet set(const Pipe& p, const std::vector<const Buf*>& b, VkAccelerationStructureKHR as = VK_NULL_HANDLE) {
        for (int again = 0;; again++) {
            if (!dp) { VkDescriptorPoolSize s[2] = {{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 8192}, {VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR, 64}}; VkDescriptorPoolCreateInfo c{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO}; c.maxSets = 1024; c.poolSizeCount = ray ? 2 : 1; c.pPoolSizes = s; ok(vkCreateDescriptorPool(d, &c, nullptr, &dp), "descriptor pool"); }
            VkDescriptorSetAllocateInfo a{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO}; a.descriptorPool = dp; a.descriptorSetCount = 1; a.pSetLayouts = &p.dl; VkDescriptorSet s; if (vkAllocateDescriptorSets(d, &a, &s) < 0) { if (again) throw std::runtime_error("descriptor sets"); old.push_back(dp); dp = VK_NULL_HANDLE; continue; }
            std::vector<VkDescriptorBufferInfo> bi(b.size()); std::vector<VkWriteDescriptorSet> w; for (uint32_t i = 0; i < b.size(); i++) { bi[i] = {b[i]->b, 0, VK_WHOLE_SIZE}; VkWriteDescriptorSet x{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; x.dstSet = s; x.dstBinding = i; x.descriptorCount = 1; x.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; x.pBufferInfo = &bi[i]; w.push_back(x); }
            VkWriteDescriptorSetAccelerationStructureKHR wa{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET_ACCELERATION_STRUCTURE_KHR}; if (as) { wa.accelerationStructureCount = 1; wa.pAccelerationStructures = &as; VkWriteDescriptorSet x{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; x.pNext = &wa; x.dstSet = s; x.dstBinding = p.nb; x.descriptorCount = 1; x.descriptorType = VK_DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR; w.push_back(x); }
            vkUpdateDescriptorSets(d, w.size(), w.data(), 0, nullptr); return s;
        }
    }
    std::vector<VkDescriptorPool> old;
    int in_flight = 0;      // > 0 while work of another queue still uses descriptor sets: nothing may be destroyed then
    void recycle() { if (in_flight) return; for (auto p : old) vkDestroyDescriptorPool(d, p, nullptr); old.clear(); if (dp) { vkDestroyDescriptorPool(d, dp, nullptr); dp = VK_NULL_HANDLE; } }   // between experiments, when nothing runs
    struct Clock { uint64_t gpu; double cpu_ms; double err_ms; };
    Clock clock(const Queue&) {   // the device clock and the CPU clock at one moment
        if (!calib || !vkGetCalibratedTimestampsEXT) throw Unsupported(name + ": no calibrated clocks"); VkCalibratedTimestampInfoEXT i[2] = {{VK_STRUCTURE_TYPE_CALIBRATED_TIMESTAMP_INFO_EXT, nullptr, VK_TIME_DOMAIN_DEVICE_EXT}, {VK_STRUCTURE_TYPE_CALIBRATED_TIMESTAMP_INFO_EXT, nullptr, VK_TIME_DOMAIN_CLOCK_MONOTONIC_EXT}};
        Clock best{0, 0, 1e9}; for (int k = 0; k < 8; k++) { uint64_t t[2], dev = 0; ok(vkGetCalibratedTimestampsEXT(d, 2, i, t, &dev), "calibrated clocks"); if (dev / 1e6 < best.err_ms) best = {t[0], t[1] / 1e6, dev / 1e6}; } return best;
    }
    double to_cpu(const Clock& c, uint64_t ts, uint32_t bits) const { uint64_t m = bits >= 64 ? ~0ull : (1ull << bits) - 1; uint64_t a = ts & m, b = c.gpu & m; int64_t df = int64_t((a - b) & m); if (bits < 64 && df > int64_t(m >> 1)) df -= int64_t(m) + 1; return c.cpu_ms + df * ts_ns / 1e6; }
    std::pair<uint64_t, uint64_t> budget_used() { VkPhysicalDeviceMemoryBudgetPropertiesEXT b{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MEMORY_BUDGET_PROPERTIES_EXT}; VkPhysicalDeviceMemoryProperties2 m{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MEMORY_PROPERTIES_2}; if (budget) m.pNext = &b; vkGetPhysicalDeviceMemoryProperties2(ph, &m); int h = local_heap(); return budget ? std::pair<uint64_t, uint64_t>{b.heapBudget[h], b.heapUsage[h]} : std::pair<uint64_t, uint64_t>{m.memoryProperties.memoryHeaps[h].size, 0}; }
    int local_heap() const { int h = 0; VkDeviceSize s = 0; for (uint32_t i = 0; i < mem.memoryHeapCount; i++) if ((mem.memoryHeaps[i].flags & VK_MEMORY_HEAP_DEVICE_LOCAL_BIT) && mem.memoryHeaps[i].size > s) { s = mem.memoryHeaps[i].size; h = i; } return h; }
};
// Records and submits one command buffer; times with the device clock.
struct Cmd {
    Dev& v; Queue& q; VkCommandPool pool{}; VkCommandBuffer c{}; VkQueryPool qp{}; VkFence f{}; uint32_t nq = 0; double t_submit = 0;
    Cmd(Dev& v, Queue& q) : v(v), q(q) {
        VkCommandPoolCreateInfo p{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; p.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT; p.queueFamilyIndex = q.fam; ok(v.vkCreateCommandPool(v.d, &p, nullptr, &pool), "command pool"); VkCommandBufferAllocateInfo a{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO}; a.commandPool = pool; a.commandBufferCount = 1; ok(v.vkAllocateCommandBuffers(v.d, &a, &c), "command buffer");
        VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; ok(v.vkCreateFence(v.d, &fi, nullptr, &f), "fence"); if (q.bits) { VkQueryPoolCreateInfo qi{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO}; qi.queryType = VK_QUERY_TYPE_TIMESTAMP; qi.queryCount = 64; ok(v.vkCreateQueryPool(v.d, &qi, nullptr, &qp), "query pool"); }
    }
    Cmd(const Cmd&) = delete;
    ~Cmd() { v.vkDestroyFence(v.d, f, nullptr); if (qp) v.vkDestroyQueryPool(v.d, qp, nullptr); v.vkDestroyCommandPool(v.d, pool, nullptr); }
    void begin() { nq = 0; VkCommandBufferBeginInfo b{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; ok(v.vkBeginCommandBuffer(c, &b), "begin"); if (qp && can_reset()) v.vkCmdResetQueryPool(c, qp, 0, 64); }
    bool can_reset() const { return v.fams[q.fam].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_COMPUTE_BIT); }
    uint32_t stamp(bool top = false) { if (!qp || !can_reset()) return 0; v.vkCmdWriteTimestamp(c, top ? VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT : VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, qp, nq); return nq++; }
    void bind(const Pipe& p, VkDescriptorSet s, const void* pc = nullptr, uint32_t n = 0) { v.vkCmdBindPipeline(c, p.bp, p.p); v.vkCmdBindDescriptorSets(c, p.bp, p.l, 0, 1, &s, 0, nullptr); if (n) v.vkCmdPushConstants(c, p.l, p.bp == VK_PIPELINE_BIND_POINT_COMPUTE ? VK_SHADER_STAGE_COMPUTE_BIT : VK_SHADER_STAGE_VERTEX_BIT | VK_SHADER_STAGE_FRAGMENT_BIT, 0, n, pc); }
    void run(const Pipe& p, const std::vector<const Buf*>& b, uint32_t x, const void* pc = nullptr, uint32_t n = 0) { bind(p, v.set(p, b), pc, n); v.vkCmdDispatch(c, x, 1, 1); }
    void run_indirect(const Pipe& p, const std::vector<const Buf*>& b, const Buf& args, VkDeviceSize off, const void* pc = nullptr, uint32_t n = 0) { bind(p, v.set(p, b), pc, n); v.vkCmdDispatchIndirect(c, args.b, off); }
    void barrier() { VkMemoryBarrier m{VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT}; v.vkCmdPipelineBarrier(c, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &m, 0, nullptr, 0, nullptr); }
    void to_host() { VkMemoryBarrier m{VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_HOST_READ_BIT}; v.vkCmdPipelineBarrier(c, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &m, 0, nullptr, 0, nullptr); }
    void copy(const Buf& a, const Buf& b, VkDeviceSize n, VkDeviceSize ao = 0, VkDeviceSize bo = 0) { VkBufferCopy r{ao, bo, n}; v.vkCmdCopyBuffer(c, a.b, b.b, 1, &r); }
    void image(const Img& i, VkImageLayout a, VkImageLayout b, bool depth = false) { VkImageMemoryBarrier m{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER}; m.srcAccessMask = VK_ACCESS_MEMORY_WRITE_BIT; m.dstAccessMask = VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT; m.oldLayout = a; m.newLayout = b; m.srcQueueFamilyIndex = m.dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED; m.image = i.i; m.subresourceRange = {VkImageAspectFlags(depth ? VK_IMAGE_ASPECT_DEPTH_BIT : VK_IMAGE_ASPECT_COLOR_BIT), 0, 1, 0, 1}; v.vkCmdPipelineBarrier(c, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, nullptr, 0, nullptr, 1, &m); }
    void end() { ok(v.vkEndCommandBuffer(c), "end"); }
    void submit() { VkSubmitInfo s{VK_STRUCTURE_TYPE_SUBMIT_INFO}; s.commandBufferCount = 1; s.pCommandBuffers = &c; std::lock_guard<std::mutex> l(*q.mu); t_submit = now_ms(); ok(v.vkQueueSubmit(q.q, 1, &s, f), "submit"); }
    bool done() { return v.vkGetFenceStatus(v.d, f) == VK_SUCCESS; }
    void wait() { VkResult r = v.vkWaitForFences(v.d, 1, &f, VK_TRUE, 20'000'000'000ull); if (r == VK_TIMEOUT) throw std::runtime_error("the GPU did not finish in 20 s"); ok(r, "wait"); v.vkResetFences(v.d, 1, &f); }
    std::vector<uint64_t> stamps() { if (!qp) throw Unsupported(v.name + ": this queue cannot measure time"); std::vector<uint64_t> t(nq); if (nq) ok(v.vkGetQueryPoolResults(v.d, qp, 0, nq, nq * 8, t.data(), 8, VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT), "timestamps"); return t; }
    double ms(uint64_t a, uint64_t b) const { uint64_t m = q.bits >= 64 ? ~0ull : (1ull << q.bits) - 1; return ((b - a) & m) * v.ts_ns / 1e6; }
};
inline std::vector<std::unique_ptr<Dev>> g_dev;
inline std::string hex(const uint8_t* p, int n) { std::string s; char t[3]; for (int i = 0; i < n; i++) { snprintf(t, 3, "%02x", p[i]); s += t; } return s; }
inline void vk_devices() {
    if (!g_dev.empty()) return; vk_start(); uint32_t n = 0; vkEnumeratePhysicalDevices(g_inst, &n, nullptr); std::vector<VkPhysicalDevice> v(n); vkEnumeratePhysicalDevices(g_inst, &n, v.data());
    for (auto ph : v) {
        auto x = std::make_unique<Dev>(); x->ph = ph; VkPhysicalDeviceSubgroupSizeControlProperties sc{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SUBGROUP_SIZE_CONTROL_PROPERTIES}; VkPhysicalDeviceVulkan11Properties p1{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_PROPERTIES}; VkPhysicalDeviceDriverProperties dr{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES}; VkPhysicalDeviceProperties2 p{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2}; p.pNext = &p1; p1.pNext = &dr; dr.pNext = &sc; vkGetPhysicalDeviceProperties2(ph, &p); auto& q = p.properties;
        if (q.apiVersion < VK_API_VERSION_1_3) continue;
        x->name = q.deviceName; x->uuid = hex(p1.deviceUUID, 16); x->driver = std::string(dr.driverName) + " " + dr.driverInfo; x->vendor = q.vendorID; x->device = q.deviceID; x->api = q.apiVersion; x->ts_ns = q.limits.timestampPeriod; x->lim = q.limits; x->sg = p1.subgroupSize; x->sg_ops = p1.subgroupSupportedOperations; x->sg_min = sc.minSubgroupSize; x->sg_max = sc.maxSubgroupSize;
        x->type = q.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU ? "discrete" : q.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ? "integrated" : q.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU ? "cpu" : q.deviceType == VK_PHYSICAL_DEVICE_TYPE_VIRTUAL_GPU ? "virtual" : "other"; x->uma = x->type == "integrated" || x->type == "cpu";
        uint32_t k = 0; vkEnumerateDeviceExtensionProperties(ph, nullptr, &k, nullptr); std::vector<VkExtensionProperties> e(k); vkEnumerateDeviceExtensionProperties(ph, nullptr, &k, e.data()); for (auto& i : e) x->ext.insert(i.extensionName);
        vkGetPhysicalDeviceQueueFamilyProperties(ph, &k, nullptr); x->fams.resize(k); vkGetPhysicalDeviceQueueFamilyProperties(ph, &k, x->fams.data()); VkPhysicalDeviceMemoryProperties2 m{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_MEMORY_PROPERTIES_2}; vkGetPhysicalDeviceMemoryProperties2(ph, &m); x->mem = m.memoryProperties; g_dev.push_back(std::move(x));
    }
}
}  // namespace viour
