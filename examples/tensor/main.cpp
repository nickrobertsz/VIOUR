// Host program of the matrix example: C = C + A * B, PASSES times, for N x N matrices. Same paperwork as in examples/vulkan, plus a few more forms for the tensor units; the work is in matmul.comp.
// One workgroup is started for each tile of 16 x 16 results. The shader decides how many threads share a tile. Usage: matmul N PASSES SEED OUTPUT
#include <vulkan/vulkan.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#ifndef BATCH
#define BATCH 2
#endif
#define CHECK(x) do { VkResult e = (x); if (e != VK_SUCCESS) { fprintf(stderr, "%s: %d\n", #x, e); exit(1); } } while (0)
static VkDevice dev; static VkPhysicalDeviceMemoryProperties mem;
struct Buf { VkBuffer b; VkDeviceMemory m; };
static Buf buffer(VkDeviceSize n, VkBufferUsageFlags use, VkMemoryPropertyFlags want) {
    Buf o; VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO}; c.size = n; c.usage = use; CHECK(vkCreateBuffer(dev, &c, 0, &o.b));
    VkMemoryRequirements q; vkGetBufferMemoryRequirements(dev, o.b, &q);
    for (uint32_t i = 0; i < mem.memoryTypeCount; i++) if ((q.memoryTypeBits >> i & 1) && (mem.memoryTypes[i].propertyFlags & want) == want) {
        VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; a.allocationSize = q.size; a.memoryTypeIndex = i;
        CHECK(vkAllocateMemory(dev, &a, 0, &o.m)); CHECK(vkBindBufferMemory(dev, o.b, o.m, 0)); return o;
    }
    fprintf(stderr, "no suitable memory\n"); exit(1);
}
int main(int argc, char **argv) {
    if (argc != 5) { fprintf(stderr, "n passes seed output\n"); return 2; }
    int n = atoi(argv[1]), passes = atoi(argv[2]); uint64_t s = strtoull(argv[3], 0, 10);
    if (n < 32 || n % 32 || n > 8192 || passes < 1) { fprintf(stderr, "n must be a multiple of 32\n"); return 2; }
    VkDeviceSize in = (VkDeviceSize)n * n, bytes = in * 4;        // A and B: one byte for each number, C: four

    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO}; app.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO}; ic.pApplicationInfo = &app; VkInstance inst; CHECK(vkCreateInstance(&ic, 0, &inst));
    uint32_t k = 0; vkEnumeratePhysicalDevices(inst, &k, 0); std::vector<VkPhysicalDevice> all(k); vkEnumeratePhysicalDevices(inst, &k, all.data());
    if (!k) { fprintf(stderr, "no Vulkan device\n"); return 1; }
    VkPhysicalDevice gpu = all[0];
    for (auto p : all) { VkPhysicalDeviceProperties q; vkGetPhysicalDeviceProperties(p, &q); if (q.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) { gpu = p; break; } }
    vkGetPhysicalDeviceMemoryProperties(gpu, &mem);
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &k, 0); std::vector<VkQueueFamilyProperties> fam(k); vkGetPhysicalDeviceQueueFamilyProperties(gpu, &k, fam.data());
    uint32_t f = 0; while (f < k && !(fam[f].queueFlags & VK_QUEUE_COMPUTE_BIT)) f++;
    if (f == k) { fprintf(stderr, "no compute queue\n"); return 1; }
    float one = 1; VkDeviceQueueCreateInfo qc{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO}; qc.queueFamilyIndex = f; qc.queueCount = 1; qc.pQueuePriorities = &one;
    uint32_t ne = 0; vkEnumerateDeviceExtensionProperties(gpu, 0, &ne, 0); std::vector<VkExtensionProperties> ex(ne); vkEnumerateDeviceExtensionProperties(gpu, 0, &ne, ex.data());
    bool tensor = false; for (auto &e : ex) tensor |= !strcmp(e.extensionName, VK_KHR_COOPERATIVE_MATRIX_EXTENSION_NAME);
    const char *want = VK_KHR_COOPERATIVE_MATRIX_EXTENSION_NAME; VkPhysicalDeviceCooperativeMatrixFeaturesKHR cm{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_COOPERATIVE_MATRIX_FEATURES_KHR}; cm.cooperativeMatrix = VK_TRUE;
    VkPhysicalDeviceVulkan13Features v13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES}; v13.pNext = tensor ? &cm : 0; v13.computeFullSubgroups = VK_TRUE;
    VkPhysicalDeviceVulkan12Features v12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES}; v12.pNext = &v13; v12.storageBuffer8BitAccess = VK_TRUE; v12.shaderInt8 = VK_TRUE; v12.vulkanMemoryModel = VK_TRUE;
    VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO}; dc.pNext = &v12; dc.enabledExtensionCount = tensor; dc.ppEnabledExtensionNames = &want; dc.queueCreateInfoCount = 1; dc.pQueueCreateInfos = &qc; CHECK(vkCreateDevice(gpu, &dc, 0, &dev));
    VkQueue queue; vkGetDeviceQueue(dev, f, 0, &queue);

    const VkBufferUsageFlags use = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    Buf mat[3]; for (int i = 0; i < 3; i++) mat[i] = buffer(i < 2 ? in : bytes, use, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    Buf host = buffer(bytes, use, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT | VK_MEMORY_PROPERTY_HOST_CACHED_BIT);
    uint8_t *p; CHECK(vkMapMemory(dev, host.m, 0, bytes, 0, (void **)&p));
    for (VkDeviceSize i = 0; i < 2 * in; i++) { s = s * 6364136223846793005ull + 1442695040888963407ull; p[i] = s >> 56; }

    FILE *sf = fopen("matmul.spv", "rb"); if (!sf) { fprintf(stderr, "matmul.spv is missing\n"); return 1; }
    std::vector<uint32_t> code(1 << 18); size_t len = fread(code.data(), 1, code.size() * 4, sf); fclose(sf);
    VkShaderModuleCreateInfo mc{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO}; mc.codeSize = len; mc.pCode = code.data(); VkShaderModule mod; CHECK(vkCreateShaderModule(dev, &mc, 0, &mod));
    VkDescriptorSetLayoutBinding bd[3]; for (uint32_t i = 0; i < 3; i++) bd[i] = {i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, 0};
    VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO}; lc.bindingCount = 3; lc.pBindings = bd; VkDescriptorSetLayout sl; CHECK(vkCreateDescriptorSetLayout(dev, &lc, 0, &sl));
    VkPushConstantRange pr{VK_SHADER_STAGE_COMPUTE_BIT, 0, 4}; VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO}; pl.setLayoutCount = 1; pl.pSetLayouts = &sl; pl.pushConstantRangeCount = 1; pl.pPushConstantRanges = &pr;
    VkPipelineLayout layout; CHECK(vkCreatePipelineLayout(dev, &pl, 0, &layout));
    VkComputePipelineCreateInfo cc{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO}; cc.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO; cc.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT; cc.stage.module = mod; cc.stage.pName = "main"; cc.layout = layout;
    VkPipeline pipe; CHECK(vkCreateComputePipelines(dev, 0, 1, &cc, 0, &pipe));
    VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 3}; VkDescriptorPoolCreateInfo pc{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO}; pc.maxSets = 1; pc.poolSizeCount = 1; pc.pPoolSizes = &ps; VkDescriptorPool dp; CHECK(vkCreateDescriptorPool(dev, &pc, 0, &dp));
    VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO}; da.descriptorPool = dp; da.descriptorSetCount = 1; da.pSetLayouts = &sl; VkDescriptorSet set; CHECK(vkAllocateDescriptorSets(dev, &da, &set));
    VkDescriptorBufferInfo bi[3] = {{mat[0].b, 0, in}, {mat[1].b, 0, in}, {mat[2].b, 0, bytes}}; VkWriteDescriptorSet ws{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; ws.dstSet = set; ws.descriptorCount = 3; ws.descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; ws.pBufferInfo = bi; vkUpdateDescriptorSets(dev, 1, &ws, 0, 0);
    VkCommandPoolCreateInfo cp{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; cp.queueFamilyIndex = f; cp.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT; VkCommandPool pool; CHECK(vkCreateCommandPool(dev, &cp, 0, &pool));
    VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO}; ca.commandPool = pool; ca.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; ca.commandBufferCount = 1; VkCommandBuffer cb; CHECK(vkAllocateCommandBuffers(dev, &ca, &cb));
    VkFenceCreateInfo fc{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; VkFence fence; CHECK(vkCreateFence(dev, &fc, 0, &fence));
    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER}; mb.srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT; mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_READ_BIT | VK_ACCESS_HOST_READ_BIT;
    const VkPipelineStageFlags work = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT; VkBufferCopy part[2] = {{0, 0, in}, {in, 0, in}}, copy{0, 0, bytes};
    for (int done = 0; done < passes;) {        // a few passes at a time, so that no submission keeps the screen waiting for long
        VkCommandBufferBeginInfo b{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; CHECK(vkBeginCommandBuffer(cb, &b));
        if (!done) { for (int i = 0; i < 2; i++) vkCmdCopyBuffer(cb, host.b, mat[i].b, 1, &part[i]); vkCmdFillBuffer(cb, mat[2].b, 0, bytes, 0); vkCmdPipelineBarrier(cb, work, work, 0, 1, &mb, 0, 0, 0, 0); }
        vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe); vkCmdPushConstants(cb, layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, 4, &n);
        for (int i = 0; i < BATCH && done < passes; i++, done++) {
            vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, layout, 0, 1, &set, 0, 0); vkCmdDispatch(cb, n / 16, n / 16, 1);
            vkCmdPipelineBarrier(cb, work, work | VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, 0, 0, 0);
        }
        if (done == passes) { vkCmdCopyBuffer(cb, mat[2].b, host.b, 1, &copy); vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &mb, 0, 0, 0, 0); }
        CHECK(vkEndCommandBuffer(cb)); VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &cb;
        CHECK(vkQueueSubmit(queue, 1, &si, fence)); CHECK(vkWaitForFences(dev, 1, &fence, VK_TRUE, 60000000000ull)); CHECK(vkResetFences(dev, 1, &fence));
    }
    FILE *o = fopen(argv[4], "wb"); if (!o) return 1;
    bool ok = fwrite(p, 1, bytes, o) == bytes; return fclose(o) || !ok;
}
