/* What the NVIDIA driver itself says about the topology of a graphics chip. Read only: a fixed list of queries, all marked by the driver for ordinary programs.
 * No root, no direct register access, no query that sets something. The program does open the device and creates three temporary driver objects (client, device, subdevice), like every program that uses the GPU. Struct layouts come from the open kernel module source of the SAME driver version (see build.sh). */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include "nvtypes.h"
#include "nvos.h"
#include "nvstatus.h"
#include "class/cl0000.h"
#include "class/cl0080.h"
#include "class/cl2080.h"
#include "ctrl/ctrl0000/ctrl0000gpu.h"
#include "ctrl/ctrl0080/ctrl0080gr.h"
#include "ctrl/ctrl2080/ctrl2080fb.h"
#include "ctrl/ctrl2080/ctrl2080gpu.h"
#include "ctrl/ctrl2080/ctrl2080gr.h"
#include "ctrl/ctrl2080/ctrl2080grmgr.h"
#include "ctrl/ctrl2080/ctrl2080mc.h"
#define ESC_FREE 0x29
#define ESC_CONTROL 0x2A
#define ESC_ALLOC 0x2B
static int fd; static NvHandle root;
static NvU32 alloc(NvHandle parent, NvHandle h, NvU32 cls, void *p, NvU32 n) {
    NVOS21_PARAMETERS a = { .hRoot = root, .hObjectParent = parent, .hObjectNew = h, .hClass = cls, .pAllocParms = (NvP64)p, .paramsSize = n };
    if (ioctl(fd, _IOWR('F', ESC_ALLOC, NVOS21_PARAMETERS), &a) < 0) { perror("alloc"); exit(2); }
    if (cls == NV01_ROOT_CLIENT) root = a.hObjectNew;
    return a.status;
}
/* All control queries go through here; what is not in the list is refused before it reaches the driver. (alloc() above and the free at the end are the only other calls.) */
static NvU32 ask(NvHandle o, NvU32 cmd, void *p, NvU32 n) {
    static const NvU32 allowed[] = { NV0000_CTRL_CMD_GPU_GET_ATTACHED_IDS, NV0000_CTRL_CMD_GPU_GET_ID_INFO_V2, NV0000_CTRL_CMD_GPU_GET_PCI_INFO, NV2080_CTRL_CMD_MC_GET_ARCH_INFO, NV2080_CTRL_CMD_GR_GET_INFO_V2, NV2080_CTRL_CMD_GR_GET_GPC_MASK, NV2080_CTRL_CMD_GR_GET_TPC_MASK, NV2080_CTRL_CMD_GR_GET_NUM_TPCS_FOR_GPC, NV2080_CTRL_CMD_GR_GET_GLOBAL_SM_ORDER, NV2080_CTRL_CMD_FB_GET_INFO_V2, NV2080_CTRL_CMD_FB_GET_FS_INFO, NV2080_CTRL_CMD_GRMGR_GET_GR_FS_INFO };
    size_t i; for (i = 0; i < sizeof allowed/sizeof *allowed && allowed[i] != cmd; i++);
    if (i == sizeof allowed/sizeof *allowed) { fprintf(stderr, "refused: %#x\n", cmd); exit(3); }
    NVOS54_PARAMETERS c = { .hClient = root, .hObject = o, .cmd = cmd, .params = (NvP64)p, .paramsSize = n };
    if (ioctl(fd, _IOWR('F', ESC_CONTROL, NVOS54_PARAMETERS), &c) < 0) { perror("control"); exit(2); }
    return c.status;
}
#define ASK(o, cmd, p) ask(o, cmd, &(p), sizeof(p))
static int first = 1;
static void out(const char *k, NvU32 st, unsigned long long v) { printf("%s\n \"%s\": ", first ? "" : ",", k); first = 0; if (st) printf("{\"error\": \"%#x\"}", st); else printf("%llu", v); }
int main(int argc, char **argv) {
    char *end = ""; long want = argc > 1 ? strtol(argv[1], &end, 10) : 0; if (*end || (argc > 1 && !*argv[1])) want = -1; if (want < 0 || want >= (long)NV0000_CTRL_GPU_MAX_ATTACHED_GPUS) { fprintf(stderr, "no such GPU\n"); return 2; }
    fd = open("/dev/nvidiactl", O_RDWR | O_CLOEXEC); if (fd < 0) { fprintf(stderr, "cannot open the device: %s\n", strerror(errno)); return 2; }
    NvU32 st = alloc(0, 0, NV01_ROOT_CLIENT, NULL, 0); if (st) { fprintf(stderr, "client: %#x\n", st); return 2; }
    NV0000_CTRL_GPU_GET_ATTACHED_IDS_PARAMS ids = {0}; st = ASK(root, NV0000_CTRL_CMD_GPU_GET_ATTACHED_IDS, ids);
    if (st || ids.gpuIds[want] == NV0000_CTRL_GPU_INVALID_ID) { fprintf(stderr, "GPU %ld is not attached (%#x); is it asleep or unused?\n", want, st); return 2; }
    NV0000_CTRL_GPU_GET_ID_INFO_V2_PARAMS id = { .gpuId = ids.gpuIds[want] }; if ((st = ASK(root, NV0000_CTRL_CMD_GPU_GET_ID_INFO_V2, id))) { fprintf(stderr, "id: %#x\n", st); return 2; }
    NV0000_CTRL_GPU_GET_PCI_INFO_PARAMS b = { .gpuId = ids.gpuIds[want] }; st = ASK(root, NV0000_CTRL_CMD_GPU_GET_PCI_INFO, b);
    /* The driver wants the device node of this GPU to be open. Its number need not be the position in the list: look it up by the PCI address. */
    char path[96], line[128]; int minor = -1; snprintf(path, sizeof path, "/proc/driver/nvidia/gpus/%04x:%02x:%02x.0/information", b.domain, b.bus, b.slot);
    FILE *info = st ? NULL : fopen(path, "r"); while (info && fgets(line, sizeof line, info)) sscanf(line, "Device Minor: %d", &minor);
    if (info) fclose(info);
    snprintf(path, sizeof path, "/dev/nvidia%d", minor); if (minor < 0 || open(path, O_RDWR | O_CLOEXEC) < 0) { fprintf(stderr, "cannot open the device node of GPU %ld (%#x)\n", want, st); return 2; }
    NV0080_ALLOC_PARAMETERS d = { .deviceId = id.deviceInstance }; NV2080_ALLOC_PARAMETERS s = { .subDeviceId = id.subDeviceInstance }; NvHandle D = 0xde100001, S = 0xde100002;
    if ((st = alloc(root, D, NV01_DEVICE_0, &d, sizeof d)) || (st = alloc(D, S, NV20_SUBDEVICE_0, &s, sizeof s))) { fprintf(stderr, "device: %#x\n", st); return 2; }
    printf("{\n \"pci\": \"%04x:%02x:%02x.0\"", b.domain, b.bus, b.slot); first = 0;
    NV2080_CTRL_MC_GET_ARCH_INFO_PARAMS a = {0}; st = ASK(S, NV2080_CTRL_CMD_MC_GET_ARCH_INFO, a); out("chip.architecture", st, a.architecture); out("chip.implementation", st, a.implementation); out("chip.revision", st, a.revision);
    /* "Litter" values: limits the driver and its firmware use. NOT an inventory of this chip: a GA107 answers 7 x 6 x 2 = 84 SMs. */
    static const struct { const char *n; NvU32 i; } G[] = {
#define L(x) { "litter." #x, NV0080_CTRL_GR_INFO_INDEX_LITTER_##x }
        L(NUM_GPCS), L(NUM_TPC_PER_GPC), L(NUM_SM_PER_TPC), L(NUM_PES_PER_GPC), L(NUM_TPCS_PER_PES), L(NUM_CPC_PER_GPC), L(NUM_ROP_PER_GPC), L(NUM_FBPS), L(NUM_FBPAS), L(NUM_FBPA_PER_FBP), L(NUM_LTCS), L(NUM_LTC_PER_FBP), L(NUM_LTC_SLICES), L(NUM_SLICES_PER_LTC), L(NUM_GRS), L(NUM_MIN_FBPS),
        { "family.MAX_TPC_PER_GPC", NV0080_CTRL_GR_INFO_INDEX_FAMILY_MAX_TPC_PER_GPC }, { "enabled.SHADER_PIPE_COUNT", NV0080_CTRL_GR_INFO_INDEX_SHADER_PIPE_COUNT }, { "enabled.SHADER_PIPE_SUB_COUNT", NV0080_CTRL_GR_INFO_INDEX_SHADER_PIPE_SUB_COUNT }, { "enabled.GPU_CORE_COUNT", NV0080_CTRL_GR_INFO_INDEX_GPU_CORE_COUNT }, { "enabled.RT_CORE_COUNT", NV0080_CTRL_GR_INFO_INDEX_RT_CORE_COUNT }, { "enabled.TENSOR_CORE_COUNT", NV0080_CTRL_GR_INFO_INDEX_TENSOR_CORE_COUNT }, { "sm.MAX_WARPS", NV0080_CTRL_GR_INFO_INDEX_MAX_WARPS_PER_SM }, { "sm.VERSION", NV0080_CTRL_GR_INFO_INDEX_SM_VERSION } };
    unsigned gpcs = 0; for (size_t i = 0; i < sizeof G/sizeof *G; i++) {
        NV2080_CTRL_GR_GET_INFO_V2_PARAMS q = { .grInfoListSize = 1 }; q.grInfoList[0].index = G[i].i; st = ASK(S, NV2080_CTRL_CMD_GR_GET_INFO_V2, q); out(G[i].n, st, q.grInfoList[0].data); if (!i && !st) gpcs = q.grInfoList[0].data; }
    NV2080_CTRL_GR_GET_GPC_MASK_PARAMS g = {0}; st = ASK(S, NV2080_CTRL_CMD_GR_GET_GPC_MASK, g); out("enabled.gpc_mask", st, g.gpcMask);
    for (unsigned i = 0; i < (gpcs ? gpcs+1 : 8); i++) {    /* one more than the family can have: a check that the answer for "not there" looks different */
        char k[48]; NV2080_CTRL_GR_GET_TPC_MASK_PARAMS t = { .gpcId = i }; st = ASK(S, NV2080_CTRL_CMD_GR_GET_TPC_MASK, t); snprintf(k, sizeof k, "enabled.gpc%u.tpc_mask", i); out(k, st, t.tpcMask);
        NV2080_CTRL_GR_GET_NUM_TPCS_FOR_GPC_PARAMS u = { .gpcId = i }; st = ASK(S, NV2080_CTRL_CMD_GR_GET_NUM_TPCS_FOR_GPC, u); snprintf(k, sizeof k, "enabled.gpc%u.tpcs", i); out(k, st, u.numTpcs); }
    static NV2080_CTRL_GRMGR_GET_GR_FS_INFO_PARAMS f; NvU32 n = 0, m = gpcs ? gpcs : 8; if (m > (NV2080_CTRL_GRMGR_GR_FS_INFO_MAX_QUERIES-1)/3) m = (NV2080_CTRL_GRMGR_GR_FS_INFO_MAX_QUERIES-1)/3; f.queries[n++].queryType = NV2080_CTRL_GRMGR_GR_FS_INFO_QUERY_GPC_COUNT;
    for (NvU32 i = 0; i < m; i++) { f.queries[n].queryType = NV2080_CTRL_GRMGR_GR_FS_INFO_QUERY_CHIPLET_GPC_MAP; f.queries[n++].queryData.chipletGpcMapData.gpcId = i; f.queries[n].queryType = NV2080_CTRL_GRMGR_GR_FS_INFO_QUERY_TPC_MASK; f.queries[n++].queryData.tpcMaskData.gpcId = i; f.queries[n].queryType = NV2080_CTRL_GRMGR_GR_FS_INFO_QUERY_ROP_MASK; f.queries[n++].queryData.ropMaskData.gpcId = i; }
    f.numQueries = n; st = ASK(S, NV2080_CTRL_CMD_GRMGR_GET_GR_FS_INFO, f); out("floorsweeping.gpc_count", st ? st : f.queries[0].status, f.queries[0].queryData.gpcCountData.gpcCount);
    for (NvU32 i = 0; i < m && !st; i++) { char k[64]; NvU32 b = 1+3*i; snprintf(k, sizeof k, "floorsweeping.gpc%u.physical_gpc", i); out(k, f.queries[b].status, f.queries[b].queryData.chipletGpcMapData.chipletGpcMap); snprintf(k, sizeof k, "floorsweeping.gpc%u.physical_tpc_mask", i); out(k, f.queries[b+1].status, f.queries[b+1].queryData.tpcMaskData.tpcMask); snprintf(k, sizeof k, "floorsweeping.gpc%u.physical_rop_mask", i); out(k, f.queries[b+2].status, f.queries[b+2].queryData.ropMaskData.ropMask); }
    static const struct { const char *n; NvU32 i; } B[] = { { "memory.bus_width", NV2080_CTRL_FB_INFO_INDEX_BUS_WIDTH }, { "memory.partitions", NV2080_CTRL_FB_INFO_INDEX_PARTITION_COUNT }, { "memory.partition_mask", NV2080_CTRL_FB_INFO_INDEX_PARTITION_MASK }, { "memory.fbp_count", NV2080_CTRL_FB_INFO_INDEX_FBP_COUNT }, { "memory.fbp_mask", NV2080_CTRL_FB_INFO_INDEX_FBP_MASK }, { "memory.l2_bytes", NV2080_CTRL_FB_INFO_INDEX_L2CACHE_SIZE }, { "memory.ltc_count", NV2080_CTRL_FB_INFO_INDEX_LTC_COUNT }, { "memory.lts_count", NV2080_CTRL_FB_INFO_INDEX_LTS_COUNT }, { "memory.ltc_mask", NV2080_CTRL_FB_INFO_INDEX_LTC_MASK }, { "memory.ram_type", NV2080_CTRL_FB_INFO_INDEX_RAM_TYPE } };
    for (size_t i = 0; i < sizeof B/sizeof *B; i++) { NV2080_CTRL_FB_GET_INFO_V2_PARAMS q = { .fbInfoListSize = 1 }; q.fbInfoList[0].index = B[i].i; st = ASK(S, NV2080_CTRL_CMD_FB_GET_INFO_V2, q); out(B[i].n, st, q.fbInfoList[0].data); }
    static NV2080_CTRL_FB_GET_FS_INFO_PARAMS h; h.numQueries = 1; h.queries[0].queryType = NV2080_CTRL_FB_FS_INFO_FBP_MASK; h.queries[0].queryParams.fbp.swizzId = NV2080_CTRL_GPU_PARTITION_ID_INVALID; st = ASK(S, NV2080_CTRL_CMD_FB_GET_FS_INFO, h); out("floorsweeping.fbp_mask", st ? st : h.queries[0].status, h.queries[0].queryParams.fbp.fbpEnMask);
    static const struct { const char *n; NvU16 t; } M[] = { { "ltc_mask", NV2080_CTRL_FB_FS_INFO_LTC_MASK }, { "lts_mask", NV2080_CTRL_FB_FS_INFO_LTS_MASK }, { "fbpa_mask", NV2080_CTRL_FB_FS_INFO_FBPA_MASK }, { "fbpa_subp_mask", NV2080_CTRL_FB_FS_INFO_FBPA_SUBP_MASK } };
    unsigned long long fbps = st || h.queries[0].status ? 0 : h.queries[0].queryParams.fbp.fbpEnMask;
    for (unsigned i = 0; i < 16; i++) if (fbps >> i & 1) for (int j = 0; j < 4; j++) { char k[64]; memset(&h, 0, sizeof h); h.numQueries = 1; h.queries[0].queryType = M[j].t; if (j == 0) h.queries[0].queryParams.ltc.fbpIndex = i; else if (j == 1) h.queries[0].queryParams.lts.fbpIndex = i; else if (j == 2) h.queries[0].queryParams.fbpa.fbpIndex = i; else h.queries[0].queryParams.fbpaSubp.fbpIndex = i; st = ASK(S, NV2080_CTRL_CMD_FB_GET_FS_INFO, h); snprintf(k, sizeof k, "floorsweeping.fbp%u.%s", i, M[j].n); out(k, st ? st : h.queries[0].status, j == 0 ? h.queries[0].queryParams.ltc.ltcEnMask : j == 1 ? h.queries[0].queryParams.lts.ltsEnMask : j == 2 ? h.queries[0].queryParams.fbpa.fbpaEnMask : h.queries[0].queryParams.fbpaSubp.fbpaSubpEnMask); }
    static NV2080_CTRL_GR_GET_GLOBAL_SM_ORDER_PARAMS o; st = ASK(S, NV2080_CTRL_CMD_GR_GET_GLOBAL_SM_ORDER, o); out("enabled.sms", st, o.numSm); out("enabled.tpcs", st, o.numTpc);
    if (!st) { printf(",\n \"sm_order_gpc_tpc_sm\": ["); for (int i = 0; i < o.numSm && i < 512; i++) printf("%s[%u, %u, %u]", i ? ", " : "", o.globalSmId[i].gpcId, o.globalSmId[i].localTpcId, o.globalSmId[i].localSmId); printf("]"); }
    printf("\n}\n"); NVOS00_PARAMETERS z = { .hRoot = root, .hObjectOld = root }; if (ioctl(fd, _IOWR('F', ESC_FREE, NVOS00_PARAMETERS), &z) < 0 || z.status) { fprintf(stderr, "free: %#x\n", z.status); return 2; }
    return 0;
}
