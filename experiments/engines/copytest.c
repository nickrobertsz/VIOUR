/* Do the copy engines of an NVIDIA chip really work beside the shader cores, or do they just have a nice job title?
 * Each case runs alone and together, wall clock, pinned and ordinary memory. Needs only the driver.   copytest [GPU] [MB] [math|mem SECONDS]
 * gcc -std=gnu11 -O2 -o build/copytest experiments/engines/copytest.c -ldl */
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef unsigned long long P;
static void *lib;
static void *sym(const char *n) { void *p = dlsym(lib, n); if (!p) { fprintf(stderr, "libcuda has no %s\n", n); exit(2); } return p; }
#define CU(f, ...) do { int (*q)() = (int (*)())sym(#f); int e_ = q(__VA_ARGS__); if (e_) { fprintf(stderr, "%s: error %d\n", #f, e_); exit(2); } } while (0)
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec+t.tv_nsec*1e-9; }
static int cmp(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return (x > y)-(x < y); }
/* math: arithmetic only, touches no memory. mem: reads and writes graphics memory, so that it has to share it with the copies. */
static const char *ptx = ".version 7.0\n.target sm_60\n.address_size 64\n"
".visible .entry math(.param .u32 loops, .param .u64 p) {\n.reg .u32 %i, %l; .reg .f32 %f; .reg .pred %q, %z; .reg .u64 %a;\nld.param.u32 %l, [loops]; ld.param.u64 %a, [p]; mov.u32 %i, %tid.x; cvt.rn.f32.u32 %f, %i; mov.u32 %i, 0;\n"
"again: fma.rn.f32 %f, %f, 0f3F7FFFFE, 0f33D6BF95; fma.rn.f32 %f, %f, 0f3F7FFFFE, 0f33D6BF95; fma.rn.f32 %f, %f, 0f3F7FFFFE, 0f33D6BF95; fma.rn.f32 %f, %f, 0f3F7FFFFE, 0f33D6BF95;\nadd.u32 %i, %i, 1; setp.lt.u32 %q, %i, %l; @%q bra again;\nsetp.eq.f32 %z, %f, 0fC2280000; @%z st.global.f32 [%a], %f;\nret;\n}\n"
".visible .entry mem(.param .u32 loops, .param .u64 p) {\n.reg .u32 %i, %l, %t, %c, %n, %v; .reg .pred %q; .reg .u64 %a, %b, %o;\nld.param.u32 %l, [loops]; ld.param.u64 %a, [p]; mov.u32 %t, %tid.x; mov.u32 %c, %ctaid.x; mov.u32 %n, %ntid.x; mad.lo.u32 %t, %c, %n, %t; mov.u32 %i, 0;\n"     /* 256 MB, 64 bytes for each step, so that the cache is no help */
"again: mad.lo.u32 %v, %i, 262144, %t; and.b32 %v, %v, 4194303; mul.wide.u32 %o, %v, 64; add.u64 %b, %a, %o; ld.global.u32 %v, [%b]; add.u32 %v, %v, 1; st.global.u32 [%b], %v;\nadd.u32 %i, %i, 1; setp.lt.u32 %q, %i, %l; @%q bra again;\nret;\n}\n";
static void *fn[2], *s[3], *ctx; static P vram, up, down; static char *hu, *hd, *slow; static size_t N; static int loops[2] = { 1000, 100 };
enum { UP = 1, DOWN = 2, MATH = 4, MEM = 8, UPSLOW = 16 };
static void sync_(void *x) { CU(cuStreamSynchronize, x); }
static void start(int w, int part) {
    if (part == 0 && w & (MATH|MEM)) { int k = !!(w & MEM); void *a[] = { &loops[k], &vram }; CU(cuLaunchKernel, fn[k], 1024u, 1u, 1u, 256u, 1u, 1u, 0u, s[0], a, (void **)0); }
    if (part == 1 && w & UP) CU(cuMemcpyHtoDAsync_v2, up, hu, N, s[1]);
    if (part == 1 && w & UPSLOW) CU(cuMemcpyHtoD_v2, up, slow, N);
    if (part == 2 && w & DOWN) CU(cuMemcpyDtoHAsync_v2, hd, down, N, s[2]);
}
/* Wall time until everything is finished; also the time until the kernel is finished, because a copy that slows the kernel down is not free. */
static double run(int w, double *kernel) { double t = now(); for (int i = 0; i < 3; i++) start(w, i); if (w & (MATH|MEM)) { sync_(s[0]); if (kernel) *kernel = now()-t; } sync_(s[1]); sync_(s[2]); return now()-t; }
int main(int c, char **v) {
    int d, n; size_t mb = c > 2 ? strtoul(v[2], 0, 10) : 256; N = mb << 20; if (mb < 16 || mb > 512) { fprintf(stderr, "16 to 512 MB\n"); return 2; }
    lib = dlopen("libcuda.so.1", RTLD_NOW); if (!lib) { fprintf(stderr, "no libcuda.so.1\n"); return 2; }
    CU(cuInit, 0u); CU(cuDeviceGet, &d, c > 1 ? atoi(v[1]) : 0); CU(cuCtxCreate_v2, &ctx, 4u, d); void *m; char log[2048] = ""; int o[] = { 5, 6 }; void *ov[] = { log, (void *)(uintptr_t)sizeof log }; int (*load)() = (int (*)())sym("cuModuleLoadDataEx"); if (load(&m, ptx, 2u, o, ov)) { fprintf(stderr, "PTX: %s\n", log); return 2; }
    CU(cuModuleGetFunction, &fn[0], m, "math"); CU(cuModuleGetFunction, &fn[1], m, "mem"); for (int i = 0; i < 3; i++) CU(cuStreamCreate, &s[i], 0u);
    CU(cuMemAlloc_v2, &vram, (size_t)256 << 20); CU(cuMemAlloc_v2, &up, N); CU(cuMemAlloc_v2, &down, N); CU(cuMemAllocHost_v2, &hu, N); CU(cuMemAllocHost_v2, &hd, N); slow = malloc(N); if (!slow) return 2;
    for (size_t i = 0; i < N; i++) hu[i] = slow[i] = (char)(i*131 >> 7); memset(hd, 0, N); CU(cuMemcpyHtoD_v2, down, hu, N); CU(cuDeviceGetAttribute, &n, 40, d); printf("{\"copy_engines_reported\": %d, \"mb\": %zu", n, mb);
    for (int r = 0; r < 5; r++) run(MATH|UP|DOWN, 0);
    double copy = run(UP, 0); for (int k = 0; k < 2; k++) for (int r = 0; r < 4; r++) { double t = run(k ? MEM : MATH, 0); loops[k] = (int)(loops[k]*copy*2/t)+1; }      /* kernels twice as long as one copy, so that copies fit inside */
    if (c > 4) {        /* copytest GPU MB math|mem SECONDS: be a nuisance for somebody else's measurement and write down when each kernel was finished */
        int k = !strcmp(v[3], "mem"), w = k ? MEM : MATH; for (int r = 0; r < 4; r++) { double t = run(w, 0); loops[k] = (int)(loops[k]*0.02/t)+1; } puts("}"); double end = now()+atof(v[4]); while (now() < end) { run(w, 0); printf("%.6f\n", now()); fflush(stdout); } CU(cuCtxDestroy_v2, ctx); return 0; }
    static const struct { const char *n; int w; } C[] = { {"up", UP}, {"up_ordinary_memory", UPSLOW}, {"down", DOWN}, {"up+down", UP|DOWN}, {"math", MATH}, {"math+up", MATH|UP}, {"math+down", MATH|DOWN}, {"math+up+down", MATH|UP|DOWN}, {"mem", MEM}, {"mem+up", MEM|UP}, {"mem+up+down", MEM|UP|DOWN} };
    enum { K = sizeof C/sizeof *C, R = 15 }; static double t[K][R], k[K][R]; for (int r = 0; r < R; r++) for (int i = 0; i < K; i++) { int j = (i*7+r) % K; t[j][r] = run(C[j].w, &k[j][r]); }     /* the order moves on in every round */
    printf(",\n\"ms\": {"); for (int i = 0; i < K; i++) { qsort(t[i], R, sizeof(double), cmp); qsort(k[i], R, sizeof(double), cmp); printf("%s\n \"%s\": {\"all\": %.2f, \"min\": %.2f, \"max\": %.2f, \"kernel\": %.2f}", i ? "," : "", C[i].n, t[i][R/2]*1e3, t[i][0]*1e3, t[i][R-1]*1e3, k[i][R/2]*1e3); }
    char *chk = malloc(N); if (!chk) return 2; CU(cuMemcpyDtoH_v2, chk, up, N); printf("\n},\n\"copies_correct\": %s}\n", !memcmp(chk, hu, N) && !memcmp(hd, hu, N) ? "true" : "false"); CU(cuCtxDestroy_v2, ctx); return 0;
}
